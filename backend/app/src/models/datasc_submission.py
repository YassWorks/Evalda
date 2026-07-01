from enum import Enum
from pydantic import BaseModel


class DatascSubmissionStatus(str, Enum):
    PENDING = "pending"
    PROCESSING = "processing"
    ACCEPTED = "accepted"
    REJECTED = "rejected"


class DatascSubmission(BaseModel):
    id: str
    user_id: str
    team_id: str | None
    s3_key: str | None
    status: DatascSubmissionStatus = DatascSubmissionStatus.PENDING
    size: float
    latency: float
    accuracy: float
    final_score: float
    created_at: str
