"""AWS account fan-out. The fleet spans N accounts to dodge the per-account vCPU
quota: backend on one account, challenge VMs balanced across the rest.

Accounts are discovered from the environment by numeric suffix, mirroring the
AWS_* convention already in .env. Account 1 uses the unsuffixed vars; account 2
uses the '2' suffix; and so on:

    account 1 -> AWS_ACCESS_KEY_ID  / AWS_SECRET_ACCESS_KEY  / MLOPS_VPC_ID  / MLOPS_SUBNET_ID
    account 2 -> AWS_ACCESS_KEY_ID2 / AWS_SECRET_ACCESS_KEY2 / MLOPS_VPC_ID2 / MLOPS_SUBNET_ID2
    account N -> ...IDN / ...KEYN / MLOPS_VPC_IDN / MLOPS_SUBNET_IDN

Onboarding account N+1 is purely an env change (add the four vars); no code edits.
Discovery stops at the first missing access-key/secret pair, so the suffixes must
be contiguous starting at 1.
"""

import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Account:
    id: str  # "1", "2", ... — persisted on the mlops_vms row so teardown finds it
    access_key: str
    secret_key: str
    vpc_id: str
    subnet_id: str

    @property
    def boto_creds(self) -> dict:
        """kwargs for boto3.client(...)."""
        return {
            "aws_access_key_id": self.access_key,
            "aws_secret_access_key": self.secret_key,
        }

    @property
    def env_creds(self) -> dict:
        """Env vars for the terraform subprocess (the AWS provider reads these)."""
        return {
            "AWS_ACCESS_KEY_ID": self.access_key,
            "AWS_SECRET_ACCESS_KEY": self.secret_key,
        }


def _suffix(i: int) -> str:
    return "" if i == 1 else str(i)


def discover() -> list[Account]:
    """Every account configured in the environment, in suffix order (1, 2, ...)."""
    accounts: list[Account] = []
    i = 1
    while True:
        s = _suffix(i)
        key = os.getenv(f"AWS_ACCESS_KEY_ID{s}")
        secret = os.getenv(f"AWS_SECRET_ACCESS_KEY{s}")
        if not key or not secret:
            break
        accounts.append(
            Account(
                id=str(i),
                access_key=key,
                secret_key=secret,
                vpc_id=os.getenv(f"MLOPS_VPC_ID{s}", ""),
                subnet_id=os.getenv(f"MLOPS_SUBNET_ID{s}", ""),
            )
        )
        i += 1
    return accounts


def get(account_id: str | None) -> Account | None:
    """The account with this id, or None (un-provisioned rows carry no account)."""
    if not account_id:
        return None
    return next((a for a in discover() if a.id == account_id), None)
