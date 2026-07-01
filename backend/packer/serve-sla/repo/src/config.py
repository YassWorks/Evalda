"""Paths + run config. Single place so we stop hardcoding `./data/` everywhere."""
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

DATA_DIR = ROOT / "data"
MODEL_DIR = ROOT / "models"          # the shippable bundle (fold models + encoders + merge params)
CACHE_DIR = ROOT / ".cache"          # intermediate featurized frames, gitignored

TRAIN_CSV = DATA_DIR / "train.csv"
DATA_DICT = DATA_DIR / "data_dictionary.csv"

N_FOLDS = 5

# seeds — kept the ones that gave us the best CV, don't touch
SEED_CV = 888
SEED_CAT = 43
SEED_LGB = 42

# numerical cols we keep as-is (everything else numeric gets a *_trans2cat twin, see features.py)
KEEP_NUMERIC = ["donor_age", "age_at_hct"]

# columns lightgbm choked on as categories, dropped after a few painful debugging hours
LGB_DROP_COLS = [
    "year_hct_trans2cat",
    "hla_match_a_high_trans2cat",
    "hla_match_b_low_trans2cat",
    "comorbidity_score_trans2cat",
]

TARGET_EVENT = "efs"
TARGET_TIME = "efs_time"

# dev switch: trims estimators/trials so we can smoke-test the whole pipeline fast.
# leave unset for a real training run.
FAST_TRAIN = os.getenv("FAST_TRAIN") == "1"


for _d in (MODEL_DIR, CACHE_DIR):
    _d.mkdir(parents=True, exist_ok=True)
