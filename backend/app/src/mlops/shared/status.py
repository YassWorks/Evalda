"""Submission status accounting for quota + best_score.

A grade either yields the team's own verdict (consumes a quota attempt) or fails on
our side (free). Quota is a live COUNT over landed statuses, so the same denylist
drives the quota check, the in-flight guard, and best_score. Grader statuses come from
shared/grader/base.py + the grade task's own error handler.
"""

# non-terminal: a grade is still running
INFLIGHT_STATUSES = ("pending", "grading")

# our-side failures: never consume an attempt
SYSTEM_ERROR_STATUSES = ("grader_error", "error")

# statuses that do NOT consume a quota attempt (in-flight or our fault). Everything
# else — including their-fault outcomes (unreachable / predict_failed / bad_response /
# failed_correctness) and a real score — counts.
NON_COUNTING_STATUSES = INFLIGHT_STATUSES + SYSTEM_ERROR_STATUSES


def counts_toward_quota(status: str) -> bool:
    return status not in NON_COUNTING_STATUSES
