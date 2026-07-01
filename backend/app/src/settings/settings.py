from pathlib import Path
from typing import ClassVar

from pydantic import computed_field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Centralized settings for DQJudge application."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    supabase_url: str | None = None
    supabase_key: str | None = None
    supabase_jwt_secret: str = ""

    admin_email: str | None = None
    admin_password: str | None = None

    # --- invite codes (per competition) ---
    datasc_code: str = ""
    mlops_code: str = ""

    datasc_max_submissions_per_team: ClassVar[int] = 20
    prefix: ClassVar[str] = "~/app/.cache/dqjudge"

    default_paths: ClassVar[dict] = {
        "logs": str(Path(f"{prefix}/logs").expanduser())
    }

    env: str | None = None

    datasc_submissions_bucket_name: str = "datasc_submissions"

    # ---------------------------------------------------
    # ----------------- Docker settings -----------------
    # ---------------------------------------------------

    container_cpu_period: ClassVar[int] = 100_000

    # --- security check settings ---
    datasc_sandbox_image_name: str = "dqjudge-verify"
    datasc_sandbox_timeout_seconds: int = 30
    datasc_sandbox_mem_limit: str = "128m"
    datasc_sandbox_cpu_quota: int = 50000  # --> half a core

    datasc_submissions_path: str = "/mnt/submissions"
    datasc_submissions_volume_name: str = "submissions_vol"

    datasc_submissions_tmpfs_size: str = "1G"

    # ---------------------------------------------------

    # --- judging pipeline settings ---
    datasc_judge_image_name: str = "dqjudge-judge"
    datasc_judge_timeout_seconds: int = 180
    datasc_judge_mem_limit: str = "4g"
    datasc_judge_cpu_quota: int = 100000  # --> 1 core

    datasc_extractor_image_name: str = "python:3.10-slim-bookworm"

    datasc_judging_path: str = "/mnt/judging"
    datasc_judging_volume_name: str = "judging_vol"

    datasc_judging_tmpfs_size: str = "4G"

    # ------

    datasc_judging_base_dir_container: ClassVar[str] = "/judging"

    # --- validation data settings ---
    datasc_features_data_host_dir: str | None = None  # <-- value fed at runtime via compose.yml
    datasc_features_data_runner_dir: ClassVar[str] = "/features"

    datasc_labels_data_host_dir: str | None = None

    # ---------------------------------------------------
    # ---------------------------------------------------
    # ---------------------------------------------------

    chunk_size: ClassVar[int] = 1024 * 1024
    max_upload_size: ClassVar[int] = 50 * 1024 * 1024  # --> 50 mb

    # --- redis settings ---
    redis_host: str = "redis"
    redis_port: int = 6379
    redis_password: str | None = None

    @computed_field
    @property
    def redis_url(self) -> str:
        return f"redis://:{self.redis_password}@{self.redis_host}:{self.redis_port}/0"

    job_concurrency: int = 5  # --> # jobs to run in parallel using celery

    # --- frontend/cors settings ---
    frontend_url: str = "*"

    # --- competition timing ---

    # in ISO format
    datasc_competition_start: str = ""
    datasc_competition_end: str = ""
    datasc_blind_duration_hours: float = 1

    # --- validation data URLs ---

    datasc_features_url: str = ""
    datasc_labels_url: str = ""

    datasc_teams_url: str = ""


settings = Settings()
