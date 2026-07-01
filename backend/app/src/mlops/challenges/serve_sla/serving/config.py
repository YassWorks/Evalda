"""Paths + constants for the vendored inference path. All relative to this dir."""
from pathlib import Path

HERE = Path(__file__).resolve().parent

MODEL_DIR = HERE / "artifacts"          # the frozen bundle
DATA_DICT = HERE / "data_dictionary.csv"

N_FOLDS = 5

TARGET_EVENT = "efs"
TARGET_TIME = "efs_time"

# numeric cols kept as-is; everything else numeric also gets a *_trans2cat twin
KEEP_NUMERIC = ["donor_age", "age_at_hct"]

# columns the regressor refused to treat as categories — dropped before lgbm
LGB_DROP_COLS = [
    "year_hct_trans2cat",
    "hla_match_a_high_trans2cat",
    "hla_match_b_low_trans2cat",
    "comorbidity_score_trans2cat",
]
