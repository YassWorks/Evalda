from app.src.mlops.shared.settings import mlops_settings


def test_redis_url_uses_isolated_db_index():
    url = mlops_settings.redis_url
    assert url.endswith(f"/{mlops_settings.redis_db_index}")
    assert mlops_settings.redis_db_index != 0  # never the DS default DB


def test_stream_key_namespaced():
    key = mlops_settings.stream_key("abc")
    assert key.startswith(mlops_settings.key_prefix)
    assert key == "mlops:verdict_stream:abc"


def test_image_and_dockerfile_per_challenge():
    assert mlops_settings.image_name("serve_sla") == "mlops-grader-serve_sla"
    assert mlops_settings.dockerfile("serve_sla") == "challenges/serve_sla/Dockerfile"


def test_build_context_points_at_mlops_root():
    assert mlops_settings.build_context.name == "mlops"


def test_queue_and_result_volume_defaults():
    assert mlops_settings.queue == "mlops_grade"
    assert mlops_settings.result_volume == "mlops_results_vol"


def test_slots_per_account(monkeypatch):
    monkeypatch.setattr(mlops_settings, "account_vcpu_limit", 8)
    monkeypatch.setattr(mlops_settings, "instance_vcpus", 2)
    assert mlops_settings.slots_per_account == 4
    monkeypatch.setattr(mlops_settings, "instance_vcpus", 1)
    assert mlops_settings.slots_per_account == 8
