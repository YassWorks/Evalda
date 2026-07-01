import hmac

from fastapi import APIRouter, HTTPException, Request
from slowapi.util import get_remote_address

from app.src.auth.limiter import limiter
from app.src.db.client import SupabaseDbDep
from app.src.models.invite import InviteVerifyRequest, InviteVerifyResponse
from app.src.settings.settings import settings

router = APIRouter(prefix="/auth", tags=["Auth"])


def _resolve_competition(code: str) -> str | None:
    """Map an invite code to its competition using a constant-time compare."""
    known = [
        (settings.datasc_code, "datasc"),
        (settings.mlops_code, "mlops"),
    ]
    for valid_code, competition in known:
        if valid_code and hmac.compare_digest(code, valid_code):
            return competition
    return None


@router.post("/verify-invite", response_model=InviteVerifyResponse)
@limiter.limit("5/minute", key_func=get_remote_address)
async def verify_invite(
    request: Request,
    payload: InviteVerifyRequest,
    db: SupabaseDbDep,
):
    """Validate an invite code and confirm the email is whitelisted for that competition."""
    competition = _resolve_competition(payload.code)
    if competition is None:
        raise HTTPException(status_code=400, detail="Invalid competition code.")

    response = await (
        db.table("team_whitelist")
        .select("email")
        .eq("email", payload.email.lower())
        .eq("competition", competition)
        .limit(1)
        .execute()
    )

    if not response.data:
        raise HTTPException(
            status_code=403,
            detail="This email is not on the participant list for this competition.",
        )

    return InviteVerifyResponse(competition=competition)
