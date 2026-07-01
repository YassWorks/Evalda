# serve-sla grader image.
# Build context = app/src/mlops  (so it can copy shared/ + this challenge + the holdout).
#   docker build -f challenges/serve_sla/Dockerfile -t mlops-grader-serve_sla .
# The .dockerignore at the context root strips everything not needed for grading.
FROM python:3.11-slim-bookworm

# libgomp1: required at runtime by lightgbm / catboost
RUN apt-get update \
    && apt-get install -y --no-install-recommends libgomp1 \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY challenges/serve_sla/requirements.txt /tmp/requirements.txt
RUN pip install --no-cache-dir -r /tmp/requirements.txt

# the mlops tree lands at /app/mlops; relative imports resolve under the `mlops` root.
# Copy ONLY this challenge + shared + its own holdout — never another challenge's code or
# hidden holdout. (.dockerignore strips the backend-only shared/* modules + caches.)
COPY __init__.py /app/mlops/__init__.py
COPY shared/ /app/mlops/shared/
COPY challenges/__init__.py /app/mlops/challenges/__init__.py
COPY challenges/serve_sla/ /app/mlops/challenges/serve_sla/
COPY holdout_sets/serve_sla/ /app/mlops/holdout_sets/serve_sla/

ENV PYTHONPATH=/app \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1

# run unprivileged
RUN useradd --create-home grader && chown -R grader /app
USER grader

ENTRYPOINT ["python", "-m", "mlops.challenges.serve_sla.grader"]
