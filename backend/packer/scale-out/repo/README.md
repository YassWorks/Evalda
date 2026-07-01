# Pit-Next-Lap — will the car pit on the next lap?

Binary model over F1 lap telemetry. For a given car on a given lap, predicts the
probability that it **pits on the very next lap** (`PitNextLap`). Higher score = more
likely to pit.

The shipped model is a **5-fold bagged XGBoost classifier** (`StratifiedKFold`, no SMOTE
— see below), on a mix of the raw per-lap signals and a few cheap per-row engineered
features. Compound is target-encoded by mean lap time. We average the five folds'
`predict_proba` at inference.

## Layout

```
data/            train.csv + data_dictionary.csv
src/
  config.py      paths, folds, seeds, dropped cols
  features.py    per-row feature build + compound target-encoding
  models/
    xgb_cls.py   the classifier (train + bagged predict)
train.py         build the whole bundle into models/
predict.py       load the bundle, score new rows (predict_frame)
models/          the trained bundle (shipped)
experiments/     dead ends, kept so nobody re-runs them
notebooks/       the original bake-off notebook
```

## Train

```
pip install -r requirements.txt
python train.py
```

Smoke test (trims trees, runs in a few seconds):

```
FAST_TRAIN=1 python train.py
```

## Predict

```python
import pandas as pd
from predict import predict_frame

df = pd.read_csv("data/train.csv").head(100)   # any frame with the train columns
p = predict_frame(df)                            # np.ndarray, P(pit next lap) per row
```

`predict_frame` is **per-row**: a row's score does not depend on the other rows in the
batch, so it's safe to call on one row or ten thousand. (This is deliberate — see the
note on rolling features below.)

## Notes

- Best CV was around **0.94 ROC-AUC** (XGBoost + Stratified K-Fold). Random Forest and
  LightGBM were within ~0.003; XGBoost won consistently, so that's what ships.
- **SMOTE didn't help.** The label is ~80/20 but the tree ensemble handles it; SMOTE
  slightly *hurt* AUC. Benchmark left in `experiments/smote_compare.py`.
- **`Driver` / `Race` / `Year` are dropped.** Leaving them in spiked CV — but the model
  was memorizing *who* and *where*, not the pit pattern. Cut them. `id` is just a row id.
- **Rolling-pace features are parked.** `LapTime_MA3/MA10` and the 3-vs-10 drop-off were
  our biggest single bump (~0.9365 → ~0.9406) but they need a driver's full lap history
  and **can't be computed from one isolated row**, which is what serving sees. Per-row
  features only for now. See `experiments/rolling_features.py` and `TODO.md`.
