from fastapi import APIRouter, Depends, WebSocket, status

from app.src.auth.rules import authenticate_websocket
from app.src.auth.ws_guard import WebSocketGuard
from app.src.db.client import RedisDepWs, SupabaseDbDepWs
from app.src.mlops.shared.settings import mlops_settings
from app.src.services.mlops_stream_service import (
    MlopsStreamService,
    get_mlops_stream_service,
)
from app.utils.logger import get_logger

router = APIRouter(prefix="/mlops", tags=["MLOps Stream"])
logger = get_logger(__name__)


async def get_ws_guard(redis: RedisDepWs):
    return WebSocketGuard(redis, max_connections=mlops_settings.ws_max_connections)


async def _guarded_stream(websocket, *, table, resource_id, stream_key, stream_service, ws_guard, db):
    """accept → authenticate → rate-limit → acquire slot → stream (release in finally)."""
    await websocket.accept()
    slot_acquired = False
    user_id = None
    try:
        user = await authenticate_websocket(websocket, db)
        if not user:
            await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
            return
        user_id = user.id

        if not await ws_guard.check_rate_limit(user_id):
            logger.warning(f"WS rate limit exceeded for {user_id}")
            await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
            return
        if not await ws_guard.acquire_connection_slot(user_id):
            logger.warning(f"WS concurrency limit exceeded for {user_id}")
            await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
            return
        slot_acquired = True

        await stream_service.stream(
            websocket,
            table=table,
            resource_id=resource_id,
            stream_key=stream_key,
            user=user,
            last_id=websocket.query_params.get("last_id", "0-0"),
        )
    except Exception as e:
        logger.error(f"MLOps WS router error: {e}")
    finally:
        if slot_acquired and user_id:
            await ws_guard.release_connection_slot(user_id)


@router.websocket("/vm/stream/{vm_id}")
async def stream_vm(
    websocket: WebSocket,
    vm_id: str,
    stream_service: MlopsStreamService = Depends(get_mlops_stream_service),
    ws_guard: WebSocketGuard = Depends(get_ws_guard),
    db: SupabaseDbDepWs = None,
):
    """Streams a VM's provisioning lifecycle (provisioning → running | error)."""
    await _guarded_stream(
        websocket,
        table="mlops_vms",
        resource_id=vm_id,
        stream_key=mlops_settings.vm_stream_key(vm_id),
        stream_service=stream_service,
        ws_guard=ws_guard,
        db=db,
    )


@router.websocket("/verdict/stream/{submission_id}")
async def stream_verdict(
    websocket: WebSocket,
    submission_id: str,
    stream_service: MlopsStreamService = Depends(get_mlops_stream_service),
    ws_guard: WebSocketGuard = Depends(get_ws_guard),
    db: SupabaseDbDepWs = None,
):
    """Streams a submission's grading (grading → graded | their-fault | error)."""
    await _guarded_stream(
        websocket,
        table="mlops_submissions",
        resource_id=submission_id,
        stream_key=mlops_settings.stream_key(submission_id),
        stream_service=stream_service,
        ws_guard=ws_guard,
        db=db,
    )
