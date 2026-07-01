"""Experimental transformer-based scorer. NOT wired into the pipeline.

Parked half-finished so we don't lose the work. Don't import this into the DAG, it pulls
in torch and hasn't been validated against the reference. Gated behind
settings.USE_EXPERIMENTAL for whenever someone picks it back up. -- M.
"""


def score_with_transformer(rows):
    raise NotImplementedError("v2 scorer parked, see TODO")
