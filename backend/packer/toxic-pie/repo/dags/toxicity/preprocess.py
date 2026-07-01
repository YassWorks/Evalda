"""Preprocess: validate, normalize, dedupe the raw batch before scoring."""


def validate_comments(rows: list[dict]) -> list[dict]:
    """Drop rows the model can't score: blank/whitespace-only text, or no id."""
    clean = []
    for r in rows:
        text = (r.get("comment_text") or "").strip()
        if not text or r.get("id") is None:
            continue
        clean.append({"id": r["id"], "comment_text": text})
    return clean


def normalize_text(rows: list[dict]) -> list[dict]:
    """Collapse runs of whitespace; the vectorizer handles casing/punctuation itself."""
    return [{"id": r["id"], "comment_text": " ".join(r["comment_text"].split())} for r in rows]


def dedupe_comments(rows: list[dict]) -> list[dict]:
    """Keep the first occurrence of each id."""
    seen, out = set(), []
    for r in rows:
        if r["id"] in seen:
            continue
        seen.add(r["id"])
        out.append(r)
    return out
