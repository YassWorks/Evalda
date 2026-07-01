"""Reduce model scores to per-comment categories, then to the batch distribution."""
from toxicity.settings import LABEL_COLS, NONE_CATEGORY, CONFIDENCE_THRESHOLD

CATEGORIES = [NONE_CATEGORY] + LABEL_COLS


def assign_categories(scored: list[dict]) -> list[dict]:
    """Each scored row is {"id", "probs": [...]} in LABEL_COLS order. Reduce to one
    category per comment."""
    out = []
    for s in scored:
        probs = s["probs"]
        top = max(range(len(probs)), key=lambda i: probs[i])
        out.append({"id": s["id"], "category": LABEL_COLS[top]})
    return out


def compute_distribution(categorized: list[dict]) -> dict:
    """Roll the per-comment categories up into the batch's class distribution."""
    counts = {c: 0 for c in CATEGORIES}
    for row in categorized:
        counts[row["category"]] += 1
    return counts
