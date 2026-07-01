"""Pipeline settings: paths, the category set, the toxicity confidence threshold.

One place so the tasks don't each hardcode their own values.
"""
import os
from pathlib import Path

# category list is defined over in aggregate now, re-export it here so existing imports
# (`from toxicity.settings import CATEGORIES`) keep working.
from toxicity.aggregate import CATEGORIES  # noqa: F401

REPO_ROOT = Path(__file__).resolve().parents[2]

LABEL_COLS = ["toxic", "severe_toxic", "obscene", "threat", "insult", "identity_hate"]
NONE_CATEGORY = "none"

# a comment is "none" unless the model is at least this confident about some label
CONFIDENCE_THRESHOLD = 0.5

# legacy flag, leaving it wired until the v2 scorer is ready
USE_EXPERIMENTAL = False


def landing_dir() -> Path:
    """Where /store-data drops batches for the pipeline to pick up."""
    from airflow.models import Variable

    # the box exports TOXIC_LANDING_DIR for the ingest app to write into; read it here.
    return Path(Variable.get("toxic_landing_dir", default_var="/opt/airflow/landing"))
