"""Paths + constants for the vendored inference path. All relative to this dir."""
from pathlib import Path

HERE = Path(__file__).resolve().parent

MODEL_DIR = HERE / "artifacts"          # the frozen bundle
DATA_DICT = HERE / "data_dictionary.csv"

N_FOLDS = 5

TARGET = "PitNextLap"
