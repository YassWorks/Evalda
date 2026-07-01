from fastapi import APIRouter, Depends, Query, Request

from app.src.auth.limiter import limiter
from app.src.auth.rules import get_current_user
from app.src.services.mlops_vm_service import (
    MlopsVmService,
    get_mlops_vm_service,
)
from app.utils.logger import get_logger

router = APIRouter(prefix="/mlops/vm", tags=["MLOps VM"])

logger = get_logger(__name__)


@router.post("")
@limiter.limit("5/minute")
async def launch_vm(
    request: Request,
    challenge: str = Query(...),
    current_user=Depends(get_current_user),
    vm_service: MlopsVmService = Depends(get_mlops_vm_service),
):
    """Provision the team's VM for a challenge (on-demand; starts its TTL clock)."""
    return await vm_service.launch(current_user, challenge)


@router.get("")
@limiter.limit("30/minute")
async def get_vm(
    request: Request,
    challenge: str = Query(...),
    current_user=Depends(get_current_user),
    vm_service: MlopsVmService = Depends(get_mlops_vm_service),
):
    """Poll the team's VM for a challenge; returns SSH + endpoint while it's running."""
    return await vm_service.get_vm(current_user, challenge)
