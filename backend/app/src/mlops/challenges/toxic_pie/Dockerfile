# toxic-pie grader image.
# Build context = app/src/mlops  (so it can copy shared/ + this challenge + the holdout).
#   docker build -f challenges/toxic_pie/Dockerfile -t mlops-grader-toxic_pie .
# The .dockerignore at the context root strips everything not needed for grading.
# No model deps: this grader scores against the holdout's labels and never loads a model.
FROM python:3.11-slim-bookworm

WORKDIR /app

COPY challenges/toxic_pie/requirements.txt /tmp/requirements.txt
RUN pip install --no-cache-dir -r /tmp/requirements.txt

# the mlops tree lands at /app/mlops; relative imports resolve under the `mlops` root.
# Copy ONLY this challenge + shared + its own holdout, never another challenge's code or
# hidden holdout.
COPY __init__.py /app/mlops/__init__.py
COPY shared/ /app/mlops/shared/
COPY challenges/__init__.py /app/mlops/challenges/__init__.py
COPY challenges/toxic_pie/ /app/mlops/challenges/toxic_pie/
COPY holdout_sets/toxic_pie/ /app/mlops/holdout_sets/toxic_pie/

ENV PYTHONPATH=/app \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1

# run unprivileged
RUN useradd --create-home grader && chown -R grader /app
USER grader

ENTRYPOINT ["python", "-m", "mlops.challenges.toxic_pie.grader"]
