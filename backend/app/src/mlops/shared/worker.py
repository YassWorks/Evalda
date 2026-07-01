"""MLOps Celery app — its own queue + Redis DB, never shared with the DS worker.

Provisioning blocks for minutes (VM boot wait), so it gets a separate queue + worker
to keep launch bursts from starving grading. Two workers + beat:

  celery -A app.src.mlops.shared.worker worker -Q mlops_grade --concurrency=2
  celery -A app.src.mlops.shared.worker worker -Q mlops_provision --concurrency=4
  celery -A app.src.mlops.shared.worker beat   # drives the VM reaper (TTL + end-sweep)
"""

from celery import Celery

from app.src.mlops.shared.settings import mlops_settings

celery_app = Celery(
    "mlops_worker",
    broker=mlops_settings.redis_url,
    backend=mlops_settings.redis_url,
)

_TASK = "app.src.mlops.shared.tasks.{}"

celery_app.conf.update(
    task_serializer="json",
    result_serializer="json",
    accept_content=["json"],
    task_acks_late=True,
    worker_prefetch_multiplier=1,
    task_routes={
        _TASK.format("grade_submission"): {"queue": mlops_settings.queue},
        **{
            _TASK.format(name): {"queue": mlops_settings.provision_queue}
            for name in (
                "provision_vm_task",
                "teardown_vm_task",
                "reap_expired_vms",
                "cleanup_tf_task",
            )
        },
    },
    beat_schedule={
        "mlops-reap-expired-vms": {
            "task": _TASK.format("reap_expired_vms"),
            "schedule": float(mlops_settings.reap_interval_seconds),
        },
    },
)

# register tasks (celery_app is already defined above, so no circular import)
from app.src.mlops.shared import tasks  # noqa: E402,F401
