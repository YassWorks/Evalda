"""WebSocket streaming for MLOps VM provisioning + submission grading.

Mirrors DatascStreamService, but reads from the MLOps Redis DB (the worker publishes
there) and serves two resource kinds. Anything that isn't an in-flight status is
terminal, which closes the stream.
"""

import redis.asyncio as aioredis
import redis.exceptions as redis_exc
from fastapi import WebSocket, WebSocketDisconnect
from supabase import AsyncClient

from app.src.db.client import SupabaseDbDepWs
from app.src.mlops.shared.settings import mlops_settings
from app.utils.logger import get_logger

logger = get_logger(__name__)

# while one of these is the latest status the grade/provision is still running.
INFLIGHT_STATUSES = frozenset({"pending", "grading", "provisioning"})

# Blocking-read tuning. redis-py v6 defaults socket_timeout to 5s, which races a 5s
# XREAD BLOCK and kills the stream — so the reader socket_timeout MUST exceed BLOCK_MS,
# and a stray read timeout is caught in-loop and treated as a heartbeat tick, never fatal.
BLOCK_MS = 5000
SOCKET_TIMEOUT_S = 15
# Longest silence we tolerate before assuming the producer died. Must exceed the
# provisioning wait — a VM is silent for minutes between 'provisioning' and 'running'.
IDLE_TIMEOUT_S = max(1800, mlops_settings.provision_timeout_minutes * 60 + 300)
MAX_IDLE_HEARTBEATS = IDLE_TIMEOUT_S * 1000 // BLOCK_MS


class MlopsStreamService:
    def __init__(self, redis: aioredis.Redis, db: AsyncClient):
        self.redis = redis
        self.db = db

    async def _team_owns(self, user, table: str, resource_id: str) -> bool:
        """The caller's team must own the resource (VM or submission)."""
        try:
            me = await (
                self.db.table("profiles").select("team_id").eq("id", user.id).single().execute()
            )
            res = await (
                self.db.table(table).select("team_id").eq("id", resource_id).single().execute()
            )
            return me.data["team_id"] == res.data["team_id"]
        except Exception as e:
            logger.error(f"[mlops][stream] authz check failed for {table}/{resource_id}: {e}")
            return False

    async def stream(
        self,
        websocket: WebSocket,
        *,
        table: str,
        resource_id: str,
        stream_key: str,
        user,
        last_id: str = "0-0",
    ):
        """Assumes the socket is accepted and the user authenticated by the router."""
        if not await self._team_owns(user, table, resource_id):
            logger.warning(f"User {user.id} unauthorized for {table}/{resource_id}")
            await websocket.close(code=1008, reason="Unauthorized Access")
            return

        logger.info(f"User {user.id} streaming {stream_key}")
        idle_cycles = 0
        try:
            while True:
                try:
                    response = await self.redis.xread(
                        streams={stream_key: last_id}, count=5, block=BLOCK_MS
                    )
                except (redis_exc.TimeoutError, redis_exc.ConnectionError) as e:
                    # a blocking read that times out / drops is not fatal — fall through
                    # to the idle path (heartbeat + retry from the same cursor).
                    logger.debug(f"[mlops][stream] transient read on {stream_key}: {e}")
                    response = None
                if not response:
                    idle_cycles += 1
                    if idle_cycles >= MAX_IDLE_HEARTBEATS:
                        logger.warning(f"Stream {stream_key} timed out. Closing.")
                        await websocket.close(code=1011, reason="Stream timed out")
                        return
                    await websocket.send_json({"type": "heartbeat"})
                    continue

                idle_cycles = 0
                for _, messages in response:
                    for message_id, payload in messages:
                        await websocket.send_json({"id": message_id, "data": payload})
                        last_id = message_id
                        if payload.get("status") not in INFLIGHT_STATUSES:
                            logger.info(f"Stream {stream_key} finished.")
                            await websocket.close()
                            return
        except WebSocketDisconnect:
            logger.info(f"Client disconnected from stream {stream_key}")
        except Exception as e:
            logger.error(f"Error streaming {stream_key}: {e}")
            try:
                await websocket.close()
            except Exception:
                pass


async def get_mlops_stream_service(db: SupabaseDbDepWs = None):
    """Builds a service bound to the MLOps Redis DB (not the default app pool)."""
    redis = aioredis.from_url(
        mlops_settings.redis_url,
        decode_responses=True,
        socket_timeout=SOCKET_TIMEOUT_S,  # > BLOCK_MS so a normal empty block never trips it
        socket_keepalive=True,
    )
    try:
        yield MlopsStreamService(redis, db)
    finally:
        await redis.close()
