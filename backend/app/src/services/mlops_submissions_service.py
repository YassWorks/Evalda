from fastapi import Depends, HTTPException
from supabase import AsyncClient

from app.src.db.client import SupabaseDbDep
from app.src.mlops.shared.settings import mlops_settings
from app.src.mlops.shared.status import INFLIGHT_STATUSES, NON_COUNTING_STATUSES
from app.src.mlops.shared.tasks import grade_submission
from app.utils.logger import get_logger

logger = get_logger(__name__)


class MlopsSubmissionsService:
    """Black-box submission flow: grade the team's running VM for a challenge.

    No file upload (unlike DS) — the artefact is the live endpoint. Quota is
    per-challenge and counts only accepted attempts (failures on our side are free);
    one grade may be in flight per challenge at a time.
    """

    def __init__(self, db: AsyncClient):
        self.db = db

    async def submit(self, current_user, challenge: str) -> dict:
        if challenge not in mlops_settings.challenges:
            raise HTTPException(status_code=404, detail="Unknown challenge.")
        if not mlops_settings.competition_window()["is_open"]:
            raise HTTPException(status_code=403, detail="The competition is not open.")

        team_id = await self._get_team_id(current_user)
        vm = await self._running_vm(team_id, challenge)

        if await self._attempts_used(team_id, challenge) >= mlops_settings.max_attempts_per_challenge:
            raise HTTPException(status_code=400, detail="No attempts left for this challenge.")

        if await self._has_inflight(team_id, challenge):
            raise HTTPException(
                status_code=409,
                detail="A grade is already in progress for this challenge.",
            )

        inserted = await (
            self.db.table("mlops_submissions")
            .insert(
                {
                    "user_id": current_user.id,
                    "team_id": team_id,
                    "challenge": challenge,
                    "endpoint_url": vm["endpoint_url"],
                    "status": "pending",
                },
                returning="representation",
            )
            .execute()
        )
        if not inserted.data:
            raise HTTPException(status_code=500, detail="Could not create submission record.")

        sub_id = inserted.data[0]["id"]
        grade_submission.delay(sub_id)
        logger.info(
            f"[mlops][submission] queued {sub_id} team={team_id} challenge={challenge}"
        )
        return {"submission_id": sub_id}

    async def get_my_submissions(self, current_user):
        resp = await (
            self.db.table("mlops_submissions")
            .select("*")
            .eq("user_id", current_user.id)
            .order("created_at", desc=True)
            .execute()
        )
        return resp.data or []

    async def get_team_submissions(self, current_user, page: int = 1, page_size: int = 10):
        team_id = await self._get_team_id(current_user)
        from_index = (page - 1) * page_size
        to_index = from_index + page_size - 1
        resp = await (
            self.db.table("mlops_submissions")
            .select("*", count="exact")
            .eq("team_id", team_id)
            .order("created_at", desc=True)
            .range(from_index, to_index)
            .execute()
        )
        return {
            "data": resp.data or [],
            "total": resp.count,
            "page": page,
            "page_size": page_size,
        }

    async def get_remaining(self, current_user, challenge: str):
        if challenge not in mlops_settings.challenges:
            raise HTTPException(status_code=404, detail="Unknown challenge.")
        team_id = await self._get_team_id(current_user)
        used = await self._attempts_used(team_id, challenge)
        max_allowed = mlops_settings.max_attempts_per_challenge
        return {"remaining": max(0, max_allowed - used), "max": max_allowed}

    # ------------------------------------------------------------------ helpers
    async def _running_vm(self, team_id, challenge) -> dict:
        resp = await (
            self.db.table("mlops_vms")
            .select("endpoint_url, status")
            .eq("team_id", team_id)
            .eq("challenge", challenge)
            .limit(1)
            .execute()
        )
        row = resp.data[0] if resp.data else None
        if not row or row["status"] != "running" or not row.get("endpoint_url"):
            raise HTTPException(
                status_code=400,
                detail="No running VM for this challenge. Launch it first.",
            )
        return row

    async def _attempts_used(self, team_id, challenge) -> int:
        resp = await (
            self.db.table("mlops_submissions")
            .select("id", count="exact")
            .eq("team_id", team_id)
            .eq("challenge", challenge)
            .not_.in_("status", list(NON_COUNTING_STATUSES))
            .execute()
        )
        return resp.count or 0

    async def _has_inflight(self, team_id, challenge) -> bool:
        resp = await (
            self.db.table("mlops_submissions")
            .select("id", count="exact")
            .eq("team_id", team_id)
            .eq("challenge", challenge)
            .in_("status", list(INFLIGHT_STATUSES))
            .execute()
        )
        return (resp.count or 0) > 0

    async def _get_team_id(self, current_user):
        try:
            resp = await (
                self.db.table("profiles")
                .select("team_id")
                .eq("id", current_user.id)
                .single()
                .execute()
            )
            team_id = resp.data["team_id"]
        except Exception as e:
            logger.error(f"Error fetching team_id for user {current_user.id}: {e}")
            raise HTTPException(status_code=500, detail="Could not fetch team information.")
        if team_id is None:
            raise HTTPException(status_code=400, detail="User must be part of a team.")
        return team_id


def get_mlops_submissions_service(db: SupabaseDbDep) -> MlopsSubmissionsService:
    return MlopsSubmissionsService(db)
