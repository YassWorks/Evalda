import pytest
from docker.errors import ImageNotFound, NotFound

from app.src.mlops.shared import sandbox


class _Container:
    def __init__(self):
        self.removed = False

    def wait(self, timeout=None):
        return {"StatusCode": 0}

    def logs(self, **k):
        return b""

    def remove(self, force=False):
        self.removed = True


class _Images:
    def __init__(self, exists):
        self.exists = exists
        self.built = False

    def get(self, name):
        if self.exists:
            return object()
        raise ImageNotFound("absent")

    def build(self, **k):
        self.built = True
        return (object(), [])


class _Volumes:
    def __init__(self, missing=False):
        self.missing = missing

    def get(self, name):
        if self.missing:
            raise NotFound("no vol")
        return type("V", (), {"attrs": {"Mountpoint": "/var/lib/docker/volumes/x/_data"}})()


class _Networks:
    def __init__(self, exists):
        self.exists = exists
        self.created = False

    def get(self, name):
        if self.exists:
            return object()
        raise NotFound("no net")

    def create(self, name, **k):
        self.created = True
        return object()


class _Containers:
    def __init__(self):
        self.kwargs = None
        self.c = _Container()

    def run(self, image, **kwargs):
        self.image = image
        self.kwargs = kwargs
        return self.c


class FakeDocker:
    def __init__(self, image_exists=True, net_exists=True, vol_missing=False):
        self.images = _Images(image_exists)
        self.volumes = _Volumes(missing=vol_missing)
        self.networks = _Networks(net_exists)
        self.containers = _Containers()


def test_volume_mountpoint_ok():
    assert sandbox._volume_mountpoint(FakeDocker(), "v").endswith("_data")


def test_volume_mountpoint_missing_raises():
    with pytest.raises(sandbox.GradeSandboxError):
        sandbox._volume_mountpoint(FakeDocker(vol_missing=True), "v")


def test_ensure_image_builds_when_absent():
    d = FakeDocker(image_exists=False)
    sandbox.ensure_image(d, "serve_sla")
    assert d.images.built is True


def test_ensure_image_skips_when_present():
    d = FakeDocker(image_exists=True)
    sandbox.ensure_image(d, "serve_sla")
    assert d.images.built is False


def test_ensure_network_creates_when_absent():
    d = FakeDocker(net_exists=False)
    sandbox.ensure_network(d)
    assert d.networks.created is True


def test_run_grade_applies_hardening_and_returns_exit(monkeypatch):
    d = FakeDocker()
    monkeypatch.setattr(sandbox, "_client", lambda: d)
    code = sandbox.run_grade("serve_sla", "http://vm:8000", 99, "sub42")

    assert code == 0
    kw = d.containers.kwargs
    assert kw["cap_drop"] == ["ALL"]
    assert kw["read_only"] is True
    assert "no-new-privileges:true" in kw["security_opt"]
    assert kw["pids_limit"] and kw["mem_limit"]
    env = kw["environment"]
    assert env["MLOPS_TARGET_URL"] == "http://vm:8000"
    assert env["MLOPS_SEED"] == "99"
    assert env["MLOPS_RESULT_DIR"] == "/out"
    bind = next(iter(kw["volumes"].values()))
    assert bind["bind"] == "/out" and bind["mode"] == "rw"
    assert d.containers.c.removed is True  # always cleaned up
