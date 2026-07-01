"""Paths + run config. One place so we stop sprinkling ./data/ around every file."""
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

DATA_DIR = ROOT / "data"
MODEL_DIR = ROOT / "models"          # the shippable bundle (vectorizer + per-label models)
CACHE_DIR = ROOT / ".cache"          # scratch, gitignored

TRAIN_CSV = DATA_DIR / "train.csv"
DATA_DICT = DATA_DIR / "data_dictionary.csv"

ID_COL = "id"
TEXT_COL = "comment_text"

# the six toxicity flags, in THIS order. predict_frame returns its columns in this order
# and downstream reads them positionally, so don't reorder them.
LABEL_COLS = ["toxic", "severe_toxic", "obscene", "threat", "insult", "identity_hate"]

SEED = 42

# tf-idf knobs, straight from the nbsvm paper settings. sublinear_tf was the one that
# actually moved the score (see TODO), the rest are mostly the defaults that paper used.
NGRAM_RANGE = (1, 2)
MIN_DF = 3
MAX_DF = 0.9

# had to cap the vocab. the full bigram vocab was ~1M+ terms and the pickled vectorizer +
# coef matrices blew past a few hundred MB, the CI box OOM'd packing the bundle. 50k keeps
# basically all the signal (CV moved < 0.002) and the bundle stays small. bump it if you've
# got the RAM. -- A.
MAX_FEATURES = 50000

# logreg strength. paper uses C=4 with the dual formulation.
LR_C = 4.0

# dev switch: subsample rows + shrink the vocab so the whole pipeline smoke-tests in ~a
# minute. leave unset for a real run.
FAST_TRAIN = os.getenv("FAST_TRAIN") == "1"
FAST_ROWS = 20000
FAST_FEATURES = 8000

for _d in (MODEL_DIR, CACHE_DIR):
    _d.mkdir(parents=True, exist_ok=True)
