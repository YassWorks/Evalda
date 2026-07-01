"""Ingest: pull the landed batch into the pipeline."""
from toxicity import settings
from toxicity.io_utils import read_batch


def load_batch(batch_id: str) -> list[dict]:
    return read_batch(settings.landing_dir(), batch_id)
