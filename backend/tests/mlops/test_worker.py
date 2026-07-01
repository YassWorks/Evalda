from app.src.mlops.shared.settings import mlops_settings
from app.src.mlops.shared.worker import celery_app

TASK = "app.src.mlops.shared.tasks.grade_submission"


def test_app_name_is_separate_from_ds():
    assert celery_app.main == "mlops_worker"


def test_grade_task_registered():
    assert TASK in celery_app.tasks


def test_task_routed_to_mlops_queue():
    assert celery_app.conf.task_routes[TASK]["queue"] == mlops_settings.queue


def test_broker_uses_isolated_redis_db():
    assert celery_app.conf.broker_url.endswith(f"/{mlops_settings.redis_db_index}")
