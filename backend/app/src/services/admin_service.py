from collections import defaultdict
from datetime import datetime, timezone

import redis.asyncio as aioredis
from supabase import AsyncClient

from app.src.db.client import SupabaseDbDep, RedisDep
from app.src.mlops.shared.settings import mlops_settings
from app.src.mlops.shared.status import INFLIGHT_STATUSES, SYSTEM_ERROR_STATUSES
from app.src.models.admin import (
    AdminOverviewAnalytics,
    DatascAdminAnalytics,
    DatascAdminTeamEntry,
    DatascScoreBucket,
    DatascScoreDistributionResponse,
    DatascSubmissionBucket,
    DatascSubmissionEntry,
    DatascSubmissionsOverTimeResponse,
    DatascSubmissionsResponse,
    MlopsAdminAnalytics,
    MlopsAdminTeamEntry,
    MlopsChallengeBreakdownEntry,
    MlopsChallengeBreakdownResponse,
    MlopsSubmissionBucket,
    MlopsSubmissionEntry,
    MlopsSubmissionsOverTimeResponse,
    MlopsSubmissionsResponse,
    MlopsVmEntry,
    MlopsVmsResponse,
)
from app.utils.logger import get_logger

logger = get_logger(__name__)

_DS_QUEUE = "process_submission"
_MLOPS_FAILED_STATUSES = SYSTEM_ERROR_STATUSES


# ---------------------------------------------------------------------------
# Shared helpers
# ---------------------------------------------------------------------------


def _parse_iso(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        dt = datetime.fromisoformat(value)
        return dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt
    except Exception:
        return None


def _parse_hour(created_at: str) -> str | None:
    try:
        dt = datetime.fromisoformat(created_at)
        hour_key = dt.strftime("%Y-%m-%dT%H:00:00")
        if dt.tzinfo:
            hour_key += "+00:00"
        return hour_key
    except Exception:
        return None


def _bucket_scores(scores: list[float], num_buckets: int = 10) -> list[DatascScoreBucket]:
    if not scores:
        return []

    min_score = min(scores)
    max_score = max(scores)
    if min_score == max_score:
        return [
            DatascScoreBucket(
                range=f"{min_score:.2f}",
                min=min_score,
                max=max_score,
                count=len(scores),
            )
        ]

    step = (max_score - min_score) / num_buckets
    buckets: list[DatascScoreBucket] = []
    for i in range(num_buckets):
        lo = min_score + i * step
        hi = min_score + (i + 1) * step if i < num_buckets - 1 else max_score
        count = sum(1 for s in scores if lo <= s <= hi)
        buckets.append(
            DatascScoreBucket(
                range=f"{lo:.2f} - {hi:.2f}",
                min=lo,
                max=hi,
                count=count,
            )
        )
    return buckets


async def _count_profiles(db: AsyncClient, competition: str | None = None) -> int:
    query = db.table("profiles").select("id", count="exact", head=True)
    if competition:
        query = query.eq("competition", competition)
    resp = await query.execute()
    return resp.count or 0


async def _count_teams(db: AsyncClient, table: str) -> int:
    resp = await db.table(table).select("id", count="exact", head=True).execute()
    return resp.count or 0


async def _team_member_counts(db: AsyncClient, team_ids: list[str], competition: str) -> dict[str, int]:
    if not team_ids:
        return {}

    counts: dict[str, int] = {team_id: 0 for team_id in team_ids}
    resp = await (
        db.table("profiles")
        .select("team_id")
        .eq("competition", competition)
        .in_("team_id", team_ids)
        .execute()
    )
    for row in resp.data or []:
        team_id = row.get("team_id")
        if team_id:
            counts[team_id] = counts.get(team_id, 0) + 1
    return counts


# ---------------------------------------------------------------------------
# Data Science admin service
# ---------------------------------------------------------------------------


class DatascAdminService:
    """Self-contained admin analytics for the Data Science competition."""

    def __init__(self, db: AsyncClient, redis: aioredis.Redis):
        self.db = db
        self.redis = redis

    async def get_analytics(self) -> DatascAdminAnalytics:
        users = await _count_profiles(self.db, "datasc")
        teams = await _count_teams(self.db, "datasc_teams")

        total_resp = await (
            self.db.table("datasc_submissions")
            .select("id", count="exact", head=True)
            .execute()
        )
        pending_resp = await (
            self.db.table("datasc_submissions")
            .select("id", count="exact", head=True)
            .eq("status", "pending")
            .execute()
        )
        processing_resp = await (
            self.db.table("datasc_submissions")
            .select("id", count="exact", head=True)
            .eq("status", "processing")
            .execute()
        )
        accepted_resp = await (
            self.db.table("datasc_submissions")
            .select("id", count="exact", head=True)
            .eq("status", "accepted")
            .execute()
        )
        rejected_resp = await (
            self.db.table("datasc_submissions")
            .select("id", count="exact", head=True)
            .eq("status", "rejected")
            .execute()
        )

        accepted_scores = await (
            self.db.table("datasc_submissions")
            .select("final_score")
            .eq("status", "accepted")
            .execute()
        )
        scores = [r["final_score"] for r in accepted_scores.data or []]
        avg_score = sum(scores) / len(scores) if scores else 0.0
        avg_accepted_score = avg_score
        top_score = max(scores) if scores else 0.0

        try:
            queue_len = await self.redis.llen(_DS_QUEUE)
        except Exception:
            queue_len = 0

        return DatascAdminAnalytics(
            total_users=users,
            total_teams=teams,
            total_submissions=total_resp.count or 0,
            pending_submissions=pending_resp.count or 0,
            processing_submissions=processing_resp.count or 0,
            accepted_submissions=accepted_resp.count or 0,
            rejected_submissions=rejected_resp.count or 0,
            avg_score=round(avg_score, 4),
            avg_accepted_score=round(avg_accepted_score, 4),
            top_score=round(top_score, 4),
            jobs_in_queue=queue_len,
        )

    async def get_submissions_over_time(self) -> DatascSubmissionsOverTimeResponse:
        resp = await (
            self.db.table("datasc_submissions")
            .select("status, created_at")
            .order("created_at", desc=False)
            .execute()
        )

        buckets: dict[str, dict[str, int]] = defaultdict(
            lambda: {"pending": 0, "processing": 0, "accepted": 0, "rejected": 0}
        )

        for row in resp.data or []:
            hour = _parse_hour(row["created_at"])
            if hour is None:
                continue
            status = row.get("status", "")
            buckets[hour]["total"] = (
                buckets[hour].get("total", 0) + 1
            )
            if status in buckets[hour]:
                buckets[hour][status] += 1

        sorted_hours = sorted(buckets.keys())
        return DatascSubmissionsOverTimeResponse(
            buckets=[
                DatascSubmissionBucket(
                    hour=h,
                    pending=buckets[h]["pending"],
                    processing=buckets[h]["processing"],
                    accepted=buckets[h]["accepted"],
                    rejected=buckets[h]["rejected"],
                )
                for h in sorted_hours
            ]
        )

    async def get_score_distribution(self) -> DatascScoreDistributionResponse:
        resp = await (
            self.db.table("datasc_submissions")
            .select("final_score")
            .eq("status", "accepted")
            .execute()
        )
        scores = [r["final_score"] for r in resp.data or []]
        return DatascScoreDistributionResponse(buckets=_bucket_scores(scores))

    async def get_teams(self) -> list[DatascAdminTeamEntry]:
        teams_resp = await (
            self.db.table("datasc_teams")
            .select("id, name, best_score, submissions_count, github_repo_link, created_at")
            .order("best_score", desc=True)
            .execute()
        )
        team_ids = [t["id"] for t in teams_resp.data or []]
        member_counts = await _team_member_counts(self.db, team_ids, "datasc")

        return [
            DatascAdminTeamEntry(
                id=team["id"],
                name=team["name"],
                best_score=team.get("best_score") or 0.0,
                submissions_count=team.get("submissions_count") or 0,
                github_repo_link=team.get("github_repo_link"),
                member_count=member_counts.get(team["id"], 0),
                created_at=team["created_at"],
            )
            for team in teams_resp.data or []
        ]

    async def get_submissions(
        self, limit: int = 50, offset: int = 0
    ) -> DatascSubmissionsResponse:
        resp = await (
            self.db.table("datasc_submissions")
            .select(
                "id, user_id, team_id, status, size, latency, accuracy, final_score, created_at, datasc_teams(name)",
                count="exact",
            )
            .order("created_at", desc=True)
            .range(offset, offset + limit - 1)
            .execute()
        )

        submissions: list[DatascSubmissionEntry] = []
        for row in resp.data or []:
            team_info = row.get("datasc_teams")
            submissions.append(
                DatascSubmissionEntry(
                    id=row["id"],
                    user_id=row["user_id"],
                    team_id=row.get("team_id"),
                    team_name=team_info.get("name") if isinstance(team_info, dict) else None,
                    status=row["status"],
                    size=row.get("size") or 0.0,
                    latency=row.get("latency") or 0.0,
                    accuracy=row.get("accuracy") or 0.0,
                    final_score=row.get("final_score") or 0.0,
                    created_at=row["created_at"],
                )
            )
        return DatascSubmissionsResponse(submissions=submissions, total=resp.count or 0)


# ---------------------------------------------------------------------------
# MLOps admin service
# ---------------------------------------------------------------------------


class MlopsAdminService:
    """Self-contained admin analytics for the MLOps competition."""

    def __init__(self, db: AsyncClient):
        self.db = db

    async def get_analytics(self) -> MlopsAdminAnalytics:
        users = await _count_profiles(self.db, "mlops")
        teams = await _count_teams(self.db, "mlops_teams")

        total_resp = await (
            self.db.table("mlops_submissions")
            .select("id", count="exact", head=True)
            .execute()
        )
        pending_resp = await (
            self.db.table("mlops_submissions")
            .select("id", count="exact", head=True)
            .eq("status", "pending")
            .execute()
        )
        grading_resp = await (
            self.db.table("mlops_submissions")
            .select("id", count="exact", head=True)
            .eq("status", "grading")
            .execute()
        )
        graded_resp = await (
            self.db.table("mlops_submissions")
            .select("id", count="exact", head=True)
            .eq("status", "graded")
            .execute()
        )
        failed_resp = await (
            self.db.table("mlops_submissions")
            .select("id", count="exact", head=True)
            .in_("status", list(_MLOPS_FAILED_STATUSES))
            .execute()
        )

        vm_status_counts: dict[str, int] = defaultdict(int)
        vms_resp = await self.db.table("mlops_vms").select("status").execute()
        for row in vms_resp.data or []:
            vm_status_counts[row.get("status", "unknown")] += 1

        active_challenge = await self._active_challenge()
        total_score = await self._total_score_awarded()

        return MlopsAdminAnalytics(
            total_users=users,
            total_teams=teams,
            total_submissions=total_resp.count or 0,
            pending_submissions=pending_resp.count or 0,
            grading_submissions=grading_resp.count or 0,
            graded_submissions=graded_resp.count or 0,
            failed_submissions=failed_resp.count or 0,
            vm_provisioning=vm_status_counts.get("provisioning", 0),
            vm_running=vm_status_counts.get("running", 0),
            vm_terminated=vm_status_counts.get("terminated", 0),
            vm_error=vm_status_counts.get("error", 0),
            active_challenge=active_challenge,
            total_score_awarded=round(total_score, 2),
        )

    async def _active_challenge(self) -> str | None:
        windows = (await self.db.table("mlops_challenge_windows").select("*").execute()).data
        if not windows:
            return None
        now = datetime.now(timezone.utc)
        for row in windows:
            opens = _parse_iso(row.get("opens_at"))
            closes = _parse_iso(row.get("closes_at"))
            if opens and closes and opens <= now < closes:
                return row["challenge"]
        return None


    async def _total_score_awarded(self) -> float:
        resp = await (
            self.db.table("mlops_submissions")
            .select("score")
            .not_.in_("status", list(INFLIGHT_STATUSES) + list(_MLOPS_FAILED_STATUSES))
            .execute()
        )
        return sum(r.get("score") or 0.0 for r in resp.data or [])

    async def get_submissions_over_time(self) -> MlopsSubmissionsOverTimeResponse:
        resp = await (
            self.db.table("mlops_submissions")
            .select("challenge, status, created_at")
            .order("created_at", desc=False)
            .execute()
        )

        buckets: dict[tuple[str, str], dict[str, int]] = defaultdict(
            lambda: {"total": 0, "pending": 0, "grading": 0, "graded": 0}
        )

        for row in resp.data or []:
            hour = _parse_hour(row["created_at"])
            if hour is None:
                continue
            challenge = row.get("challenge", "unknown")
            status = row.get("status", "")
            key = (hour, challenge)
            buckets[key]["total"] += 1
            if status in ("pending", "grading", "graded"):
                buckets[key][status] += 1

        sorted_keys = sorted(buckets.keys())
        return MlopsSubmissionsOverTimeResponse(
            buckets=[
                MlopsSubmissionBucket(
                    hour=key[0],
                    challenge=key[1],
                    total=buckets[key]["total"],
                    pending=buckets[key]["pending"],
                    grading=buckets[key]["grading"],
                    graded=buckets[key]["graded"],
                )
                for key in sorted_keys
            ]
        )

    async def get_challenge_breakdown(self) -> MlopsChallengeBreakdownResponse:
        challenges = mlops_settings.challenges
        entries: list[MlopsChallengeBreakdownEntry] = []

        for challenge in challenges:
            total_resp = await (
                self.db.table("mlops_submissions")
                .select("id", count="exact", head=True)
                .eq("challenge", challenge)
                .execute()
            )
            graded_resp = await (
                self.db.table("mlops_submissions")
                .select("id", count="exact", head=True)
                .eq("challenge", challenge)
                .eq("status", "graded")
                .execute()
            )
            in_flight_resp = await (
                self.db.table("mlops_submissions")
                .select("id", count="exact", head=True)
                .eq("challenge", challenge)
                .in_("status", list(INFLIGHT_STATUSES))
                .execute()
            )
            teams_resp = await (
                self.db.table("mlops_submissions")
                .select("team_id")
                .eq("challenge", challenge)
                .execute()
            )
            team_ids = {r.get("team_id") for r in teams_resp.data or [] if r.get("team_id")}

            scores_resp = await (
                self.db.table("mlops_submissions")
                .select("score")
                .eq("challenge", challenge)
                .eq("status", "graded")
                .execute()
            )
            scores = [r.get("score") or 0.0 for r in scores_resp.data or []]

            entries.append(
                MlopsChallengeBreakdownEntry(
                    challenge=challenge,
                    total_submissions=total_resp.count or 0,
                    teams_attempted=len(team_ids),
                    avg_score=round(sum(scores) / len(scores), 2) if scores else 0.0,
                    max_score=round(max(scores), 2) if scores else 0.0,
                    graded=graded_resp.count or 0,
                    in_flight=in_flight_resp.count or 0,
                )
            )

        return MlopsChallengeBreakdownResponse(challenges=entries)

    async def get_teams(self) -> list[MlopsAdminTeamEntry]:
        teams_resp = await (
            self.db.table("mlops_teams")
            .select("id, name, best_score, submissions_count, github_repo_link, created_at")
            .order("best_score", desc=True)
            .execute()
        )
        team_ids = [t["id"] for t in teams_resp.data or []]
        member_counts = await _team_member_counts(self.db, team_ids, "mlops")

        return [
            MlopsAdminTeamEntry(
                id=team["id"],
                name=team["name"],
                best_score=team.get("best_score") or 0.0,
                submissions_count=team.get("submissions_count") or 0,
                github_repo_link=team.get("github_repo_link"),
                member_count=member_counts.get(team["id"], 0),
                created_at=team["created_at"],
            )
            for team in teams_resp.data or []
        ]

    async def get_vms(self) -> MlopsVmsResponse:
        resp = await (
            self.db.table("mlops_vms")
            .select("*, mlops_teams(name)")
            .order("created_at", desc=True)
            .execute()
        )

        vms: list[MlopsVmEntry] = []
        for row in resp.data or []:
            team_info = row.get("mlops_teams")
            vms.append(
                MlopsVmEntry(
                    id=row["id"],
                    team_id=row["team_id"],
                    team_name=team_info.get("name") if isinstance(team_info, dict) else None,
                    challenge=row["challenge"],
                    status=row["status"],
                    public_ip=row.get("public_ip"),
                    endpoint_url=row.get("endpoint_url"),
                    expires_at=row.get("expires_at"),
                    created_at=row["created_at"],
                )
            )
        return MlopsVmsResponse(vms=vms)

    async def get_submissions(
        self, limit: int = 50, offset: int = 0
    ) -> MlopsSubmissionsResponse:
        resp = await (
            self.db.table("mlops_submissions")
            .select(
                "id, user_id, team_id, challenge, status, score, created_at, mlops_teams(name)",
                count="exact",
            )
            .order("created_at", desc=True)
            .range(offset, offset + limit - 1)
            .execute()
        )

        submissions: list[MlopsSubmissionEntry] = []
        for row in resp.data or []:
            team_info = row.get("mlops_teams")
            submissions.append(
                MlopsSubmissionEntry(
                    id=row["id"],
                    user_id=row["user_id"],
                    team_id=row.get("team_id"),
                    team_name=team_info.get("name") if isinstance(team_info, dict) else None,
                    challenge=row["challenge"],
                    status=row["status"],
                    score=row.get("score") or 0.0,
                    created_at=row["created_at"],
                )
            )
        return MlopsSubmissionsResponse(submissions=submissions, total=resp.count or 0)


# ---------------------------------------------------------------------------
# Overview
# ---------------------------------------------------------------------------


class AdminOverviewService:
    """Cross-competition snapshot for the admin landing page."""

    def __init__(self, db: AsyncClient, redis: aioredis.Redis):
        self.db = db
        self.redis = redis

    async def get_analytics(self) -> AdminOverviewAnalytics:
        total_users = await _count_profiles(self.db, None)
        datasc_users = await _count_profiles(self.db, "datasc")
        mlops_users = await _count_profiles(self.db, "mlops")
        datasc_teams = await _count_teams(self.db, "datasc_teams")
        mlops_teams = await _count_teams(self.db, "mlops_teams")

        datasc_subs_resp = await (
            self.db.table("datasc_submissions")
            .select("id", count="exact", head=True)
            .execute()
        )
        datasc_accepted_resp = await (
            self.db.table("datasc_submissions")
            .select("id", count="exact", head=True)
            .eq("status", "accepted")
            .execute()
        )
        mlops_subs_resp = await (
            self.db.table("mlops_submissions")
            .select("id", count="exact", head=True)
            .execute()
        )
        mlops_graded_resp = await (
            self.db.table("mlops_submissions")
            .select("id", count="exact", head=True)
            .eq("status", "graded")
            .execute()
        )

        try:
            queue_len = await self.redis.llen(_DS_QUEUE)
        except Exception:
            queue_len = 0

        return AdminOverviewAnalytics(
            total_users=total_users,
            total_teams=datasc_teams + mlops_teams,
            datasc_users=datasc_users,
            datasc_teams=datasc_teams,
            datasc_submissions=datasc_subs_resp.count or 0,
            datasc_accepted=datasc_accepted_resp.count or 0,
            mlops_users=mlops_users,
            mlops_teams=mlops_teams,
            mlops_submissions=mlops_subs_resp.count or 0,
            mlops_graded=mlops_graded_resp.count or 0,
            jobs_in_queue=queue_len,
        )


# ---------------------------------------------------------------------------
# Dependencies
# ---------------------------------------------------------------------------


def get_datasc_admin_service(db: SupabaseDbDep, redis: RedisDep) -> DatascAdminService:
    return DatascAdminService(db, redis)


def get_mlops_admin_service(db: SupabaseDbDep) -> MlopsAdminService:
    return MlopsAdminService(db)


def get_admin_overview_service(db: SupabaseDbDep, redis: RedisDep) -> AdminOverviewService:
    return AdminOverviewService(db, redis)
