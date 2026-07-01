# Dataset

Per-lap F1 race telemetry: one row = one car on one lap, tagged with whether that car
pits on the **next** lap. ~307k rows, 15 feature columns + the target. Originally from a
Kaggle Playground tabular competition; the lap signals are synthetic but modelled on real
race timing feeds, so they carry no real team data.

The target `PitNextLap` is binary and **imbalanced** — roughly **80% `0` / 20% `1`**
(most laps, you don't pit). That imbalance drove the modelling choices (stratified folds,
and the SMOTE experiment that didn't pan out — see `TODO.md`).

## Files

- `data/train.csv` — the training set, with the target `PitNextLap`.
- `data/data_dictionary.csv` — every column, its type, and a one-line description.

Column types (`Categorical` / `Numerical` / `Identifier` / `Target`) live in the data
dictionary. The shipped model uses the numeric per-lap signals plus a target-encoded
`Compound`; `id`, `Driver`, `Race` and `Year` are documented but **dropped** before
training (see `README.md` for why).

## A note on the rolling features

A few of the strongest features in the notebook — moving averages of lap time over the
last 3 and 10 laps, and their difference — are **sequence features**: they need a
driver's ordered lap history within a race (`groupby(Driver, Year, Race)` + `shift` +
`rolling`). They are **not** in the shipped feature set, because the production path
scores one lap event at a time and never has the surrounding history. See
`experiments/rolling_features.py`.
