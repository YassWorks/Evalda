"""Pure helpers over the mlops_challenge_windows rows (the schedule source of truth).

Callers fetch the rows in their own sync/async style (launch is async, the worker is
sync) and pass them in, so the schedule logic lives in one place without duplicating the
DB call. A row is {challenge, opens_at, closes_at, sort_order}.

Dev convenience: an EMPTY schedule means "unscheduled" -> everything is always-open and
nothing is ever force-closed, mirroring competition_window with start/end unset. Populate
the table to enforce the sequence in prod.
"""

from datetime import datetime, timezone


def _parse(value) -> datetime | None:
    if not value:
        return None
    if isinstance(value, datetime):
        dt = value
    else:
        dt = datetime.fromisoformat(value)
    return dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt


def _rows(rows) -> list:
    return rows if isinstance(rows, list) else []


def _find(rows, challenge) -> dict | None:
    return next((r for r in _rows(rows) if r.get("challenge") == challenge), None)


def is_open(rows, challenge: str, now: datetime | None = None) -> bool:
    """True if this challenge is launchable now. Empty schedule => always open (dev);
    otherwise the challenge needs a window row and now must fall inside it."""
    rows = _rows(rows)
    if not rows:
        return True
    w = _find(rows, challenge)
    if not w:
        return False
    now = now or datetime.now(timezone.utc)
    opens, closes = _parse(w.get("opens_at")), _parse(w.get("closes_at"))
    return opens is not None and closes is not None and opens <= now < closes


def closes_at(rows, challenge: str) -> datetime | None:
    """When this challenge's window ends — i.e. when its VMs must die. None if unscheduled."""
    w = _find(rows, challenge)
    return _parse(w.get("closes_at")) if w else None


def closed_challenges(rows, now: datetime | None = None) -> set[str]:
    """Challenges whose window has already ended — their VMs are due for the sweep."""
    now = now or datetime.now(timezone.utc)
    out = set()
    for r in _rows(rows):
        closes = _parse(r.get("closes_at"))
        if closes is not None and now >= closes:
            out.add(r["challenge"])
    return out
