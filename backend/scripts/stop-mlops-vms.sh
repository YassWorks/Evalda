#!/usr/bin/env bash
# Prune MLOps challenge infrastructure — every EC2 resource tagged Component=mlops:
# instances, then their security groups and key pairs (terraform creates all three with
# deterministic per-team names, so leftovers block the next apply with "already exists").
#
# AWS creds are loaded from the backend .env (same account as the app); falls back to
# your usual AWS credential chain if the file isn't found. The fleet spans N accounts
# (see app/src/mlops/shared/infra/accounts.py): account 1 uses the unsuffixed AWS_*
# vars, account N uses the 'N' suffix. Prune the account a VM lives in with --account N.
#
# Usage:
#   ./stop-mlops-vms.sh                 # prune AWS resources in eu-north-1 (account 1)
#   ./stop-mlops-vms.sh --account 2     # prune resources in account 2
#   ./stop-mlops-vms.sh --dry-run       # just list what would be pruned
#   ./stop-mlops-vms.sh --purge-state   # also wipe backend state (DB rows + tf state)
#   ./stop-mlops-vms.sh --region us-east-1
set -euo pipefail

REGION="eu-north-1"
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
ENV_FILE="$SCRIPT_DIR/../.env"
COMPOSE="$SCRIPT_DIR/../compose.yml"
DRY_RUN=0
PURGE_STATE=0
ACCOUNT="1"
TAG="Name=tag:Component,Values=mlops"

while [[ $# -gt 0 ]]; do
    case "$1" in
        --region)      REGION="$2"; shift 2 ;;
        --env-file)    ENV_FILE="$2"; shift 2 ;;
        --account)     ACCOUNT="$2"; shift 2 ;;
        --dry-run)     DRY_RUN=1; shift ;;
        --purge-state) PURGE_STATE=1; shift ;;
        *) echo "unknown arg: $1" >&2; exit 2 ;;
    esac
done

# account 1 uses the unsuffixed AWS_* vars; account N uses the 'N' suffix.
[[ "$ACCOUNT" == "1" ]] && SUFFIX="" || SUFFIX="$ACCOUNT"

# Load AWS_* vars from .env (all suffixes), then promote the chosen account's creds to
# the unsuffixed names the aws CLI actually reads.
if [[ -f "$ENV_FILE" ]]; then
    while IFS='=' read -r name value; do
        [[ "$name" =~ ^AWS_[A-Z_0-9]+$ ]] || continue
        value="${value%\"}"; value="${value#\"}"   # strip surrounding quotes
        export "$name=$value"
    done < <(grep -E '^\s*AWS_[A-Z_0-9]+\s*=' "$ENV_FILE")
fi
key_var="AWS_ACCESS_KEY_ID${SUFFIX}"; secret_var="AWS_SECRET_ACCESS_KEY${SUFFIX}"
if [[ -n "${!key_var:-}" && -n "${!secret_var:-}" ]]; then
    export AWS_ACCESS_KEY_ID="${!key_var}"
    export AWS_SECRET_ACCESS_KEY="${!secret_var}"
elif [[ "$ACCOUNT" != "1" ]]; then
    echo "no creds for account $ACCOUNT ($key_var / $secret_var) in $ENV_FILE" >&2; exit 2
fi
echo "==> pruning account $ACCOUNT in $REGION"

aws_q() { aws ec2 "$@" --region "$REGION" --output text | tr '\t' '\n' | grep -v '^$' || true; }

mapfile -t IDS  < <(aws_q describe-instances \
    --filters "$TAG" "Name=instance-state-name,Values=pending,running,stopping,stopped" \
    --query "Reservations[].Instances[].InstanceId")
mapfile -t SGS  < <(aws_q describe-security-groups --filters "$TAG" --query "SecurityGroups[].GroupId")
mapfile -t KEYS < <(aws_q describe-key-pairs --filters "$TAG" --query "KeyPairs[].KeyName")

if [[ ${#IDS[@]} -eq 0 && ${#SGS[@]} -eq 0 && ${#KEYS[@]} -eq 0 ]]; then
    echo "Nothing tagged Component=mlops in $REGION."
    exit 0
fi

echo "MLOps resources in $REGION:"
echo "  instances:       ${IDS[*]:-(none)}"
echo "  security groups: ${SGS[*]:-(none)}"
echo "  key pairs:       ${KEYS[*]:-(none)}"

if [[ "$DRY_RUN" -eq 1 ]]; then
    echo "Dry run — nothing pruned."
    [[ "$PURGE_STATE" -eq 1 ]] && echo "Would also purge backend state (all mlops_vms rows + terraform state)."
    exit 0
fi

# 1) instances — and wait until terminated so their SGs detach.
if [[ ${#IDS[@]} -gt 0 ]]; then
    aws ec2 terminate-instances --region "$REGION" --instance-ids "${IDS[@]}" >/dev/null
    echo "Terminating ${#IDS[@]} instance(s); waiting for them to drain..."
    aws ec2 wait instance-terminated --region "$REGION" --instance-ids "${IDS[@]}"
fi

# 2) security groups (tolerate transient dependency errors).
for sg in "${SGS[@]:-}"; do
    [[ -z "$sg" ]] && continue
    aws ec2 delete-security-group --region "$REGION" --group-id "$sg" \
        && echo "deleted SG $sg" || echo "WARN: could not delete SG $sg" >&2
done

# 3) key pairs.
for k in "${KEYS[@]:-}"; do
    [[ -z "$k" ]] && continue
    aws ec2 delete-key-pair --region "$REGION" --key-name "$k" \
        && echo "deleted key pair $k" || echo "WARN: could not delete key pair $k" >&2
done

# 4) backend state (opt-in): mlops_vms rows + per-team terraform state. Runs inside the
# provision worker (has Supabase creds + the tfstate volume). Full reset — all teams.
if [[ "$PURGE_STATE" -eq 1 ]]; then
    echo "Purging backend state (all mlops_vms rows + terraform state)..."
    docker compose -f "$COMPOSE" exec -T mlops-provision-worker python -c \
        "from app.src.db.client import get_sync_client; get_sync_client().table('mlops_vms').delete().neq('id','00000000-0000-0000-0000-000000000000').execute(); print('cleared mlops_vms')"
    docker compose -f "$COMPOSE" exec -T mlops-provision-worker sh -c 'rm -rf /mnt/mlops_tfstate/*'
    echo "Backend state purged."
fi

echo "Done."
