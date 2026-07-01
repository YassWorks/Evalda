#!/usr/bin/env bash
# Build the Evalda MLOps AMIs with Packer: the shared base image first, then every
# challenge image on top of it. Challenge templates select the latest evalda-base-*
# owned by this account via source_ami_filter, so the base MUST exist first.
#
# Each packer/<name>/ holds a single <name>.pkr.hcl; this cds into it, runs
# `packer init` (plugins) then `packer build`, and Packer drops a manifest.json there.
#
# AWS creds load from the backend .env, falling back to your usual AWS credential
# chain if the file isn't found. AMIs are account-scoped, so the fleet's N accounts
# each need their own AMIs: build per account with --account N (1 = unsuffixed creds,
# 2 = AWS_ACCESS_KEY_ID2/..., etc). Each account's challenge AMIs are recorded in
# packer/<name>/manifest<suffix>.json (account 1 -> manifest.json, 2 -> manifest2.json),
# which the backend reads per account at provision time.
#
# Usage:
#   ./generate-AMIs.sh                 # base, then all challenge AMIs (account 1)
#   ./generate-AMIs.sh --account 2     # build everything in account 2 (base first)
#   ./generate-AMIs.sh serve-sla       # build only these subdir(s); base must already exist
#   ./generate-AMIs.sh --skip-base     # all challenges, skip the base rebuild
#   ./generate-AMIs.sh --region us-east-1
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
PACKER_DIR="$SCRIPT_DIR/packer"
ENV_FILE="$SCRIPT_DIR/.env"
REGION="eu-north-1"
SKIP_BASE=0
ACCOUNT="1"
TARGETS=()

while [[ $# -gt 0 ]]; do
    case "$1" in
        --region)    REGION="$2"; shift 2 ;;
        --env-file)  ENV_FILE="$2"; shift 2 ;;
        --account)   ACCOUNT="$2"; shift 2 ;;
        --skip-base) SKIP_BASE=1; shift ;;
        -h|--help)   awk 'NR==1{next} /^#/{sub(/^# ?/,"");print;next} {exit}' "$0"; exit 0 ;;
        -*)          echo "unknown arg: $1" >&2; exit 2 ;;
        *)           TARGETS+=("$1"); shift ;;
    esac
done

# account 1 uses the unsuffixed AWS_* vars; account N uses the 'N' suffix. The manifest
# carries the same suffix so each account's AMI ids stay separate.
[[ "$ACCOUNT" == "1" ]] && SUFFIX="" || SUFFIX="$ACCOUNT"

# Load AWS_* vars from .env (all suffixes), then promote the chosen account's creds to
# the unsuffixed names that packer/the AWS plugin actually read.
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
echo "==> building for account $ACCOUNT (manifest suffix '${SUFFIX:-<none>}')"

command -v packer >/dev/null || { echo "packer not found on PATH" >&2; exit 1; }

# Build one packer subdir: cd in, init plugins, build its single *.pkr.hcl.
build_dir() {
    local dir="$1" tpl name manifest
    tpl="$(find "$dir" -maxdepth 1 -name '*.pkr.hcl' -print -quit)"
    [[ -n "$tpl" ]] || { echo "no *.pkr.hcl in $dir — skipping" >&2; return 0; }
    name="$(basename "$dir")"
    tpl="$(basename "$tpl")"
    # Per-account manifest: manifest.json (acct 1), manifest2.json, ... The build writes
    # straight to it via -var, so an account's build NEVER touches another account's file.
    manifest="manifest${SUFFIX}.json"
    echo ""
    echo "==> building '$name' from $tpl (region $REGION, $manifest)"
    # Packer's manifest post-processor APPENDS; drop this account's manifest first so it
    # holds only the fresh build (last_run_uuid still picks the latest either way).
    rm -f "$dir/$manifest"
    ( cd "$dir" && packer init "$tpl" \
        && packer build -var "region=$REGION" -var "manifest_name=$manifest" "$tpl" )
    echo "==> '$name' done ($manifest)"
}

# Explicit subdir(s) given → build exactly those (base must already exist).
if [[ ${#TARGETS[@]} -gt 0 ]]; then
    for t in "${TARGETS[@]}"; do
        [[ -d "$PACKER_DIR/$t" ]] || { echo "no packer subdir: $t" >&2; exit 2; }
        build_dir "$PACKER_DIR/$t"
    done
    echo ""
    echo "Done."
    exit 0
fi

# Default: base first (its AMI is the source for the challenge images), then the rest.
if [[ "$SKIP_BASE" -eq 0 ]]; then
    build_dir "$PACKER_DIR/base"
else
    echo "==> skipping base (using the existing latest evalda-base-*)"
fi

for d in "$PACKER_DIR"/*/; do
    [[ "$(basename "$d")" == "base" ]] && continue
    build_dir "${d%/}"
done

echo ""
echo "All AMIs built. Each manifest is at packer/<name>/manifest.json."
