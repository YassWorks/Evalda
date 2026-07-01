import json
from datetime import datetime, timezone
from typing import Optional

import redis.asyncio as aioredis
from supabase import AsyncClient

from app.src.db.client import RedisDep, SupabaseDbDep
from app.src.mlops.shared.settings import mlops_settings
from app.src.models.mlops_leaderboard import (
    MlopsLeaderboardEntry,
    MlopsLeaderboardResponse,
)
from app.utils.logger import get_logger

logger = get_logger(__name__)

REDIS_FROZEN_KEY = f"{mlops_settings.key_prefix}leaderboard:frozen"


class MlopsLeaderboardService:
    """MLOps leaderboard — DS-identical, except best_score is the summed per-challenge
    total (each challenge worth 300-1000 pts) computed by the mlops_update_best_score
    RPC. Ranks mlops_teams; freezes a Redis snapshot during the blind window."""

    def __init__(self, db: AsyncClient, redis: aioredis.Redis):
        self.db = db
        self.redis = redis

    async def get_leaderboard(
        self, caller_user_id: Optional[str] = None
    ) -> MlopsLeaderboardResponse:
        window = mlops_settings.competition_window()
        now = datetime.now(timezone.utc)

        caller_team_id = await self._resolve_team_id(caller_user_id)
        ranked = await self._get_ranked_teams(
            window["in_blind"], window["end"], now
        )
        return self._build_response(ranked, caller_team_id, window)

    async def _resolve_team_id(self, user_id: Optional[str]) -> Optional[str]:
        if user_id is None:
            return None
        try:
            response = await (
                self.db.table("profiles")
                .select("team_id")
                .eq("id", user_id)
                .single()
                .execute()
            )
            return response.data.get("team_id") if response.data else None
        except Exception:
            return None

    async def _fetch_from_db(self) -> list[dict]:
        response = await (
            self.db.table("mlops_teams")
            .select("id, name, best_score")
            .order("best_score", desc=True)
            .execute()
        )
        return [
            {
                "team_id": row["id"],
                "team_name": row["name"],
                "best_score": row.get("best_score") or 0.0,
                "rank": idx,
            }
            for idx, row in enumerate(response.data or [], start=1)
        ]

    async def _get_ranked_teams(
        self, is_blind: bool, comp_end: Optional[datetime], now: datetime
    ) -> list[dict]:
        """Return ranked teams, respecting the blind-mode freeze."""
        if is_blind:
            cached = await self.redis.get(REDIS_FROZEN_KEY)
            if cached is not None:
                return json.loads(cached)

            ranked = await self._fetch_from_db()
            ttl = int((comp_end - now).total_seconds() + 3600) if comp_end else 86400
            await self.redis.set(REDIS_FROZEN_KEY, json.dumps(ranked), ex=max(ttl, 60))
            return ranked

        ranked = await self._fetch_from_db()
        await self.redis.delete(REDIS_FROZEN_KEY)
        return ranked

    @staticmethod
    def _build_response(
        ranked: list[dict], caller_team_id: Optional[str], window: dict
    ) -> MlopsLeaderboardResponse:
        entries = [
            MlopsLeaderboardEntry(
                rank=row["rank"],
                best_score=row["best_score"],
                team_name=(
                    row["team_name"]
                    if caller_team_id is not None and row["team_id"] == caller_team_id
                    else None
                ),
            )
            for row in ranked
        ]
        return MlopsLeaderboardResponse(
            competition_start=window["start"].isoformat() if window["start"] else None,
            competition_end=window["end"].isoformat() if window["end"] else None,
            blind_start=window["blind_start"].isoformat() if window["blind_start"] else None,
            is_blind=window["in_blind"],
            leaderboard=entries,
        )


def get_mlops_leaderboard_service(
    db: SupabaseDbDep, redis: RedisDep
) -> MlopsLeaderboardService:
    return MlopsLeaderboardService(db, redis)
