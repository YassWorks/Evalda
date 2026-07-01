#!/usr/bin/env pwsh
<#
.SYNOPSIS
    Prune MLOps challenge infrastructure — every EC2 resource tagged Component=mlops.

.DESCRIPTION
    Terraform creates an instance, a security group, and a key pair per team with
    deterministic names, so leftovers block the next apply with "already exists".
    This terminates the instances (waiting for them to drain so their SGs detach),
    then deletes the security groups and key pairs. AWS creds are loaded from the
    backend .env; falls back to your usual AWS credential chain if the file isn't found.

.EXAMPLE
    ./Stop-MlopsVms.ps1                 # prune AWS resources in eu-north-1
    ./Stop-MlopsVms.ps1 -DryRun         # just list what would be pruned
    ./Stop-MlopsVms.ps1 -PurgeState     # also wipe backend state (DB rows + tf state)
    ./Stop-MlopsVms.ps1 -Region us-east-1
#>
[CmdletBinding()]
param(
    [string]$Region = "eu-north-1",
    [string]$EnvFile = "$PSScriptRoot/../.env",
    [switch]$DryRun,
    [switch]$PurgeState
)

$ErrorActionPreference = "Stop"
$tag = "Name=tag:Component,Values=mlops"
$compose = "$PSScriptRoot/../compose.yml"

# Load AWS_* vars from .env so this matches the backend's credentials.
if (Test-Path $EnvFile) {
    Get-Content $EnvFile | Where-Object { $_ -match '^\s*AWS_[A-Z_]+\s*=' } | ForEach-Object {
        $name, $value = $_ -split '=', 2
        Set-Item -Path "Env:$($name.Trim())" -Value $value.Trim().Trim('"')
    }
}

function Get-Ids($result) { @($result -split '\s+' | Where-Object { $_ }) }

$ids = Get-Ids (aws ec2 describe-instances --region $Region `
    --filters $tag "Name=instance-state-name,Values=pending,running,stopping,stopped" `
    --query "Reservations[].Instances[].InstanceId" --output text)
$sgs = Get-Ids (aws ec2 describe-security-groups --region $Region `
    --filters $tag --query "SecurityGroups[].GroupId" --output text)
$keys = Get-Ids (aws ec2 describe-key-pairs --region $Region `
    --filters $tag --query "KeyPairs[].KeyName" --output text)

if ($ids.Count -eq 0 -and $sgs.Count -eq 0 -and $keys.Count -eq 0) {
    Write-Host "Nothing tagged Component=mlops in $Region." -ForegroundColor Green
    return
}

Write-Host "MLOps resources in ${Region}:" -ForegroundColor Yellow
Write-Host "  instances:       $(if ($ids)  { $ids -join ', ' }  else { '(none)' })"
Write-Host "  security groups: $(if ($sgs)  { $sgs -join ', ' }  else { '(none)' })"
Write-Host "  key pairs:       $(if ($keys) { $keys -join ', ' } else { '(none)' })"

if ($DryRun) {
    Write-Host "DryRun — nothing pruned." -ForegroundColor Cyan
    if ($PurgeState) { Write-Host "Would also purge backend state (all mlops_vms rows + terraform state)." -ForegroundColor Cyan }
    return
}

# 1) instances — and wait until terminated so their SGs detach.
if ($ids.Count -gt 0) {
    aws ec2 terminate-instances --region $Region --instance-ids $ids | Out-Null
    Write-Host "Terminating $($ids.Count) instance(s); waiting for them to drain..."
    aws ec2 wait instance-terminated --region $Region --instance-ids $ids
}

# 2) security groups (tolerate transient dependency errors).
foreach ($sg in $sgs) {
    try { aws ec2 delete-security-group --region $Region --group-id $sg; Write-Host "deleted SG $sg" }
    catch { Write-Warning "could not delete SG $sg" }
}

# 3) key pairs.
foreach ($k in $keys) {
    try { aws ec2 delete-key-pair --region $Region --key-name $k; Write-Host "deleted key pair $k" }
    catch { Write-Warning "could not delete key pair $k" }
}

# 4) backend state (opt-in): mlops_vms rows + per-team terraform state. Runs inside the
# provision worker (has Supabase creds + the tfstate volume). Full reset — all teams.
if ($PurgeState) {
    Write-Host "Purging backend state (all mlops_vms rows + terraform state)..." -ForegroundColor Yellow
    docker compose -f $compose exec -T mlops-provision-worker python -c "from app.src.db.client import get_sync_client; get_sync_client().table('mlops_vms').delete().neq('id','00000000-0000-0000-0000-000000000000').execute(); print('cleared mlops_vms')"
    docker compose -f $compose exec -T mlops-provision-worker sh -c 'rm -rf /mnt/mlops_tfstate/*'
    Write-Host "Backend state purged."
}

Write-Host "Done." -ForegroundColor Green
