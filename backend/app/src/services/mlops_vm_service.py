from datetime import datetime, timedelta, timezone

from fastapi import Depends, HTTPException
from supabase import AsyncClient

from app.src.db.client import SupabaseDbDep
from app.src.mlops.shared import schedule
from app.src.mlops.shared.infra import accounts
from app.src.mlops.shared.settings import mlops_settings
from app.src.mlops.shared.tasks import provision_vm_task
from app.utils.logger import get_logger

logger = get_logger(__name__)


class MlopsVmService:
    """On-demand VM lifecycle for a team: launch a challenge VM, poll its status.

    The rules live here + in the atomic claim RPC: one VM per team per challenge, no
    regeneration once played, one challenge at a time, and a per-account vCPU cap. The
    sequential unlock (only the open challenge is launchable) is gated off the schedule.
    """

    def __init__(self, db: AsyncClient):
        self.db = db

    async def launch(self, current_user, challenge: str) -> dict:
        if challenge not in mlops_settings.challenges:
            raise HTTPException(status_code=404, detail="Unknown challenge.")

        if not mlops_settings.competition_window()["is_open"]:
            raise HTTPException(status_code=403, detail="The competition is not open.")

        # sequential unlock: only the challenge whose schedule window is open can launch.
        windows = (await self.db.table("mlops_challenge_windows").select("*").execute()).data
        if not schedule.is_open(windows, challenge):
            raise HTTPException(
                status_code=403,
                detail="This challenge is not open right now.",
            )

        team_id = await self._get_team_id(current_user)

        # Reclaim a stale 'provisioning' row first (lost task / dead worker / failed
        # enqueue is OUR fault): delete it so the atomic claim's replay check won't treat
        # it as already-played. A genuinely in-flight or finished row is reported as-is.
        # ponytail: no terraform destroy here — a stale row almost never has AWS resources
        # (the task never ran); the janitor backstops any orphan instance.
        existing = await (
            self.db.table("mlops_vms")
            .select("id, status, created_at")
            .eq("team_id", team_id)
            .eq("challenge", challenge)
            .limit(1)
            .execute()
        )
        if existing.data:
            row = existing.data[0]
            if row["status"] == "provisioning" and self._is_stale(row.get("created_at")):
                await self.db.table("mlops_vms").delete().eq("id", row["id"]).execute()
                logger.warning(f"[mlops][vm] reclaimed stale provisioning row {row['id']}")
            elif row["status"] == "provisioning":
                raise HTTPException(
                    status_code=409,
                    detail="A VM for this challenge is still being provisioned.",
                )
            else:
                raise HTTPException(
                    status_code=409,
                    detail="This challenge has already been started and cannot be relaunched.",
                )

        # Atomic slot claim: replay + one-at-a-time + capacity + insert under one DB lock,
        # so the window-open provisioning burst can't over-commit an account's vCPU quota.
        pool = accounts.discover()
        if not pool:
            raise HTTPException(status_code=503, detail="No provisioning accounts configured.")
        claim = await self.db.rpc(
            "mlops_claim_vm_slot",
            {
                "p_team_id": team_id,
                "p_challenge": challenge,
                "p_accounts": [a.id for a in pool],
                "p_slots_per_account": mlops_settings.slots_per_account,
            },
        ).execute()
        result = claim.data[0] if claim.data else {"status": "no_capacity"}
        status = result.get("status")

        if status == "busy":
            raise HTTPException(
                status_code=409, detail="You can only run one challenge at a time."
            )
        if status == "already_played":
            raise HTTPException(
                status_code=409,
                detail="This challenge has already been started and cannot be relaunched.",
            )
        if status == "no_capacity":
            raise HTTPException(
                status_code=503,
                detail="All challenge VMs are in use right now. Please try again shortly.",
            )
        if status != "ok" or not result.get("vm_id"):
            logger.error(f"[mlops][vm] claim returned unexpected result: {result}")
            raise HTTPException(status_code=500, detail="Could not create VM record.")

        vm_id = result["vm_id"]
        try:
            provision_vm_task.delay(vm_id)
        except Exception as exc:
            # broker unreachable — don't leave an orphan provisioning row behind.
            await self.db.table("mlops_vms").delete().eq("id", vm_id).execute()
            logger.error(f"[mlops][vm] enqueue failed, rolled back {vm_id}: {exc}", exc_info=True)
            raise HTTPException(
                status_code=503, detail="Could not start provisioning. Please try again."
            )
        logger.info(
            f"[mlops][vm] launch queued: team={team_id} challenge={challenge} "
            f"vm={vm_id} account={result.get('account')}"
        )
        return {"vm_id": vm_id, "challenge": challenge, "status": "provisioning"}

    @staticmethod
    def _is_stale(created_at: str | None) -> bool:
        """A provisioning row older than the worst-case provision time is dead."""
        created = mlops_settings._parse_iso(created_at) if created_at else None
        if created is None:
            return True  # no timestamp to trust — treat as reclaimable
        cutoff = datetime.now(timezone.utc) - timedelta(
            minutes=mlops_settings.provision_timeout_minutes
        )
        return created < cutoff

    async def get_vm(self, current_user, challenge: str) -> dict:
        team_id = await self._get_team_id(current_user)
        resp = await (
            self.db.table("mlops_vms")
            .select("*")
            .eq("team_id", team_id)
            .eq("challenge", challenge)
            .limit(1)
            .execute()
        )
        if not resp.data:
            raise HTTPException(status_code=404, detail="No VM for this challenge.")
        return self._project(resp.data[0])

    @staticmethod
    def _project(row: dict) -> dict:
        """Curated view — the SSH key + connection details are only meaningful (and
        only returned) while the VM is running."""
        running = row["status"] == "running"
        public_ip = row.get("public_ip")
        return {
            "id": row["id"],  # lets the client reconnect the provisioning stream after a reload
            "challenge": row["challenge"],
            "status": row["status"],
            "endpoint_url": row.get("endpoint_url"),
            "public_ip": public_ip,
            "ssh_user": "ubuntu" if running else None,
            "ssh_private_key": row.get("ssh_private_key") if running else None,
            "ssh_command": (
                f"ssh -i <key.pem> ubuntu@{public_ip}"
                if running and public_ip
                else None
            ),
            "expires_at": row.get("expires_at"),
        }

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


def get_mlops_vm_service(db: SupabaseDbDep) -> MlopsVmService:
    return MlopsVmService(db)
