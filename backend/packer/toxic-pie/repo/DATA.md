# Dataset

User comments labelled for toxicity. Each row is one comment: a stable `id`, the raw
`comment_text`, and six binary toxicity flags. A comment can carry several flags at once
(it can be both an insult and identity hate), or none at all (a clean comment, all six
zero).

Labels: `toxic`, `severe_toxic`, `obscene`, `threat`, `insult`, `identity_hate`.

The text is raw user content, so expect noise: mixed casing, markup leftovers, urls,
non-ascii, and the occasional empty or whitespace-only comment. `clean_text()` in
`src/features.py` handles the empty/null cases the vectorizer would otherwise reject; the
rest is left as-is on purpose (punctuation and casing carry signal for this task).

The label distribution is heavily imbalanced, most comments are clean, and the rarer
labels (`severe_toxic`, `threat`, `identity_hate`) have very few positives. Keep that in
mind before reading too much into any single label's calibration.

## Files

- `data/train.csv` — labelled comments (`id`, `comment_text`, + the six label columns).
- `data/data_dictionary.csv` — every column and what it means.
