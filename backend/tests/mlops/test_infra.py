import json
from datetime import datetime, timedelta, timezone

import pytest

from app.src.mlops.shared.infra import accounts, aws, keys, manifest, service, terraform
from app.src.mlops.shared.infra.accounts import Account
from app.src.mlops.shared.settings import mlops_settings

_ACCT = Account(id="1", access_key="k", secret_key="s", vpc_id="vpc-1", subnet_id="subnet-1")


# --------------------------------------------------------------------------- manifest
def test_latest_ami_parses_artifact_id(tmp_path, monkeypatch):
    m = tmp_path / "manifest.json"
    m.write_text(json.dumps({
        "builds": [{"packer_run_uuid": "u1", "artifact_id": "eu-west-1:ami-0abc123"}],
        "last_run_uuid": "u1",
    }))
    monkeypatch.setattr(mlops_settings, "packer_manifest", lambda c, account_id="1": m)
    assert manifest.latest_ami("serve_sla") == "ami-0abc123"


def test_latest_ami_missing_manifest_raises(tmp_path, monkeypatch):
    monkeypatch.setattr(
        mlops_settings, "packer_manifest", lambda c, account_id="1": tmp_path / "nope.json"
    )
    with pytest.raises(FileNotFoundError):
        manifest.latest_ami("serve_sla")


# -------------------------------------------------------------------------- terraform
class _Proc:
    def __init__(self, rc=0, stdout="", stderr=""):
        self.returncode, self.stdout, self.stderr = rc, stdout, stderr


def _fake_run_factory(calls, outputs):
    def fake_run(cmd, capture_output, text, env=None):
        calls.append(cmd)
        if "output" in cmd:
            return _Proc(stdout=json.dumps(outputs))
        return _Proc()
    return fake_run


def test_apply_returns_outputs_and_persists_vars(tmp_path, monkeypatch):
    monkeypatch.setattr(mlops_settings, "tf_state_root", tmp_path)
    outputs = {
        "endpoint_url": {"value": "http://1.2.3.4:8080"},
        "instance_id": {"value": "i-1"},
        "public_ip": {"value": "1.2.3.4"},
    }
    calls = []
    monkeypatch.setattr(terraform.subprocess, "run", _fake_run_factory(calls, outputs))

    res = terraform.apply("serve_sla", "team7", {"ami_id": "ami-x", "team_id": "team7"})

    assert res["endpoint_url"] == "http://1.2.3.4:8080"
    assert any("apply" in c for c in calls) and any("init" in c for c in calls)
    vars_file = tmp_path / "serve_sla" / "team7.vars.json"
    assert json.loads(vars_file.read_text())["ami_id"] == "ami-x"


def test_apply_raises_on_terraform_error(tmp_path, monkeypatch):
    monkeypatch.setattr(mlops_settings, "tf_state_root", tmp_path)
    monkeypatch.setattr(terraform.subprocess, "run", lambda *a, **k: _Proc(rc=1, stderr="boom"))
    with pytest.raises(RuntimeError, match="boom"):
        terraform.apply("serve_sla", "t", {})


def test_destroy_replays_vars_and_cleans_state(tmp_path, monkeypatch):
    monkeypatch.setattr(mlops_settings, "tf_state_root", tmp_path)
    state = tmp_path / "serve_sla" / "team7.tfstate"
    state.parent.mkdir(parents=True)
    state.write_text("{}")
    (tmp_path / "serve_sla" / "team7.vars.json").write_text(json.dumps({"team_id": "team7"}))

    calls = []
    monkeypatch.setattr(terraform.subprocess, "run", _fake_run_factory(calls, {}))
    terraform.destroy("serve_sla", "team7")

    assert any("destroy" in c for c in calls)
    assert any("-var" in c and "team_id=team7" in c for c in calls)
    assert not state.exists()


def test_destroy_without_state_is_noop(tmp_path, monkeypatch):
    monkeypatch.setattr(mlops_settings, "tf_state_root", tmp_path)
    calls = []
    monkeypatch.setattr(terraform.subprocess, "run", _fake_run_factory(calls, {}))
    terraform.destroy("serve_sla", "ghost")
    assert calls == []


def test_apply_injects_account_env_creds(tmp_path, monkeypatch):
    # the AWS provider reads creds from the subprocess env -> a VM must terraform-apply
    # against ITS account's credentials, never the ambient ones.
    monkeypatch.setattr(mlops_settings, "tf_state_root", tmp_path)
    envs = []

    def fake_run(cmd, capture_output, text, env=None):
        envs.append(env)
        return _Proc(stdout="{}") if "output" in cmd else _Proc()

    monkeypatch.setattr(terraform.subprocess, "run", fake_run)
    acct = Account(id="2", access_key="AK2", secret_key="SK2", vpc_id="v", subnet_id="s")
    terraform.apply("serve_sla", "t", {"team_id": "t"}, acct)
    assert all(e["AWS_ACCESS_KEY_ID"] == "AK2" for e in envs)
    assert all(e["AWS_SECRET_ACCESS_KEY"] == "SK2" for e in envs)


def test_destroy_injects_account_env_creds(tmp_path, monkeypatch):
    monkeypatch.setattr(mlops_settings, "tf_state_root", tmp_path)
    state = tmp_path / "serve_sla" / "t.tfstate"
    state.parent.mkdir(parents=True)
    state.write_text("{}")
    (tmp_path / "serve_sla" / "t.vars.json").write_text(json.dumps({"team_id": "t"}))
    envs = []
    monkeypatch.setattr(
        terraform.subprocess, "run",
        lambda cmd, capture_output, text, env=None: envs.append(env) or _Proc(),
    )
    acct = Account(id="2", access_key="AK2", secret_key="SK2", vpc_id="v", subnet_id="s")
    terraform.destroy("serve_sla", "t", acct)
    assert envs and all(e["AWS_ACCESS_KEY_ID"] == "AK2" for e in envs)


def test_ec2_uses_account_creds(monkeypatch):
    captured = {}
    monkeypatch.setattr(aws.boto3, "client", lambda *a, **k: captured.update(k) or "c")
    aws._ec2(Account(id="1", access_key="AK", secret_key="SK", vpc_id="", subnet_id=""))
    assert captured["aws_access_key_id"] == "AK" and captured["aws_secret_access_key"] == "SK"


def test_ec2_without_account_uses_ambient_chain(monkeypatch):
    captured = {}
    monkeypatch.setattr(aws.boto3, "client", lambda *a, **k: captured.update(k) or "c")
    aws._ec2(None)
    assert "aws_access_key_id" not in captured  # falls back to the default credential chain


# -------------------------------------------------------------------------------- aws
class _Waiter:
    def __init__(self, sink):
        self.sink = sink

    def wait(self, **k):
        self.sink["waited"] = k["InstanceIds"]


class _Ec2:
    def __init__(self, reservations=None, sink=None):
        self.reservations = reservations or []
        self.sink = sink if sink is not None else {}

    def get_waiter(self, name):
        self.sink["waiter"] = name
        return _Waiter(self.sink)

    def describe_instances(self, **k):
        return {"Reservations": self.reservations}

    def modify_instance_metadata_options(self, **k):
        self.sink["imds"] = k

    def terminate_instances(self, **k):
        self.sink["terminated"] = k["InstanceIds"]


def test_wait_until_ready_uses_status_ok_waiter(monkeypatch):
    sink = {}
    monkeypatch.setattr(aws, "_ec2", lambda *a, **k: _Ec2(sink=sink))
    aws.wait_until_ready("i-9")
    assert sink["waiter"] == "instance_status_ok"
    assert sink["waited"] == ["i-9"]


def test_disable_imds_turns_endpoint_off(monkeypatch):
    sink = {}
    monkeypatch.setattr(aws, "_ec2", lambda *a, **k: _Ec2(sink=sink))
    aws.disable_imds("i-7")
    assert sink["imds"]["InstanceId"] == "i-7"
    assert sink["imds"]["HttpEndpoint"] == "disabled"


def test_describe_extracts_state_and_ips(monkeypatch):
    res = [{"Instances": [{
        "State": {"Name": "running"},
        "PublicIpAddress": "9.9.9.9",
        "PrivateIpAddress": "10.0.0.5",
    }]}]
    monkeypatch.setattr(aws, "_ec2", lambda *a, **k: _Ec2(reservations=res))
    out = aws.describe("i-1")
    assert out == {"state": "running", "public_ip": "9.9.9.9", "private_ip": "10.0.0.5"}


def test_terminate_calls_boto3(monkeypatch):
    sink = {}
    monkeypatch.setattr(aws, "_ec2", lambda *a, **k: _Ec2(sink=sink))
    aws.terminate(["i-1", "i-2"])
    assert sink["terminated"] == ["i-1", "i-2"]


def test_terminate_noop_on_empty(monkeypatch):
    sink = {}
    monkeypatch.setattr(aws, "_ec2", lambda *a, **k: _Ec2(sink=sink))
    aws.terminate([])
    assert "terminated" not in sink  # no API call for an empty list


def test_find_expired_include_all_sweeps_everything(monkeypatch):
    # competition-end sweep: include_all returns every mlops VM regardless of challenge
    res = [{"Instances": [{
        "InstanceId": "i-fresh",
        "Tags": [{"Key": "TeamId", "Value": "A"}, {"Key": "Challenge", "Value": "serve-sla"}],
    }]}]
    monkeypatch.setattr(aws, "_ec2", lambda *a, **k: _Ec2(reservations=res))
    assert aws.find_expired(include_all=True) == [
        {"instance_id": "i-fresh", "team_id": "A"}
    ]


def test_find_expired_filters_by_closed_challenge(monkeypatch):
    # only VMs of a challenge whose window has closed get swept; the tag is hyphenated,
    # the closed set is underscored — find_expired normalizes.
    res = [{"Instances": [
        {  # closed challenge -> swept
            "InstanceId": "i-old",
            "Tags": [{"Key": "TeamId", "Value": "A"}, {"Key": "Challenge", "Value": "serve-sla"}],
        },
        {  # still-open challenge -> kept
            "InstanceId": "i-new",
            "Tags": [{"Key": "TeamId", "Value": "B"}, {"Key": "Challenge", "Value": "scale-out"}],
        },
    ]}]
    monkeypatch.setattr(aws, "_ec2", lambda *a, **k: _Ec2(reservations=res))
    expired = aws.find_expired(closed_challenges={"serve_sla"})
    assert expired == [{"instance_id": "i-old", "team_id": "A"}]


# ---------------------------------------------------------------------------- service
def test_provision_vm_happy_path(monkeypatch):
    monkeypatch.setattr(service.accounts, "get", lambda aid: _ACCT)
    monkeypatch.setattr(manifest, "latest_ami", lambda c, account_id="1": "ami-z")

    captured = {}

    def fake_apply(challenge, team_id, tf_vars, account=None):
        captured["vars"] = tf_vars
        captured["account"] = account
        return {"endpoint_url": "http://5.5.5.5:8080", "instance_id": "i-2", "public_ip": "5.5.5.5"}

    monkeypatch.setattr(terraform, "apply", fake_apply)
    monkeypatch.setattr(aws, "wait_until_ready", lambda iid, account=None: captured.setdefault("waited", iid))
    monkeypatch.setattr(aws, "disable_imds", lambda iid, account=None: captured.setdefault("imds_off", iid))

    out = service.provision_vm("serve_sla", "teamX", "1")

    assert out["endpoint_url"] == "http://5.5.5.5:8080"
    assert out["ssh_user"] == "ubuntu"
    assert out["ssh_private_key"].startswith("-----BEGIN OPENSSH PRIVATE KEY-----")
    assert captured["waited"] == "i-2"
    assert captured["imds_off"] == "i-2"  # IMDS killed before handing over access
    assert captured["account"] is _ACCT   # creds routed to the chosen account
    assert captured["vars"]["ami_id"] == "ami-z"
    # public key is generated internally (Model B), not passed in
    assert captured["vars"]["public_key"].startswith("ssh-ed25519 ")
    assert captured["vars"]["vpc_id"] == "vpc-1"            # from the account
    assert captured["vars"]["backend_cidr"] == mlops_settings.backend_cidr


def test_provision_vm_rejects_unknown_account(monkeypatch):
    monkeypatch.setattr(service.accounts, "get", lambda aid: None)
    with pytest.raises(RuntimeError, match="unknown AWS account"):
        service.provision_vm("serve_sla", "t", "9")


def test_provision_vm_rejects_account_missing_network(monkeypatch):
    bare = Account(id="2", access_key="k", secret_key="s", vpc_id="", subnet_id="")
    monkeypatch.setattr(service.accounts, "get", lambda aid: bare)
    with pytest.raises(RuntimeError, match="MLOPS_VPC_ID"):
        service.provision_vm("serve_sla", "t", "2")


# ----------------------------------------------------------------------------- accounts
def test_discover_reads_contiguous_suffixes(monkeypatch):
    monkeypatch.setenv("AWS_ACCESS_KEY_ID", "k1"); monkeypatch.setenv("AWS_SECRET_ACCESS_KEY", "s1")
    monkeypatch.setenv("MLOPS_VPC_ID", "vpc-1"); monkeypatch.setenv("MLOPS_SUBNET_ID", "sub-1")
    monkeypatch.setenv("AWS_ACCESS_KEY_ID2", "k2"); monkeypatch.setenv("AWS_SECRET_ACCESS_KEY2", "s2")
    monkeypatch.setenv("MLOPS_VPC_ID2", "vpc-2"); monkeypatch.setenv("MLOPS_SUBNET_ID2", "sub-2")
    monkeypatch.delenv("AWS_ACCESS_KEY_ID3", raising=False)  # stop at the gap

    pool = accounts.discover()
    assert [a.id for a in pool] == ["1", "2"]
    assert pool[1].vpc_id == "vpc-2" and pool[1].access_key == "k2"
    assert accounts.get("2").subnet_id == "sub-2"
    assert accounts.get(None) is None and accounts.get("9") is None


# ------------------------------------------------------------------------------- keys
def test_generate_keypair_shapes():
    kp = keys.generate_keypair()
    assert kp.public_openssh.startswith("ssh-ed25519 ")
    assert kp.private_openssh.startswith("-----BEGIN OPENSSH PRIVATE KEY-----")
    # each call is unique
    assert keys.generate_keypair().public_openssh != kp.public_openssh
