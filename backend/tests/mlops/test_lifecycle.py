import asyncio
from datetime import datetime, timedelta, timezone

import pytest
from fastapi import HTTPException

from app.src.mlops.shared import status as status_mod
from app.src.mlops.shared import tasks
from app.src.mlops.shared.infra import aws as aws_mod
from app.src.mlops.shared.infra import accounts as accounts_mod
from app.src.mlops.shared.infra.accounts import Account
from app.src.mlops.shared.settings import mlops_settings
from app.utils import janitor
from app.src.services import mlops_submissions_service as subs_mod
from app.src.services import mlops_vm_service as vm_mod
from app.src.services.mlops_leaderboard_service import MlopsLeaderboardService
from app.src.services.mlops_submissions_service import MlopsSubmissionsService
from app.src.services.mlops_vm_service import MlopsVmService

_ACCT = Account(id="1", access_key="k", secret_key="s", vpc_id="vpc-1", subnet_id="subnet-1")


class _User:
    def __init__(self, uid="u1"):
        self.id = uid


@pytest.fixture(autouse=True)
def _stub_redis(monkeypatch):
    """provision_vm_task publishes to the live MLOps Redis; stub it for unit tests."""
    events = []
    monkeypatch.setattr(tasks.redis_client, "xadd", lambda key, payload: events.append((key, payload)))
    monkeypatch.setattr(tasks.redis_client, "expire", lambda *a, **k: None)
    return events


# =============================================================== status accounting
@pytest.mark.parametrize(
    "st, counts",
    [
        ("graded", True),
        ("failed_correctness", True),
        ("unreachable", True),      # their fault — didn't serve / wrong port
        ("predict_failed", True),   # their fault
        ("bad_response", True),     # their fault
        ("grader_error", False),    # our fault
        ("error", False),           # our infra
        ("pending", False),         # in-flight
        ("grading", False),         # in-flight
    ],
)
def test_counts_toward_quota(st, counts):
    assert status_mod.counts_toward_quota(st) is counts


# =============================================================== schedule helpers
def test_schedule_helpers():
    from app.src.mlops.shared import schedule

    now = datetime(2026, 6, 26, 12, tzinfo=timezone.utc)
    rows = [
        {"challenge": "serve_sla",
         "opens_at": (now - timedelta(hours=2)).isoformat(),
         "closes_at": (now - timedelta(hours=1)).isoformat()},   # closed
        {"challenge": "scale_out",
         "opens_at": (now - timedelta(minutes=10)).isoformat(),
         "closes_at": (now + timedelta(hours=1)).isoformat()},   # active
    ]
    # empty schedule => dev mode, everything open
    assert schedule.is_open([], "serve_sla", now) is True
    # populated schedule enforces the window
    assert schedule.is_open(rows, "serve_sla", now) is False     # closed
    assert schedule.is_open(rows, "scale_out", now) is True      # active
    assert schedule.is_open(rows, "toxic_pie", now) is False     # no row => not open
    # closed set drives the janitor sweep
    assert schedule.closed_challenges(rows, now) == {"serve_sla"}
    assert schedule.closes_at(rows, "scale_out") == _parse_window(rows[1]["closes_at"])


def _parse_window(s):
    from app.src.mlops.shared import schedule
    return schedule._parse(s)


# =============================================================== competition window
def _iso(dt):
    return dt.isoformat()


def test_window_always_open_when_unset(monkeypatch):
    monkeypatch.setattr(mlops_settings, "competition_start", "")
    monkeypatch.setattr(mlops_settings, "competition_end", "")
    w = mlops_settings.competition_window()
    assert w["is_open"] is True and w["in_blind"] is False


def test_window_open_blind_and_closed(monkeypatch):
    start = datetime(2026, 6, 23, 10, tzinfo=timezone.utc)
    end = start + timedelta(hours=6)
    monkeypatch.setattr(mlops_settings, "competition_start", _iso(start))
    monkeypatch.setattr(mlops_settings, "competition_end", _iso(end))
    monkeypatch.setattr(mlops_settings, "blind_duration_hours", 1.0)

    before = mlops_settings.competition_window(start - timedelta(minutes=1))
    mid = mlops_settings.competition_window(start + timedelta(hours=2))
    blind = mlops_settings.competition_window(end - timedelta(minutes=30))
    after = mlops_settings.competition_window(end + timedelta(minutes=1))

    assert before["is_open"] is False
    assert mid["is_open"] is True and mid["in_blind"] is False
    assert blind["is_open"] is True and blind["in_blind"] is True
    assert after["is_open"] is False and after["in_blind"] is True


# =============================================================== lifecycle tasks
class _SyncResp:
    def __init__(self, data=None, count=None):
        self.data, self.count = data, count


class _SyncTable:
    def __init__(self, db):
        self.db = db
        self._op = "select"
        self._payload = None
        self._eq = {}

    def select(self, *a, **k):
        self._op = "select"
        return self

    def update(self, payload):
        self._op = "update"
        self._payload = payload
        return self

    def delete(self):
        self._op = "delete"
        return self

    def eq(self, col, val):
        self._eq[col] = val
        return self

    @property
    def not_(self):
        return self

    def in_(self, *a, **k):
        return self

    def single(self):
        return self

    def execute(self):
        if self._op == "update":
            self.db.updates.append({"id": self._eq.get("id"), **self._payload})
            return _SyncResp(None)
        if self._op == "delete":
            self.db.deletes.append(self._eq.get("id"))
            return _SyncResp(None)
        return _SyncResp(self.db.data)


class _SyncDb:
    def __init__(self, data):
        self.data = data
        self.updates = []
        self.deletes = []
        self.rpcs = []

    def table(self, name):
        return _SyncTable(self)

    def rpc(self, name, params):
        self.rpcs.append((name, params))
        return _SyncRpc()


class _SyncRpc:
    def execute(self):
        return _SyncResp(None)


def test_provision_vm_task_marks_running(monkeypatch, _stub_redis):
    # account pre-set on the row -> _assign_account short-circuits (no AWS/DB capacity scan)
    db = _SyncDb({"id": "vm1", "challenge": "serve_sla", "team_id": "t1", "account": "1"})
    monkeypatch.setattr(tasks, "get_sync_client", lambda: db)
    monkeypatch.setattr(
        tasks.infra,
        "provision_vm",
        lambda c, t, a: {
            "instance_id": "i-1",
            "endpoint_url": "http://5.5.5.5:8080",
            "public_ip": "5.5.5.5",
            "ssh_private_key": "KEY",
        },
    )
    tasks.provision_vm_task.apply(args=["vm1"]).get()
    upd = db.updates[-1]
    assert upd["status"] == "running"
    assert upd["endpoint_url"] == "http://5.5.5.5:8080"
    assert upd["ssh_private_key"] == "KEY"
    assert "expires_at" in upd
    # streamed lifecycle: provisioning → running, and the key never hits Redis
    streamed = [p["status"] for _, p in _stub_redis]
    assert streamed == ["provisioning", "running"]
    assert all("ssh_private_key" not in p for _, p in _stub_redis)


def test_provision_vm_task_reclaims_slot_on_failure(monkeypatch, _stub_redis):
    # our-side failure must NOT lock the team out: clean up + delete the row so they
    # can relaunch (no lingering 'error' row to trip the unique/replay gate).
    db = _SyncDb({"id": "vm1", "challenge": "serve_sla", "team_id": "t1", "account": "1"})
    torn = []
    monkeypatch.setattr(tasks, "get_sync_client", lambda: db)
    monkeypatch.setattr(tasks.infra, "teardown_vm", lambda c, t, a: torn.append((c, t)))

    def boom(c, t, a):
        raise RuntimeError("nope")

    monkeypatch.setattr(tasks.infra, "provision_vm", boom)
    with pytest.raises(RuntimeError):
        tasks.provision_vm_task.apply(args=["vm1"]).get()
    assert torn == [("serve_sla", "t1")]   # partial resources cleaned
    assert db.deletes == ["vm1"]           # slot freed for relaunch
    assert _stub_redis[-1][1]["status"] == "error"  # client sees the failure


def test_reap_reclaims_stuck_provisioning(monkeypatch):
    now = datetime.now(timezone.utc)
    rows = [
        {"id": "stuck", "challenge": "serve_sla", "team_id": "A", "status": "provisioning",
         "expires_at": None,
         "created_at": (now - timedelta(minutes=30)).isoformat()},
        {"id": "young", "challenge": "serve_sla", "team_id": "B", "status": "provisioning",
         "expires_at": None,
         "created_at": (now - timedelta(minutes=2)).isoformat()},
    ]
    db = _SyncDb(rows)
    torn = []
    monkeypatch.setattr(tasks, "get_sync_client", lambda: db)
    monkeypatch.setattr(tasks.infra, "teardown_vm", lambda c, t, a: torn.append(t))
    monkeypatch.setattr(
        mlops_settings, "competition_window", lambda now=None: {"end": None}
    )
    monkeypatch.setattr(mlops_settings, "provision_timeout_minutes", 20)
    out = tasks.reap_expired_vms.apply().get()
    assert out["reclaimed"] == ["stuck"] and out["reaped"] == []
    assert db.deletes == ["stuck"] and torn == ["A"]  # young one left alone


def test_teardown_vm_task(monkeypatch):
    db = _SyncDb({"id": "vm1", "challenge": "serve_sla", "team_id": "t1"})
    torn = []
    monkeypatch.setattr(tasks, "get_sync_client", lambda: db)
    monkeypatch.setattr(tasks.infra, "teardown_vm", lambda c, t, a: torn.append((c, t)))
    tasks.teardown_vm_task.apply(args=["vm1"]).get()
    assert torn == [("serve_sla", "t1")]
    assert db.updates[-1]["status"] == "terminated"


def _stub_reap_terminate(monkeypatch):
    """Capture the parallel batch-terminate + cleanup dispatch the reaper now uses."""
    killed = []
    monkeypatch.setattr(tasks.aws, "terminate", lambda ids, account=None: killed.extend(ids))
    monkeypatch.setattr(tasks.accounts, "get", lambda aid: _ACCT)
    monkeypatch.setattr(tasks.cleanup_tf_task, "delay", lambda *a, **k: None)
    return killed


def test_reap_destroys_expired_and_keeps_fresh(monkeypatch):
    now = datetime.now(timezone.utc)
    rows = [
        {"id": "old", "challenge": "serve_sla", "team_id": "A", "account": "1",
         "instance_id": "i-old", "expires_at": (now - timedelta(minutes=5)).isoformat()},
        {"id": "fresh", "challenge": "serve_sla", "team_id": "B", "account": "1",
         "instance_id": "i-fresh", "expires_at": (now + timedelta(hours=1)).isoformat()},
    ]
    db = _SyncDb(rows)
    monkeypatch.setattr(tasks, "get_sync_client", lambda: db)
    killed = _stub_reap_terminate(monkeypatch)
    monkeypatch.setattr(
        mlops_settings, "competition_window", lambda now=None: {"end": None}
    )
    out = tasks.reap_expired_vms.apply().get()
    assert out["reaped"] == ["old"]
    assert killed == ["i-old"]                       # only the expired VM terminated
    assert {"id": "old", "status": "terminated"} in db.updates


def test_reap_competition_end_sweeps_all(monkeypatch):
    now = datetime.now(timezone.utc)
    rows = [
        {"id": "a", "challenge": "serve_sla", "team_id": "A", "account": "1",
         "instance_id": "i-a", "expires_at": (now + timedelta(hours=2)).isoformat()},
        {"id": "b", "challenge": "serve_sla", "team_id": "B", "account": "2",
         "instance_id": "i-b", "expires_at": None},
    ]
    db = _SyncDb(rows)
    monkeypatch.setattr(tasks, "get_sync_client", lambda: db)
    killed = _stub_reap_terminate(monkeypatch)
    monkeypatch.setattr(
        mlops_settings,
        "competition_window",
        lambda now=None: {"end": datetime.now(timezone.utc) - timedelta(minutes=1)},
    )
    out = tasks.reap_expired_vms.apply().get()
    assert set(out["reaped"]) == {"a", "b"}
    assert set(killed) == {"i-a", "i-b"}             # both accounts terminated in parallel


def test_reap_leaves_rows_whose_account_failed_to_terminate(monkeypatch):
    now = datetime.now(timezone.utc)
    rows = [{"id": "x", "challenge": "serve_sla", "team_id": "A", "account": "1",
             "instance_id": "i-x", "expires_at": (now - timedelta(minutes=5)).isoformat()}]
    db = _SyncDb(rows)
    monkeypatch.setattr(tasks, "get_sync_client", lambda: db)
    monkeypatch.setattr(tasks.accounts, "get", lambda aid: _ACCT)

    def boom(ids, account=None):
        raise RuntimeError("EC2 down")

    monkeypatch.setattr(tasks.aws, "terminate", boom)
    monkeypatch.setattr(mlops_settings, "competition_window", lambda now=None: {"end": None})
    out = tasks.reap_expired_vms.apply().get()
    assert out["reaped"] == []                       # not finalized — next sweep retries
    assert db.updates == []                          # row left non-terminated


def test_provision_vm_task_errors_without_account(monkeypatch, _stub_redis):
    # the launch RPC always stamps an account; a row without one is corrupt -> reclaim + raise
    db = _SyncDb({"id": "vm1", "challenge": "serve_sla", "team_id": "t1"})  # no account
    torn = []
    monkeypatch.setattr(tasks, "get_sync_client", lambda: db)
    monkeypatch.setattr(tasks.infra, "teardown_vm", lambda c, t, a: torn.append((c, t, a)))
    with pytest.raises(RuntimeError, match="no account"):
        tasks.provision_vm_task.apply(args=["vm1"]).get()
    assert db.deletes == ["vm1"]  # slot reclaimed so the team can retry


def test_batch_terminate_mixed_accounts(monkeypatch):
    # acct 2's terminate fails -> only acct 1's rows finalized; acct 2's left for next sweep
    rows = [
        {"id": "a", "challenge": "serve_sla", "team_id": "A", "account": "1", "instance_id": "i-a"},
        {"id": "b", "challenge": "serve_sla", "team_id": "B", "account": "2", "instance_id": "i-b"},
    ]
    db = _SyncDb(rows)
    cleaned = []
    monkeypatch.setattr(tasks.accounts, "get", lambda aid: _ACCT)
    monkeypatch.setattr(tasks.cleanup_tf_task, "delay", lambda *a, **k: cleaned.append(a))

    def term(ids, account=None):
        if "i-b" in ids:
            raise RuntimeError("acct 2 down")

    monkeypatch.setattr(tasks.aws, "terminate", term)
    killed = tasks._batch_terminate(db, rows)
    assert killed == ["a"]
    assert {"id": "a", "status": "terminated"} in db.updates
    assert all(u["id"] != "b" for u in db.updates)        # b not finalized
    assert cleaned == [("serve_sla", "A", "1")]           # tf cleanup only for the killed one


def test_batch_terminate_finalizes_rows_without_instance(monkeypatch):
    # an expired row that never got an instance is safe to finalize without an API call
    rows = [{"id": "x", "challenge": "serve_sla", "team_id": "A", "account": "1", "instance_id": None}]
    db = _SyncDb(rows)
    called = []
    monkeypatch.setattr(tasks.accounts, "get", lambda aid: _ACCT)
    monkeypatch.setattr(tasks.cleanup_tf_task, "delay", lambda *a, **k: None)
    monkeypatch.setattr(tasks.aws, "terminate", lambda ids, account=None: called.append(ids))
    killed = tasks._batch_terminate(db, rows)
    assert killed == ["x"] and called == []               # nothing to terminate


def test_cleanup_tf_task_destroys_state(monkeypatch):
    torn = []
    monkeypatch.setattr(tasks.infra, "teardown_vm", lambda c, t, a: torn.append((c, t, a)))
    tasks.cleanup_tf_task.apply(args=["serve_sla", "t1", "2"]).get()
    assert torn == [("serve_sla", "t1", "2")]


def test_vm_janitor_sweep_closed_vs_competition_end(monkeypatch):
    captured = {}

    class _Win:
        def table(self, n): return self
        def select(self, *a, **k): return self
        def execute(self): return _SyncResp([])      # no schedule rows in the test

    import app.src.db.client as dbclient
    monkeypatch.setattr(dbclient, "get_sync_client", lambda: _Win())
    monkeypatch.setattr(accounts_mod, "discover", lambda: [_ACCT])
    monkeypatch.setattr(
        aws_mod, "find_expired",
        lambda account=None, closed_challenges=None, include_all=False:
            captured.update(include_all=include_all) or [{"instance_id": "i-1", "team_id": "A"}],
    )
    monkeypatch.setattr(aws_mod, "terminate", lambda ids, account=None: captured.update(killed=ids))

    # competition still running -> only closed-challenge VMs (include_all False)
    monkeypatch.setattr(mlops_settings, "competition_window", lambda now=None: {"end": None})
    assert janitor.mlops_vm_sweep() == ["i-1"]
    assert captured["include_all"] is False and captured["killed"] == ["i-1"]

    # competition over -> sweep everything (include_all True)
    monkeypatch.setattr(
        mlops_settings, "competition_window",
        lambda now=None: {"end": datetime.now(timezone.utc) - timedelta(minutes=1)},
    )
    janitor.mlops_vm_sweep()
    assert captured["include_all"] is True


def test_vm_expiry_uses_challenge_window_close(monkeypatch):
    now = datetime(2026, 6, 23, 12, tzinfo=timezone.utc)
    close = now + timedelta(minutes=30)
    monkeypatch.setattr(
        mlops_settings, "competition_window", lambda n=None: {"end": now + timedelta(hours=2)}
    )
    db = _SyncDb([{"challenge": "serve_sla", "closes_at": close.isoformat()}])
    assert tasks._vm_expiry("serve_sla", db, now) == close


def test_vm_expiry_clamps_to_competition_end(monkeypatch):
    now = datetime(2026, 6, 23, 12, tzinfo=timezone.utc)
    end = now + timedelta(hours=1)  # comp ends before any window close
    monkeypatch.setattr(
        mlops_settings, "competition_window", lambda n=None: {"end": end}
    )
    db = _SyncDb([])  # unscheduled -> only the comp end bounds it
    assert tasks._vm_expiry("serve_sla", db, now) == end


# =============================================================== async service fakes
class _AsyncResp:
    def __init__(self, data=None, count=None):
        self.data, self.count = data, count


class _AsyncQuery:
    def __init__(self, table, resolver):
        self.table = table
        self.resolver = resolver
        self.op = "select"
        self.count = False
        self.payload = None
        self.filters = []
        self._not = False

    def select(self, *a, **k):
        self.op = "select"
        if k.get("count"):
            self.count = True
        return self

    def insert(self, payload, **k):
        self.op = "insert"
        self.payload = payload
        return self

    def delete(self):
        self.op = "delete"
        return self

    def eq(self, col, val):
        self.filters.append(("eq", col, val))
        return self

    @property
    def not_(self):
        self._not = True
        return self

    def in_(self, col, vals):
        self.filters.append(("not_in" if self._not else "in", col, vals))
        self._not = False
        return self

    def limit(self, *a):
        return self

    def order(self, *a, **k):
        return self

    def range(self, *a, **k):
        return self

    def single(self):
        return self

    async def execute(self):
        return self.resolver(self)


class _AsyncRpc:
    def __init__(self, name, params, resolver):
        self.table = name        # so resolvers can dispatch by name too
        self.rpc_name = name
        self.params = params
        self.resolver = resolver
        self.op = "rpc"

    async def execute(self):
        return self.resolver(self)


class _AsyncDb:
    def __init__(self, resolver):
        self.resolver = resolver

    def table(self, name):
        return _AsyncQuery(name, self.resolver)

    def rpc(self, name, params):
        return _AsyncRpc(name, params, self.resolver)


def _open_window(monkeypatch, in_blind=False):
    monkeypatch.setattr(
        mlops_settings,
        "competition_window",
        lambda now=None: {
            "is_open": True, "in_blind": in_blind, "start": None,
            "end": None, "blind_start": None,
        },
    )


def _stub_accounts(monkeypatch):
    """The launch RPC path needs a non-empty account pool."""
    monkeypatch.setattr(vm_mod.accounts, "discover", lambda: [_ACCT])


# =============================================================== vm service
def _launch_resolver(*, team="t1", windows=None, existing=None, claim=None,
                     deleted=None):
    """Resolver for the launch path: profiles -> schedule -> existing-row -> claim RPC."""
    def resolve(q):
        if q.table == "profiles":
            return _AsyncResp({"team_id": team})
        if q.table == "mlops_challenge_windows":
            return _AsyncResp(windows if windows is not None else [])  # [] => open (dev)
        if q.op == "rpc":
            return _AsyncResp([claim] if claim else None)
        if q.op == "delete":
            if deleted is not None:
                deleted.append(True)
            return _AsyncResp(None)
        if q.op == "select":
            return _AsyncResp(existing if existing is not None else [])
        raise AssertionError((q.table, q.op))

    return resolve


def test_launch_happy_path(monkeypatch):
    _open_window(monkeypatch)
    _stub_accounts(monkeypatch)
    queued = []
    monkeypatch.setattr(vm_mod.provision_vm_task, "delay", lambda vid: queued.append(vid))

    resolve = _launch_resolver(claim={"status": "ok", "vm_id": "vm1", "account": "1"})
    out = asyncio.run(MlopsVmService(_AsyncDb(resolve)).launch(_User(), "serve_sla"))
    assert out["status"] == "provisioning" and out["vm_id"] == "vm1"
    assert queued == ["vm1"]


def test_launch_rejects_when_challenge_window_closed(monkeypatch):
    # competition open, but this challenge's window has closed -> sequential gate blocks it
    _open_window(monkeypatch)
    closed = (datetime.now(timezone.utc) - timedelta(hours=1)).isoformat()
    opened = (datetime.now(timezone.utc) - timedelta(hours=2)).isoformat()
    windows = [{"challenge": "serve_sla", "opens_at": opened, "closes_at": closed}]
    svc = MlopsVmService(_AsyncDb(_launch_resolver(windows=windows)))
    with pytest.raises(HTTPException) as ei:
        asyncio.run(svc.launch(_User(), "serve_sla"))
    assert ei.value.status_code == 403
    assert "not open" in ei.value.detail


def test_launch_rejects_replay(monkeypatch):
    _open_window(monkeypatch)
    resolve = _launch_resolver(existing=[{"id": "old", "status": "terminated", "created_at": None}])
    with pytest.raises(HTTPException) as ei:
        asyncio.run(MlopsVmService(_AsyncDb(resolve)).launch(_User(), "serve_sla"))
    assert ei.value.status_code == 409


def test_launch_rejects_fresh_provisioning(monkeypatch):
    # a provision genuinely in flight (fresh row) must not be reclaimed mid-boot.
    _open_window(monkeypatch)
    now = datetime.now(timezone.utc).isoformat()
    resolve = _launch_resolver(existing=[{"id": "vm1", "status": "provisioning", "created_at": now}])
    with pytest.raises(HTTPException) as ei:
        asyncio.run(MlopsVmService(_AsyncDb(resolve)).launch(_User(), "serve_sla"))
    assert ei.value.status_code == 409
    assert "still being provisioned" in ei.value.detail


def test_launch_reclaims_stale_provisioning(monkeypatch):
    # a dead provisioning row (older than the timeout) is reclaimed so the team can retry.
    _open_window(monkeypatch)
    _stub_accounts(monkeypatch)
    monkeypatch.setattr(mlops_settings, "provision_timeout_minutes", 20)
    stale = (datetime.now(timezone.utc) - timedelta(minutes=30)).isoformat()
    queued, deleted = [], []
    monkeypatch.setattr(vm_mod.provision_vm_task, "delay", lambda vid: queued.append(vid))

    resolve = _launch_resolver(
        existing=[{"id": "dead", "status": "provisioning", "created_at": stale}],
        claim={"status": "ok", "vm_id": "vm2", "account": "1"},
        deleted=deleted,
    )
    out = asyncio.run(MlopsVmService(_AsyncDb(resolve)).launch(_User(), "serve_sla"))
    assert out["vm_id"] == "vm2" and queued == ["vm2"]
    assert deleted  # the stale row was removed before the claim


def test_launch_rolls_back_row_on_enqueue_failure(monkeypatch):
    _open_window(monkeypatch)
    _stub_accounts(monkeypatch)
    deleted = []

    def boom(vid):
        raise RuntimeError("broker down")

    monkeypatch.setattr(vm_mod.provision_vm_task, "delay", boom)
    resolve = _launch_resolver(
        claim={"status": "ok", "vm_id": "vm3", "account": "1"}, deleted=deleted
    )
    with pytest.raises(HTTPException) as ei:
        asyncio.run(MlopsVmService(_AsyncDb(resolve)).launch(_User(), "serve_sla"))
    assert ei.value.status_code == 503
    assert deleted  # no orphan provisioning row left behind


def test_launch_rejects_when_busy(monkeypatch):
    # RPC says the team already has an active challenge VM -> one at a time
    _open_window(monkeypatch)
    _stub_accounts(monkeypatch)
    resolve = _launch_resolver(claim={"status": "busy", "vm_id": None, "account": None})
    with pytest.raises(HTTPException) as ei:
        asyncio.run(MlopsVmService(_AsyncDb(resolve)).launch(_User(), "serve_sla"))
    assert ei.value.status_code == 409


def test_launch_rejects_no_capacity(monkeypatch):
    # RPC finds every account at its vCPU cap -> 503, try again shortly
    _open_window(monkeypatch)
    _stub_accounts(monkeypatch)
    resolve = _launch_resolver(claim={"status": "no_capacity", "vm_id": None, "account": None})
    with pytest.raises(HTTPException) as ei:
        asyncio.run(MlopsVmService(_AsyncDb(resolve)).launch(_User(), "serve_sla"))
    assert ei.value.status_code == 503


def test_launch_rejects_no_accounts(monkeypatch):
    _open_window(monkeypatch)
    monkeypatch.setattr(vm_mod.accounts, "discover", lambda: [])  # nothing configured
    with pytest.raises(HTTPException) as ei:
        asyncio.run(MlopsVmService(_AsyncDb(_launch_resolver())).launch(_User(), "serve_sla"))
    assert ei.value.status_code == 503


def test_launch_rejects_when_closed(monkeypatch):
    monkeypatch.setattr(
        mlops_settings, "competition_window",
        lambda now=None: {"is_open": False, "in_blind": False},
    )
    svc = MlopsVmService(_AsyncDb(lambda q: _AsyncResp(None)))
    with pytest.raises(HTTPException) as ei:
        asyncio.run(svc.launch(_User(), "serve_sla"))
    assert ei.value.status_code == 403


def test_launch_rejects_unknown_challenge(monkeypatch):
    svc = MlopsVmService(_AsyncDb(lambda q: _AsyncResp(None)))
    with pytest.raises(HTTPException) as ei:
        asyncio.run(svc.launch(_User(), "nope"))
    assert ei.value.status_code == 404


def test_get_vm_exposes_key_only_when_running():
    running = MlopsVmService._project(
        {"id": "vm1", "challenge": "serve_sla", "status": "running", "endpoint_url": "http://x",
         "public_ip": "1.2.3.4", "ssh_private_key": "KEY", "expires_at": "t"}
    )
    assert running["ssh_private_key"] == "KEY"
    assert running["ssh_user"] == "ubuntu" and "1.2.3.4" in running["ssh_command"]
    assert running["id"] == "vm1"  # exposed so the client can reconnect the stream

    prov = MlopsVmService._project(
        {"id": "vm2", "challenge": "serve_sla", "status": "provisioning", "endpoint_url": None,
         "public_ip": None, "ssh_private_key": None, "expires_at": None}
    )
    assert prov["ssh_private_key"] is None and prov["ssh_command"] is None


# =============================================================== submissions service
def _subs_resolver(team="t1", vm_status="running", attempts=0, inflight=0):
    def resolve(q):
        if q.table == "profiles":
            return _AsyncResp({"team_id": team})
        if q.table == "mlops_vms":
            return _AsyncResp([{"status": vm_status, "endpoint_url": "http://vm:8080"}])
        if q.table == "mlops_submissions" and q.count:
            kind = next((f[0] for f in q.filters if f[0] in ("in", "not_in")), None)
            return _AsyncResp([], count=inflight if kind == "in" else attempts)
        if q.table == "mlops_submissions" and q.op == "insert":
            return _AsyncResp([{"id": "sub1"}])
        raise AssertionError(q.table)

    return resolve


def test_submit_happy_path(monkeypatch):
    _open_window(monkeypatch)
    queued = []
    monkeypatch.setattr(subs_mod.grade_submission, "delay", lambda sid: queued.append(sid))
    svc = MlopsSubmissionsService(_AsyncDb(_subs_resolver()))
    out = asyncio.run(svc.submit(_User(), "serve_sla"))
    assert out["submission_id"] == "sub1" and queued == ["sub1"]


def test_submit_rejects_without_running_vm(monkeypatch):
    _open_window(monkeypatch)
    svc = MlopsSubmissionsService(_AsyncDb(_subs_resolver(vm_status="provisioning")))
    with pytest.raises(HTTPException) as ei:
        asyncio.run(svc.submit(_User(), "serve_sla"))
    assert ei.value.status_code == 400


def test_submit_rejects_when_quota_exhausted(monkeypatch):
    _open_window(monkeypatch)
    monkeypatch.setattr(mlops_settings, "max_attempts_per_challenge", 5)
    svc = MlopsSubmissionsService(_AsyncDb(_subs_resolver(attempts=5)))
    with pytest.raises(HTTPException) as ei:
        asyncio.run(svc.submit(_User(), "serve_sla"))
    assert ei.value.status_code == 400


def test_submit_rejects_when_grade_inflight(monkeypatch):
    _open_window(monkeypatch)
    svc = MlopsSubmissionsService(_AsyncDb(_subs_resolver(inflight=1)))
    with pytest.raises(HTTPException) as ei:
        asyncio.run(svc.submit(_User(), "serve_sla"))
    assert ei.value.status_code == 409


def test_remaining_counts_only_accepted(monkeypatch):
    monkeypatch.setattr(mlops_settings, "max_attempts_per_challenge", 20)
    svc = MlopsSubmissionsService(_AsyncDb(_subs_resolver(attempts=3)))
    out = asyncio.run(svc.get_remaining(_User(), "serve_sla"))
    assert out == {"remaining": 17, "max": 20}


def test_own_submissions_visible_during_blind(monkeypatch):
    # exactly like DS: the blind freezes the leaderboard, NOT a team's own scores.
    monkeypatch.setattr(
        mlops_settings, "competition_window", lambda now=None: {"in_blind": True}
    )
    row = {"id": "s1", "status": "graded", "score": 950.0, "metrics": {"x": 1}}

    def resolve(q):
        return _AsyncResp([row])

    svc = MlopsSubmissionsService(_AsyncDb(resolve))
    out = asyncio.run(svc.get_my_submissions(_User()))
    assert out[0]["score"] == 950.0 and out[0]["metrics"] == {"x": 1}


def test_launch_claim_already_played_maps_to_409(monkeypatch):
    # the Python existing-row check passes (lost the race), but the atomic claim RPC's
    # own replay check catches it -> 409.
    _open_window(monkeypatch)
    _stub_accounts(monkeypatch)
    resolve = _launch_resolver(claim={"status": "already_played", "vm_id": None, "account": None})
    with pytest.raises(HTTPException) as ei:
        asyncio.run(MlopsVmService(_AsyncDb(resolve)).launch(_User(), "serve_sla"))
    assert ei.value.status_code == 409


# =============================================================== leaderboard service
class _FakeRedis:
    def __init__(self):
        self.store = {}

    async def get(self, k):
        return self.store.get(k)

    async def set(self, k, v, ex=None):
        self.store[k] = v

    async def delete(self, k):
        self.store.pop(k, None)


def _lb_db(rows, caller_team=None):
    def resolve(q):
        if q.table == "profiles":
            return _AsyncResp({"team_id": caller_team})
        return _AsyncResp(rows)

    return _AsyncDb(resolve)


def test_leaderboard_ranks_and_reveals_caller(monkeypatch):
    monkeypatch.setattr(
        mlops_settings, "competition_window",
        lambda now=None: {"is_open": True, "in_blind": False, "start": None,
                          "end": None, "blind_start": None},
    )
    rows = [
        {"id": "T1", "name": "Alpha", "best_score": 1500.0},
        {"id": "T2", "name": "Beta", "best_score": 900.0},
    ]
    svc = MlopsLeaderboardService(_lb_db(rows, caller_team="T2"), _FakeRedis())
    resp = asyncio.run(svc.get_leaderboard("u1"))
    assert [e.rank for e in resp.leaderboard] == [1, 2]
    assert resp.leaderboard[0].team_name is None       # not the caller
    assert resp.leaderboard[1].team_name == "Beta"     # caller revealed


def test_leaderboard_freezes_during_blind(monkeypatch):
    monkeypatch.setattr(
        mlops_settings, "competition_window",
        lambda now=None: {"is_open": True, "in_blind": True, "start": None,
                          "end": None, "blind_start": None},
    )
    redis = _FakeRedis()
    rows_v1 = [{"id": "T1", "name": "Alpha", "best_score": 100.0}]
    svc1 = MlopsLeaderboardService(_lb_db(rows_v1), redis)
    asyncio.run(svc1.get_leaderboard(None))  # snapshots

    rows_v2 = [{"id": "T1", "name": "Alpha", "best_score": 999.0}]
    svc2 = MlopsLeaderboardService(_lb_db(rows_v2), redis)
    resp = asyncio.run(svc2.get_leaderboard(None))
    assert resp.is_blind is True
    assert resp.leaderboard[0].best_score == 100.0  # served the frozen snapshot
