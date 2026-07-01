from pydantic import BaseModel, field_validator
from app.src.settings.settings import settings


class DatascTeam(BaseModel):
    id: str
    name: str
    submissions_count: int
    best_score: float
    creator_id: str | None
    github_repo_link: str | None
    created_at: str
    updated_at: str

    @field_validator("submissions_count")
    @classmethod
    def validate(cls, value: int) -> int:
        if value > settings.datasc_max_submissions_per_team:
            raise ValueError(
                f"Submissions count cannot exceed {settings.datasc_max_submissions_per_team}"
            )
        return value
