from typing import Optional
from pydantic import BaseModel


class MlopsLeaderboardEntry(BaseModel):
    rank: int
    best_score: float
    team_name: Optional[str] = None  # only populated for the requester's own team


class MlopsLeaderboardResponse(BaseModel):
    competition_start: Optional[str] = None
    competition_end: Optional[str] = None
    blind_start: Optional[str] = None
    is_blind: bool
    leaderboard: list[MlopsLeaderboardEntry]
