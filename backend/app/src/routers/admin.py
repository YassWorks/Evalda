from fastapi import APIRouter, Depends, HTTPException, Query, Request

from app.src.auth.limiter import limiter
from app.src.auth.rules import get_current_user
from app.src.db.client import SupabaseDbDep
from app.src.models.admin import (
    AdminOverviewAnalytics,
    DatascAdminAnalytics,
    DatascAdminTeamEntry,
    DatascScoreDistributionResponse,
    DatascSubmissionsOverTimeResponse,
    DatascSubmissionsResponse,
    MlopsAdminAnalytics,
    MlopsAdminTeamEntry,
    MlopsChallengeBreakdownResponse,
    MlopsSubmissionsOverTimeResponse,
    MlopsSubmissionsResponse,
    MlopsVmsResponse,
)
from app.src.services.admin_service import (
    AdminOverviewService,
    DatascAdminService,
    MlopsAdminService,
    get_admin_overview_service,
    get_datasc_admin_service,
    get_mlops_admin_service,
)
from app.utils.logger import get_logger

logger = get_logger(__name__)

router = APIRouter(prefix="/admin", tags=["Admin"])


async def require_admin(db: SupabaseDbDep, current_user=Depends(get_current_user)):
    response = await (
        db.table("profiles")
        .select("role")
        .eq("id", current_user.id)
        .single()
        .execute()
    )

    if not response.data or response.data.get("role") != "admin":
        raise HTTPException(status_code=403, detail="Admin access required")

    return current_user


# ---------------------------------------------------------------------------
# Overview
# ---------------------------------------------------------------------------


@router.get("/overview", response_model=AdminOverviewAnalytics)
@limiter.limit("30/minute")
async def get_overview(
    request: Request,
    _admin=Depends(require_admin),
    service: AdminOverviewService = Depends(get_admin_overview_service),
):
    """Return cross-competition overview numbers."""
    return await service.get_analytics()


# ---------------------------------------------------------------------------
# Data Science
# ---------------------------------------------------------------------------


@router.get("/datasc/analytics", response_model=DatascAdminAnalytics)
@limiter.limit("30/minute")
async def get_datasc_analytics(
    request: Request,
    _admin=Depends(require_admin),
    service: DatascAdminService = Depends(get_datasc_admin_service),
):
    """Return Data Science admin analytics."""
    return await service.get_analytics()


@router.get(
    "/datasc/submissions-over-time",
    response_model=DatascSubmissionsOverTimeResponse,
)
@limiter.limit("30/minute")
async def get_datasc_submissions_over_time(
    request: Request,
    _admin=Depends(require_admin),
    service: DatascAdminService = Depends(get_datasc_admin_service),
):
    """Return hourly Data Science submission counts by status."""
    return await service.get_submissions_over_time()


@router.get(
    "/datasc/score-distribution",
    response_model=DatascScoreDistributionResponse,
)
@limiter.limit("30/minute")
async def get_datasc_score_distribution(
    request: Request,
    _admin=Depends(require_admin),
    service: DatascAdminService = Depends(get_datasc_admin_service),
):
    """Return accepted submission score distribution for Data Science."""
    return await service.get_score_distribution()


@router.get("/datasc/teams", response_model=list[DatascAdminTeamEntry])
@limiter.limit("30/minute")
async def get_datasc_teams(
    request: Request,
    _admin=Depends(require_admin),
    service: DatascAdminService = Depends(get_datasc_admin_service),
):
    """Return Data Science teams sorted by best score."""
    return await service.get_teams()


@router.get("/datasc/submissions", response_model=DatascSubmissionsResponse)
@limiter.limit("30/minute")
async def get_datasc_submissions(
    request: Request,
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    _admin=Depends(require_admin),
    service: DatascAdminService = Depends(get_datasc_admin_service),
):
    """Return recent Data Science submissions."""
    return await service.get_submissions(limit=limit, offset=offset)


# ---------------------------------------------------------------------------
# MLOps
# ---------------------------------------------------------------------------


@router.get("/mlops/analytics", response_model=MlopsAdminAnalytics)
@limiter.limit("30/minute")
async def get_mlops_analytics(
    request: Request,
    _admin=Depends(require_admin),
    service: MlopsAdminService = Depends(get_mlops_admin_service),
):
    """Return MLOps admin analytics."""
    return await service.get_analytics()


@router.get(
    "/mlops/submissions-over-time",
    response_model=MlopsSubmissionsOverTimeResponse,
)
@limiter.limit("30/minute")
async def get_mlops_submissions_over_time(
    request: Request,
    _admin=Depends(require_admin),
    service: MlopsAdminService = Depends(get_mlops_admin_service),
):
    """Return hourly MLOps submission counts by challenge and status."""
    return await service.get_submissions_over_time()


@router.get(
    "/mlops/challenge-breakdown",
    response_model=MlopsChallengeBreakdownResponse,
)
@limiter.limit("30/minute")
async def get_mlops_challenge_breakdown(
    request: Request,
    _admin=Depends(require_admin),
    service: MlopsAdminService = Depends(get_mlops_admin_service),
):
    """Return per-challenge MLOps statistics."""
    return await service.get_challenge_breakdown()


@router.get("/mlops/teams", response_model=list[MlopsAdminTeamEntry])
@limiter.limit("30/minute")
async def get_mlops_teams(
    request: Request,
    _admin=Depends(require_admin),
    service: MlopsAdminService = Depends(get_mlops_admin_service),
):
    """Return MLOps teams sorted by best score."""
    return await service.get_teams()


@router.get("/mlops/vms", response_model=MlopsVmsResponse)
@limiter.limit("30/minute")
async def get_mlops_vms(
    request: Request,
    _admin=Depends(require_admin),
    service: MlopsAdminService = Depends(get_mlops_admin_service),
):
    """Return MLOps VM inventory."""
    return await service.get_vms()


@router.get("/mlops/submissions", response_model=MlopsSubmissionsResponse)
@limiter.limit("30/minute")
async def get_mlops_submissions(
    request: Request,
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    _admin=Depends(require_admin),
    service: MlopsAdminService = Depends(get_mlops_admin_service),
):
    """Return recent MLOps submissions."""
    return await service.get_submissions(limit=limit, offset=offset)
