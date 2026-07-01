"""Paths + run config. One place so we stop sprinkling ./data/ everywhere."""
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

DATA_DIR = ROOT / "data"
MODEL_DIR = ROOT / "models"          # the shippable bundle (fold models + encoders)
CACHE_DIR = ROOT / ".cache"          # gitignored scratch

TRAIN_CSV = DATA_DIR / "train.csv"
DATA_DICT = DATA_DIR / "data_dictionary.csv"

N_FOLDS = 5

# seeds — these are the ones that gave the best CV, leave them alone
SEED_CV = 42
SEED_XGB = 42

TARGET = "PitNextLap"

# dropped before training. id is just a row id; Driver/Race/Year leak *who* and *where*
# instead of the pit pattern — the CV looked great until we realized the model was
# memorizing drivers (see notebooks/ + TODO). Cut them.
DROP_COLS = ["id", "Driver", "Race", "Year"]

# Compound is target-encoded by mean LapTime (see features.py); the rest stay numeric
CAT_COLS = ["Compound"]

# dev switch: trims trees so we can smoke-test the whole pipeline in a few seconds.
# leave unset for a real run.
FAST_TRAIN = os.getenv("FAST_TRAIN") == "1"


for _d in (MODEL_DIR, CACHE_DIR):
    _d.mkdir(parents=True, exist_ok=True)
