"""VM provisioning for MLOps challenges (Terraform-driven, boto3-watched)."""

from app.src.mlops.shared.infra.service import provision_vm, teardown_vm

__all__ = ["provision_vm", "teardown_vm"]
