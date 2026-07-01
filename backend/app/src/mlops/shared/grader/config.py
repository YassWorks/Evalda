"""Runtime knobs for the in-sandbox grader. Env-overridable, no backend deps.

Defaults are deliberately conservative — they bound how long a misbehaving (or
hostile) participant endpoint can tie the grader up.
"""
import os


def _f(env, default):
    return float(os.getenv(env, default))


def _i(env, default):
    return int(os.getenv(env, default))


# --- HTTP client hardening (see client.py) ---
CONNECT_TIMEOUT = _f("MLOPS_CONNECT_TIMEOUT", 5.0)
READ_TIMEOUT = _f("MLOPS_READ_TIMEOUT", 10.0)     # per-read; caps a stalled stream
WRITE_TIMEOUT = _f("MLOPS_WRITE_TIMEOUT", 5.0)
POOL_TIMEOUT = _f("MLOPS_POOL_TIMEOUT", 5.0)

# hard ceiling on a whole request regardless of per-read timeouts — defeats a
# slowloris trickle that resets the read clock just before it fires.
REQUEST_DEADLINE = _f("MLOPS_REQUEST_DEADLINE", 20.0)

# refuse to buffer an unbounded response body (decompression/oversize bomb).
MAX_RESPONSE_BYTES = _i("MLOPS_MAX_RESPONSE_BYTES", 16 * 1024 * 1024)
MAX_CONNECTIONS = _i("MLOPS_MAX_CONNECTIONS", 512)

# --- readiness gate ---
HEALTH_TIMEOUT = _f("MLOPS_HEALTH_TIMEOUT", 5.0)
READINESS_TIMEOUT = _f("MLOPS_READINESS_TIMEOUT", 120.0)
READINESS_POLL = _f("MLOPS_READINESS_POLL", 2.0)
