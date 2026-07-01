from enum import Enum
from pydantic import BaseModel


class Role(str, Enum):
    USER = "user"
    ADMIN = "admin"


class Profile(BaseModel):
    id: str
    team_id: str | None
    competition: str | None
    email: str
    role: Role
    created_at: str
    updated_at: str
