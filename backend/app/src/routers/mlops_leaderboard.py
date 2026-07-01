from fastapi import APIRouter, Depends, Request
from slowapi.util import get_remote_address

from app.src.auth.limiter import limiter
from app.src.auth.rules import try_extract_user_id
from app.src.models.mlops_leaderboard import MlopsLeaderboardResponse
from app.src.services.mlops_leaderboard_service import (
    MlopsLeaderboardService,
    get_mlops_leaderboard_service,
)

router = APIRouter(tags=["MLOps Leaderboard"])


@router.get("/mlops/leaderboard", response_model=MlopsLeaderboardResponse)
@limiter.limit("10/minute", key_func=get_remote_address)
async def get_leaderboard(
    request: Request,
    service: MlopsLeaderboardService = Depends(get_mlops_leaderboard_service),
):
    """
    Public MLOps leaderboard.

    * Authenticated callers see their own team name; everyone else is anonymous.
    * During the blind window scores are frozen at the pre-blind Redis snapshot.
    """
    caller_user_id = try_extract_user_id(request)
    return await service.get_leaderboard(caller_user_id)
