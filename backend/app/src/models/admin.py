from pydantic import BaseModel


# ---------------------------------------------------------------------------
# Overview
# ---------------------------------------------------------------------------


class AdminOverviewAnalytics(BaseModel):
    total_users: int
    total_teams: int
    datasc_users: int
    datasc_teams: int
    datasc_submissions: int
    datasc_accepted: int
    mlops_users: int
    mlops_teams: int
    mlops_submissions: int
    mlops_graded: int
    jobs_in_queue: int


# ---------------------------------------------------------------------------
# Data Science
# ---------------------------------------------------------------------------


class DatascAdminAnalytics(BaseModel):
    total_users: int
    total_teams: int
    total_submissions: int
    pending_submissions: int
    processing_submissions: int
    accepted_submissions: int
    rejected_submissions: int
    avg_score: float
    avg_accepted_score: float
    top_score: float
    jobs_in_queue: int


class DatascSubmissionBucket(BaseModel):
    hour: str
    pending: int
    processing: int
    accepted: int
    rejected: int


class DatascSubmissionsOverTimeResponse(BaseModel):
    buckets: list[DatascSubmissionBucket]


class DatascScoreBucket(BaseModel):
    range: str
    min: float
    max: float
    count: int


class DatascScoreDistributionResponse(BaseModel):
    buckets: list[DatascScoreBucket]


class DatascAdminTeamEntry(BaseModel):
    id: str
    name: str
    best_score: float
    submissions_count: int
    github_repo_link: str | None
    member_count: int
    created_at: str


class DatascSubmissionEntry(BaseModel):
    id: str
    user_id: str
    team_id: str | None
    team_name: str | None
    status: str
    size: float
    latency: float
    accuracy: float
    final_score: float
    created_at: str


class DatascSubmissionsResponse(BaseModel):
    submissions: list[DatascSubmissionEntry]
    total: int = 0


# ---------------------------------------------------------------------------
# MLOps
# ---------------------------------------------------------------------------


class MlopsAdminAnalytics(BaseModel):
    total_users: int
    total_teams: int
    total_submissions: int
    pending_submissions: int
    grading_submissions: int
    graded_submissions: int
    failed_submissions: int
    vm_provisioning: int
    vm_running: int
    vm_terminated: int
    vm_error: int
    active_challenge: str | None
    total_score_awarded: float


class MlopsSubmissionBucket(BaseModel):
    hour: str
    challenge: str
    total: int
    pending: int
    grading: int
    graded: int


class MlopsSubmissionsOverTimeResponse(BaseModel):
    buckets: list[MlopsSubmissionBucket]


class MlopsChallengeBreakdownEntry(BaseModel):
    challenge: str
    total_submissions: int
    teams_attempted: int
    avg_score: float
    max_score: float
    graded: int
    in_flight: int


class MlopsChallengeBreakdownResponse(BaseModel):
    challenges: list[MlopsChallengeBreakdownEntry]


class MlopsAdminTeamEntry(BaseModel):
    id: str
    name: str
    best_score: float
    submissions_count: int
    github_repo_link: str | None
    member_count: int
    created_at: str


class MlopsVmEntry(BaseModel):
    id: str
    team_id: str
    team_name: str
    challenge: str
    status: str
    public_ip: str | None
    endpoint_url: str | None
    expires_at: str | None
    created_at: str


class MlopsVmsResponse(BaseModel):
    vms: list[MlopsVmEntry]


class MlopsSubmissionEntry(BaseModel):
    id: str
    user_id: str
    team_id: str | None
    team_name: str | None
    challenge: str
    status: str
    score: float
    created_at: str


class MlopsSubmissionsResponse(BaseModel):
    submissions: list[MlopsSubmissionEntry]
    total: int = 0
