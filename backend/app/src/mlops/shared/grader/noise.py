"""Schema-aware perturbation — numeric columns only.

Per the challenge design: jitter is applied to *numeric* features (continuous and
discrete) and to nothing else. Categorical/string columns are left untouched, and
missing values stay missing (so the null contract keeps being exercised). The oracle
recomputes ground truth on the perturbed rows, so any in-range jitter is "correct";
the point is freshness + dedup, not changing the answer.
"""
from dataclasses import dataclass

import numpy as np


@dataclass
class ColSpec:
    kind: str               # "continuous" | "int" | "keep"
    scale: float = 0.0      # stddev of the additive gaussian jitter
    low: float = None       # clip bounds for "int"
    high: float = None


def perturb(df, schema: dict, rng: np.random.Generator):
    """Return a perturbed copy of df. Only non-null numeric cells are touched."""
    out = df.copy().reset_index(drop=True)
    for col, spec in schema.items():
        if spec.kind == "keep" or col not in out.columns:
            continue
        s = out[col]
        mask = s.notna().to_numpy()
        if not mask.any():
            continue
        vals = s[mask].to_numpy(dtype=float)
        jittered = vals + rng.normal(0.0, spec.scale, size=vals.shape)
        if spec.kind == "int":
            jittered = np.round(jittered)
            if spec.low is not None:
                jittered = np.clip(jittered, spec.low, spec.high)
            jittered = jittered.astype(vals.dtype) if np.issubdtype(vals.dtype, np.integer) else jittered
        out.loc[mask, col] = jittered
    return out


# --- text noise (NLP challenges) ---------------------------------------------------

# non-intrusive characters to sprinkle in: punctuation that doesn't change meaning, plus
# the odd letter (some get filtered/normalised away downstream anyway). The point is
# freshness + cache-busting per grade, NOT changing what the comment is.
_NOISE_PUNCT = list(".,'`-")
_NOISE_LETTERS = list("abcdefghijklmnopqrstuvwxyz")


def perturb_text(text: str, rng: np.random.Generator, rate: float = 0.05) -> str:
    """Insert a few harmless characters at random positions. `rate` is the expected
    number of insertions per character. Trusted not to flip the comment's true label."""
    if not text:
        return text
    n_ins = int(rng.poisson(max(0.0, rate) * len(text)))
    if n_ins <= 0:
        return text
    chars = list(text)
    for _ in range(n_ins):
        pos = int(rng.integers(0, len(chars) + 1))
        # mostly punctuation, occasionally a stray letter
        if rng.random() < 0.8:
            ch = _NOISE_PUNCT[int(rng.integers(0, len(_NOISE_PUNCT)))]
        else:
            ch = _NOISE_LETTERS[int(rng.integers(0, len(_NOISE_LETTERS)))]
        chars.insert(pos, ch)
    return "".join(chars)
