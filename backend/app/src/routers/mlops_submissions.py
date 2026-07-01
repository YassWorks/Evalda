from fastapi import APIRouter, Depends, Query, Request

from app.src.auth.limiter import limiter
from app.src.auth.rules import get_current_user
from app.src.services.mlops_submissions_service import (
    MlopsSubmissionsService,
    get_mlops_submissions_service,
)
from app.utils.logger import get_logger

router = APIRouter(prefix="/mlops/submissions", tags=["MLOps Submissions"])

logger = get_logger(__name__)


@router.get("")
@limiter.limit("10/minute")
async def get_my_submissions(
    request: Request,
    current_user=Depends(get_current_user),
    submissions_service: MlopsSubmissionsService = Depends(get_mlops_submissions_service),
):
    """Fetches all submissions for the currently authenticated user."""
    return await submissions_service.get_my_submissions(current_user)


@router.get("/team")
@limiter.limit("10/minute")
async def get_team_sub(
    request: Request,
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1, le=100),
    current_user=Depends(get_current_user),
    submissions_service: MlopsSubmissionsService = Depends(get_mlops_submissions_service),
):
    """Fetches paginated submissions for the team of the currently authenticated user."""
    return await submissions_service.get_team_submissions(
        current_user, page=page, page_size=page_size
    )


@router.get("/remaining")
@limiter.limit("20/minute")
async def get_submissions_remaining(
    request: Request,
    challenge: str = Query(...),
    current_user=Depends(get_current_user),
    submissions_service: MlopsSubmissionsService = Depends(get_mlops_submissions_service),
):
    """Returns how many attempts the current user's team has left for a challenge."""
    return await submissions_service.get_remaining(current_user, challenge)


@router.post("")
@limiter.limit("1/minute")
async def submit_solution(
    request: Request,
    challenge: str = Query(...),
    current_user=Depends(get_current_user),
    submissions_service: MlopsSubmissionsService = Depends(get_mlops_submissions_service),
):
    """Grade the team's running VM for a challenge (black-box)."""
    return await submissions_service.submit(current_user, challenge)
