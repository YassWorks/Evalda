import asyncio
from datetime import datetime, timezone

from app.utils.logger import get_logger
from supabase import AsyncClient
import docker

logger = get_logger(__name__)

try:
    docker_client = docker.from_env()
except Exception as e:
    logger.error(f"Failed to initialize Docker client: {e}")
    docker_client = None


async def prune_docker_containers():
    """Prunes stopped docker containers using the Python SDK."""
    if not docker_client:
        logger.warning("Docker client not available, skipping prune.")
        return

    try:
        loop = asyncio.get_running_loop()

        result = await loop.run_in_executor(
            None, lambda: docker_client.containers.prune(filters={"until": "5m"})
        )

        reclaimed = result.get("SpaceReclaimed", 0)
        deleted_count = len(result.get("ContainersDeleted") or [])

        if deleted_count > 0:
            logger.info(
                f"Docker Janitor: Deleted {deleted_count} containers. Reclaimed {reclaimed} bytes."
            )

    except Exception as e:
        logger.error(f"Docker Janitor error: {e}")


async def prune_storage_files(db: AsyncClient):
    """Fetches expired files from DB and deletes them via Storage API."""
    try:
        response = await db.rpc("datasc_get_expired_submissions").execute()

        files_to_delete = [row["name"] for row in response.data]

        if not files_to_delete:
            return

        logger.info(
            f"Storage Janitor found {len(files_to_delete)} old files. Deleting..."
        )

        await db.storage.from_("datasc_submissions").remove(files_to_delete)

        logger.info(f"Storage Janitor deleted {len(files_to_delete)} files.")

    except Exception as e:
        logger.error(f"Storage Janitor error: {e}")


async def background_janitor_loop(db: AsyncClient):
    """Main loop for all background maintenance tasks."""
    logger.info("Background Janitor Service started.")

    while True:
        await prune_docker_containers()
        await prune_storage_files(db)

        await asyncio.sleep(600)  # 10 mins


def mlops_vm_sweep() -> list[str]:
    """Terminate challenge VMs whose challenge window has closed — or all of them once the
    competition has ended. Tag-based via boto3: no DB row, no terraform state needed, so
    orphans get caught too. Sweeps every account the fleet spans. This is the backstop;
    the Celery beat reaper does the clean, batched teardown."""
    from app.src.db.client import get_sync_client
    from app.src.mlops.shared import schedule
    from app.src.mlops.shared.infra import accounts, aws
    from app.src.mlops.shared.settings import mlops_settings

    now = datetime.now(timezone.utc)
    end = mlops_settings.competition_window(now)["end"]
    comp_ended = end is not None and now >= end

    windows = get_sync_client().table("mlops_challenge_windows").select("*").execute().data
    closed = schedule.closed_challenges(windows, now)

    killed: list[str] = []
    for account in accounts.discover():
        ids = [
            v["instance_id"]
            for v in aws.find_expired(account, closed_challenges=closed, include_all=comp_ended)
        ]
        aws.terminate(ids, account)
        killed += ids
    return killed


async def mlops_vm_janitor_loop():
    """Independent of Celery beat — if beat is down, this still kills runaway VMs."""
    from app.src.mlops.shared.settings import mlops_settings

    logger.info("MLOps VM Janitor started.")
    loop = asyncio.get_running_loop()
    while True:
        try:
            await loop.run_in_executor(None, mlops_vm_sweep)
        except Exception as e:
            logger.error(f"MLOps VM Janitor error: {e}")
        await asyncio.sleep(mlops_settings.reap_interval_seconds)
