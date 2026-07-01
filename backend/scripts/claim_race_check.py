"""Concurrency proof for the atomic VM-slot claim (mlops_claim_vm_slot) against the REAL
database — the one surface a pure unit test can't cover (advisory lock + real parallel
connections). Run this before any live test:

    uv run python scripts/claim_race_check.py

It fires concurrent claims for real teams and asserts:
  - balanced: no account is ever pushed past its slot count, and exactly min(teams, slots)
    claims succeed;
  - replay: a team claiming the same challenge twice gets 'already_played';
  - busy: a team with an active VM can't claim a second challenge;
  - no_capacity: when every slot is full, extra teams get 'no_capacity' (never an insert).

Mutates mlops_vms but cleans up every row it creates. Needs >= 2 teams in mlops_teams.
"""

import os
import sys
from collections import Counter
from concurrent.futures import ThreadPoolExecutor

# run-from-anywhere: put the backend root (parent of scripts/) on the import path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from supabase import create_client

from app.src.db.client import get_sync_client
from app.src.mlops.shared.infra import accounts
from app.src.mlops.shared.settings import mlops_settings
from app.src.settings.settings import settings

CH_A, CH_B = "serve_sla", "scale_out"


def _fresh_client():
    # the app's get_sync_client() caches ONE client; its httpx/HTTP-2 transport isn't
    # thread-safe, so each concurrent thread needs its own.
    return create_client(settings.supabase_url, settings.supabase_key)


def claim(team_id: str, challenge: str, slots: int) -> dict:
    res = _fresh_client().rpc(
        "mlops_claim_vm_slot",
        {
            "p_team_id": team_id,
            "p_challenge": challenge,
            "p_accounts": ACCT_IDS,
            "p_slots_per_account": slots,
        },
    ).execute()
    return res.data[0] if res.data else {"status": "no_data"}


def cleanup(team_ids, challenges=(CH_A, CH_B)):
    db = get_sync_client()
    for t in team_ids:
        for c in challenges:
            db.table("mlops_vms").delete().eq("team_id", t).eq("challenge", c).execute()


def banner(msg):
    print(f"\n=== {msg} ===")


db = get_sync_client()
ACCT_IDS = [a.id for a in accounts.discover()]
if not ACCT_IDS:
    sys.exit("FAIL: no AWS accounts configured (AWS_ACCESS_KEY_ID*).")

teams = [r["id"] for r in db.table("mlops_teams").select("id").execute().data or []]
if len(teams) < 2:
    sys.exit(f"FAIL: need >= 2 teams in mlops_teams, found {len(teams)}.")

slots = mlops_settings.slots_per_account
total = len(ACCT_IDS) * slots
print(f"accounts={ACCT_IDS}  slots/account={slots}  total slots={total}  teams={len(teams)}")
cleanup(teams)  # clear any leftovers from a prior run

# 1) BALANCED — all teams claim the same challenge at once, realistic slot count.
banner("balanced (concurrent)")
with ThreadPoolExecutor(max_workers=len(teams)) as ex:
    res = list(ex.map(lambda t: (t, claim(t, CH_A, slots)), teams))
oks = [r for _, r in res if r["status"] == "ok"]
dist = Counter(r["account"] for r in oks)
print(f"  ok={len(oks)}/{len(teams)}  distribution={dict(dist)}")
assert len(oks) == min(len(teams), total), f"expected {min(len(teams), total)} ok, got {len(oks)}"
assert all(n <= slots for n in dist.values()), f"OVER-COMMIT detected: {dict(dist)}"
print("  PASS: no account exceeded its slots, count correct")
cleanup(teams)

# 2) REPLAY — same team, same challenge, twice.
banner("replay")
r1, r2 = claim(teams[0], CH_A, slots), claim(teams[0], CH_A, slots)
assert r1["status"] == "ok" and r2["status"] == "already_played", (r1, r2)
print("  PASS: second claim -> already_played")
# leave teams[0] CH_A active for the busy test, then clean both

# 3) BUSY — same team tries a different challenge while one is active.
banner("busy")
r3 = claim(teams[0], CH_B, slots)
assert r3["status"] == "busy", r3
print("  PASS: second challenge while active -> busy")
cleanup([teams[0]])

# 4) NO_CAPACITY — force overflow with a tight slot count.
banner("no_capacity (concurrent, tight slots)")
tight = 1  # total capacity = len(accounts) * 1
with ThreadPoolExecutor(max_workers=len(teams)) as ex:
    res = list(ex.map(lambda t: (t, claim(t, CH_A, tight)), teams))
oks = [r for _, r in res if r["status"] == "ok"]
noc = [r for _, r in res if r["status"] == "no_capacity"]
print(f"  ok={len(oks)}  no_capacity={len(noc)}  (capacity={len(ACCT_IDS) * tight})")
assert len(oks) == len(ACCT_IDS) * tight, f"expected {len(ACCT_IDS) * tight} ok"
assert len(oks) + len(noc) == len(teams), "every team should be ok or no_capacity"
print("  PASS: overflow rejected cleanly, capacity never exceeded")
cleanup(teams)

print("\nALL CLAIM-RACE CHECKS PASSED")
