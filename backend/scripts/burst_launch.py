"""End-to-end load test of the live launch path, set up the way real onboarding works.

From data/mlops_teams.json it: ensures each team exists, whitelists the leader + members
(team_whitelist, competition=mlops) exactly as the real signup gate expects, creates the
leader's auth user (the on_auth_user_created trigger then auto-links the profile to the
team — identical to a real signup), and mints that leader's token. Then it fires N
concurrent POST /mlops/vm (the window-open stampede), waits for every VM to come up,
reports the per-account split, and finally tears them all down via the REAL reaper path,
timing it to prove teardown beats the grace period. Deletes its VM rows so it's rerunnable.

    uv run python scripts/burst_launch.py --challenge serve_sla
    uv run python scripts/burst_launch.py --challenge serve_sla --teams 7 --grace 300

Idempotent: reuses teams/users/whitelist it already created. Touches real EC2 + mlops_vms
and cleans both up (unless --no-cleanup).
"""

import argparse
import json
import os
import sys
import time
import urllib.error
import urllib.request
from collections import Counter
from concurrent.futures import ThreadPoolExecutor

# run-from-anywhere: backend root (parent of scripts/) on the import path
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import jwt

from app.src.db.client import get_sync_client
from app.src.settings.settings import settings
from app.src.mlops.shared.infra import accounts, aws
from app.src.mlops.shared.tasks import _batch_terminate

BACKEND = os.getenv("BACKEND_URL", "http://localhost:8000")
TEST_PW = "LoadTest!2026-evalda"  # known password for the seeded leader users
TEAMS_JSON = os.path.join(ROOT, "data", "mlops_teams.json")


# ── identity setup (real onboarding flow, from the JSON whitelist) ──────────────
def _find_user(db, email: str):
    page = 1
    while True:
        res = db.auth.admin.list_users(page=page, per_page=200)
        users = res if isinstance(res, list) else getattr(res, "users", [])
        if not users:
            return None
        for u in users:
            if (u.email or "").lower() == email.lower():
                return u.id
        if len(users) < 200:
            return None
        page += 1


def ensure_identities(db, n):
    """For the first n teams in the JSON: ensure team + whitelist + leader user exist,
    exactly as a real signup would. Returns [(team_id, leader_user_id, leader_email)]."""
    teams = json.load(open(TEAMS_JSON))[:n]
    out = []
    for t in teams:
        name, leader, members = t["name"], t["leader_email"], t.get("members", [])

        ex = db.table("mlops_teams").select("id").eq("name", name).execute().data
        team_id = ex[0]["id"] if ex else (
            db.table("mlops_teams").insert({"name": name}).execute().data[0]["id"]
        )

        # whitelist the whole roster (gates signup; leader claims creator_id)
        db.table("team_whitelist").upsert(
            {"email": leader, "team_id": team_id, "competition": "mlops", "is_leader": True}
        ).execute()
        for m in members:
            db.table("team_whitelist").upsert(
                {"email": m, "team_id": team_id, "competition": "mlops", "is_leader": False}
            ).execute()

        # create the leader's auth user -> the trigger auto-creates the linked profile
        uid = _find_user(db, leader)
        if not uid:
            try:
                uid = db.auth.admin.create_user(
                    {"email": leader, "password": TEST_PW, "email_confirm": True}
                ).user.id
            except Exception:
                uid = _find_user(db, leader)
                if not uid:
                    raise

        # Realign the profile to THIS team unconditionally. The backend keys VM rows off
        # profiles.team_id, so if a leader carries a stale team_id from an earlier reseed
        # (the trigger linked it, or the create-except path skipped the update) teardown
        # would query the wrong id and orphan the VMs. Read it back as the source of truth.
        db.table("profiles").update(
            {"team_id": team_id, "competition": "mlops"}
        ).eq("id", uid).execute()
        prof = db.table("profiles").select("team_id").eq("id", uid).single().execute().data

        out.append((prof["team_id"], uid, leader))
    return out


def _hs256(user_id: str) -> str:
    now = int(time.time())
    return jwt.encode(
        {"sub": user_id, "aud": "authenticated", "role": "authenticated",
         "iat": now, "exp": now + 3600},
        settings.supabase_jwt_secret,
        algorithm="HS256",
    )


def _accepts(token: str) -> bool:
    try:
        return bool(get_sync_client().auth.get_user(token).user)
    except Exception:
        return False


def mint_tokens(n):
    db = get_sync_client()
    ids = ensure_identities(db, n)
    print(f"using {len(ids)} teams from {os.path.basename(TEAMS_JSON)}")
    hs = [(tid, _hs256(uid), email) for tid, uid, email in ids]
    if _accepts(hs[0][1]):
        print("HS256 team tokens accepted by Supabase")
        return [(tid, tok) for tid, tok, _ in hs]
    # legacy secret not accepted -> sign in the seeded leaders for real tokens
    print("HS256 rejected; signing in seeded leaders for real session tokens...")
    out = []
    for tid, _, email in hs:
        try:
            s = db.auth.sign_in_with_password({"email": email, "password": TEST_PW})
            out.append((tid, s.session.access_token))
        except Exception as e:
            print(f"  sign-in failed for {email}: {e}")
    if not out:
        sys.exit("FAIL: no accepted tokens (HS256 + password sign-in both failed).")
    return out


# ── HTTP ──────────────────────────────────────────────────────────────────────
def _req(method: str, path: str, token: str):
    req = urllib.request.Request(
        f"{BACKEND}{path}", method=method, headers={"Authorization": f"Bearer {token}"}
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return r.status, json.loads(r.read() or "null")
    except urllib.error.HTTPError as e:
        body = e.read().decode()
        try:
            body = json.loads(body)
        except ValueError:
            pass
        return e.code, body


def launch(idx, token, challenge):
    t0 = time.perf_counter()
    code, body = _req("POST", f"/mlops/vm?challenge={challenge}", token)
    dt = time.perf_counter() - t0
    detail = body.get("detail") if isinstance(body, dict) else body
    vm = body.get("vm_id") if isinstance(body, dict) else None
    print(f"  team[{idx}] {code} {dt:5.2f}s  {('vm=' + vm) if vm else (detail or '')}")
    return code


def poll_running(idx, token, challenge, timeout=300):
    t0 = time.perf_counter()
    last = None
    while time.perf_counter() - t0 < timeout:
        _, body = _req("GET", f"/mlops/vm?challenge={challenge}", token)
        st = body.get("status") if isinstance(body, dict) else None
        if st != last:
            print(f"  team[{idx}] -> {st}  ({time.perf_counter() - t0:.0f}s)")
            last = st
        if st in ("running", "error", "terminated"):
            return st, time.perf_counter() - t0
        time.sleep(3)
    return last, time.perf_counter() - t0


# ── teardown timing (the grace-period proof) ───────────────────────────────────
def teardown_and_time(team_ids, grace: int) -> bool:
    db = get_sync_client()
    rows = (
        db.table("mlops_vms").select("*")
        .in_("team_id", team_ids).in_("status", ["running", "provisioning"]).execute().data
    ) or []
    if not rows:
        print("  nothing to tear down")
    else:
        by_acct = {}
        for r in rows:
            if r.get("instance_id") and r.get("account"):
                by_acct.setdefault(r["account"], []).append(r["instance_id"])
        print(f"  tearing down {len(rows)} VM(s) across accounts {list(by_acct)}")

        t0 = time.perf_counter()
        _batch_terminate(db, rows)  # the real reaper path: parallel terminate per account

        while time.perf_counter() - t0 < grace + 120:
            still = 0
            for acct_id, ids in by_acct.items():
                res = aws._ec2(accounts.get(acct_id)).describe_instances(InstanceIds=ids)
                for resv in res["Reservations"]:
                    for inst in resv["Instances"]:
                        if inst["State"]["Name"] in ("pending", "running"):
                            still += 1
            if still == 0:
                break
            time.sleep(3)

        elapsed = time.perf_counter() - t0
        ok = elapsed < grace
        print(f"  teardown freed all vCPU in {elapsed:.0f}s  (grace {grace}s)  -> "
              f"{'PASS' if ok else 'FAIL'}")

    # delete the test VM rows so the replay rule doesn't 409 the next run
    db.table("mlops_vms").delete().in_("team_id", team_ids).execute()
    print("  deleted test VM rows (rerunnable)")
    return not rows or ok


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--challenge", required=True)
    ap.add_argument("--teams", type=int, default=7)
    ap.add_argument("--grace", type=int, default=300, help="grace seconds teardown must beat")
    ap.add_argument("--no-cleanup", action="store_true", help="leave VMs up (no teardown)")
    args = ap.parse_args()

    tokens = mint_tokens(args.teams)
    team_ids = [tid for tid, _ in tokens]

    print(f"\nbursting {len(tokens)} concurrent launches of {args.challenge} at {BACKEND}")
    t0 = time.perf_counter()
    with ThreadPoolExecutor(max_workers=len(tokens)) as ex:
        codes = list(ex.map(lambda it: launch(it[0], it[1][1], args.challenge), enumerate(tokens)))
    print(f"burst sent in {time.perf_counter() - t0:.2f}s  status codes: {dict(Counter(codes))}")

    accepted = [(i, tokens[i][1]) for i in range(len(tokens)) if codes[i] == 200]
    if accepted:
        print(f"\nwaiting for {len(accepted)} VMs to reach running...")
        with ThreadPoolExecutor(max_workers=len(accepted)) as ex:
            finals = list(ex.map(
                lambda it: poll_running(it[0], it[1], args.challenge), accepted))
        print(f"final states: {dict(Counter(s for s, _ in finals))}")
        print(f"slowest provision: {max((d for _, d in finals), default=0):.0f}s")
        rows = (get_sync_client().table("mlops_vms").select("account")
                .in_("team_id", team_ids).execute().data) or []
        print(f"account split: {dict(Counter(r.get('account') for r in rows))}")

    if args.no_cleanup:
        print("\n--no-cleanup: leaving VMs up (tear them down before the next run!)")
        return
    print("\ntearing down + timing against grace...")
    ok = teardown_and_time(team_ids, args.grace)
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
