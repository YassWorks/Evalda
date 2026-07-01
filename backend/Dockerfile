FROM python:3.13-slim-bookworm

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /app

RUN apt-get update \
    && apt-get install -y --no-install-recommends build-essential curl unzip ca-certificates \
    && rm -rf /var/lib/apt/lists/*

# Terraform — the provision worker shells out to it to build challenge VMs.
# (AWS auth is via env vars; no AWS CLI needed.)
ARG TERRAFORM_VERSION=1.10.5
RUN curl -fsSL "https://releases.hashicorp.com/terraform/${TERRAFORM_VERSION}/terraform_${TERRAFORM_VERSION}_linux_amd64.zip" -o /tmp/tf.zip \
    && unzip /tmp/tf.zip -d /usr/local/bin \
    && rm /tmp/tf.zip \
    && terraform version

RUN pip install --no-cache-dir uv

COPY pyproject.toml .

RUN uv pip install --system --no-cache -e .

COPY . .

RUN useradd --create-home --shell /bin/bash appuser
RUN chown -R appuser:appuser /app

# tf state lives on a named volume; pre-create the mountpoint owned by appuser so a
# fresh volume inherits that ownership (Docker copies it on first mount).
RUN mkdir -p /mnt/mlops_tfstate && chown -R appuser:appuser /mnt/mlops_tfstate

USER appuser

EXPOSE 8000

CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
