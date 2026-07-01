"""Thin Terraform driver. Terraform owns create/destroy + state; we just invoke it
per team with an isolated state file so VMs never disturb each other.

Vars used at apply time are persisted next to the state so destroy can replay them.
"""

import json
import os
import subprocess
from pathlib import Path

from app.src.mlops.shared.infra.accounts import Account
from app.src.mlops.shared.settings import mlops_settings
from app.utils.logger import get_logger

logger = get_logger(__name__)


def _state_path(challenge: str, team_id: str) -> Path:
    d = mlops_settings.tf_state_root / challenge
    d.mkdir(parents=True, exist_ok=True)
    return d / f"{team_id}.tfstate"


def _vars_path(challenge: str, team_id: str) -> Path:
    return _state_path(challenge, team_id).with_suffix(".vars.json")


def _run(challenge: str, args: list[str], account: Account | None = None) -> str:
    cfg_dir = str(mlops_settings.tf_config_dir(challenge))
    # keep .terraform (providers) on the writable state volume, not the bind-mounted repo.
    data_dir = mlops_settings.tf_state_root / challenge / ".tfdata"
    data_dir.mkdir(parents=True, exist_ok=True)
    env = {**os.environ, "TF_DATA_DIR": str(data_dir)}
    # which AWS account this VM lives in — the provider reads creds from the env.
    # Creds go via env only, never into tf_vars/vars.json (which is persisted to disk).
    if account:
        env.update(account.env_creds)
    cmd = [mlops_settings.terraform_bin, f"-chdir={cfg_dir}", *args]
    logger.info("[mlops][tf] %s", " ".join(cmd))
    proc = subprocess.run(cmd, capture_output=True, text=True, env=env)
    if proc.returncode != 0:
        raise RuntimeError(f"terraform {args[0]} failed: {proc.stderr.strip()}")
    return proc.stdout


def _var_flags(tf_vars: dict) -> list[str]:
    flags: list[str] = []
    for k, v in tf_vars.items():
        flags += ["-var", f"{k}={v}"]
    return flags


def apply(
    challenge: str, team_id: str, tf_vars: dict, account: Account | None = None
) -> dict:
    state = str(_state_path(challenge, team_id))
    _vars_path(challenge, team_id).write_text(json.dumps(tf_vars))

    _run(challenge, ["init", "-input=false", "-upgrade=false"], account)
    _run(
        challenge,
        [
            "apply",
            "-auto-approve",
            "-input=false",
            f"-state={state}",
            *_var_flags(tf_vars),
        ],
        account,
    )
    raw = _run(challenge, ["output", "-json", f"-state={state}"], account)
    return {k: v["value"] for k, v in json.loads(raw).items()}


def destroy(challenge: str, team_id: str, account: Account | None = None) -> None:
    state = _state_path(challenge, team_id)
    if not state.exists():
        logger.warning(
            "[mlops][tf] no state for %s/%s — nothing to destroy", challenge, team_id
        )
        return
    vars_file = _vars_path(challenge, team_id)
    tf_vars = json.loads(vars_file.read_text()) if vars_file.exists() else {}

    _run(challenge, ["init", "-input=false", "-upgrade=false"], account)
    _run(
        challenge,
        [
            "destroy",
            "-auto-approve",
            "-input=false",
            f"-state={state}",
            *_var_flags(tf_vars),
        ],
        account,
    )
    state.unlink(missing_ok=True)
    vars_file.unlink(missing_ok=True)
    state.with_suffix(".tfstate.backup").unlink(missing_ok=True)
