export type Role = "user" | "admin";

export type DatascSubmissionStatus =
  | "pending"
  | "processing"
  | "accepted"
  | "rejected";

export interface Profile {
  id: string;
  team_id: string | null;
  competition: string | null;
  email: string;
  role: Role;
  created_at: string;
  updated_at: string;
}

export interface DatascTeam {
  id: string;
  name: string;
  submissions_count: number;
  best_score: number;
  creator_id: string | null;
  github_repo_link: string | null;
  created_at: string;
  updated_at: string;
}

export interface DatascTeamMember {
  id: string;
  email: string;
  role: Role;
  created_at: string;
}

export interface DatascSubmission {
  id: string;
  user_id: string;
  team_id: string | null;
  s3_key: string | null;
  status: DatascSubmissionStatus;
  size: number;
  latency: number;
  accuracy: number;
  final_score: number;
  created_at: string;
}

export interface DatascPaginatedSubmissions {
  data: DatascSubmission[];
  total: number;
  page: number;
  page_size: number;
}

// MLOps types
export type MlopsVmStatus =
  | "provisioning"
  | "running"
  | "terminated"
  | "error";

export interface MlopsVm {
  id: string;
  challenge: string;
  status: MlopsVmStatus;
  endpoint_url: string | null;
  public_ip: string | null;
  ssh_user: string | null;
  ssh_private_key: string | null;
  ssh_command: string | null;
  expires_at: string | null;
}

// in-flight: pending | grading. Terminal: graded (success), their-fault failures
// (unreachable, predict_failed, bad_response, failed_correctness), or our-fault
// (grader_error, error).
export type MlopsSubmissionStatus = string;

export interface MlopsSubmission {
  id: string;
  user_id: string;
  team_id: string | null;
  challenge: string;
  status: MlopsSubmissionStatus;
  score: number | null;
  // open-ended: serve_sla stores flat scalars; scale_out adds a nested `phases` array;
  // toxic_pie adds depth/margin + expected/participant distribution objects.
  metrics: Record<string, unknown> | null;
  created_at: string;
}

export interface MlopsPaginatedSubmissions {
  data: MlopsSubmission[];
  total: number;
  page: number;
  page_size: number;
}

// Leaderboard types
export interface DatascLeaderboardEntry {
  rank: number;
  best_score: number;
  team_name: string | null;
}

export interface DatascLeaderboardResponse {
  competition_start: string | null;
  competition_end: string | null;
  blind_start: string | null;
  is_blind: boolean;
  leaderboard: DatascLeaderboardEntry[];
}

// Admin types
export interface AdminOverviewAnalytics {
  total_users: number;
  total_teams: number;
  datasc_users: number;
  datasc_teams: number;
  datasc_submissions: number;
  datasc_accepted: number;
  mlops_users: number;
  mlops_teams: number;
  mlops_submissions: number;
  mlops_graded: number;
  jobs_in_queue: number;
}

export interface DatascAdminAnalytics {
  total_users: number;
  total_teams: number;
  total_submissions: number;
  pending_submissions: number;
  processing_submissions: number;
  accepted_submissions: number;
  rejected_submissions: number;
  avg_score: number;
  avg_accepted_score: number;
  top_score: number;
  jobs_in_queue: number;
}

export interface DatascSubmissionBucket {
  hour: string;
  pending: number;
  processing: number;
  accepted: number;
  rejected: number;
}

export interface DatascSubmissionsOverTimeResponse {
  buckets: DatascSubmissionBucket[];
}

export interface DatascScoreBucket {
  range: string;
  min: number;
  max: number;
  count: number;
}

export interface DatascScoreDistributionResponse {
  buckets: DatascScoreBucket[];
}

export interface DatascAdminTeamEntry {
  id: string;
  name: string;
  best_score: number;
  submissions_count: number;
  github_repo_link: string | null;
  member_count: number;
  created_at: string;
}

export interface DatascSubmissionEntry {
  id: string;
  user_id: string;
  team_id: string | null;
  team_name: string | null;
  status: DatascSubmissionStatus;
  size: number;
  latency: number;
  accuracy: number;
  final_score: number;
  created_at: string;
}

export interface DatascSubmissionsResponse {
  submissions: DatascSubmissionEntry[];
  total: number;
}

export interface MlopsAdminAnalytics {
  total_users: number;
  total_teams: number;
  total_submissions: number;
  pending_submissions: number;
  grading_submissions: number;
  graded_submissions: number;
  failed_submissions: number;
  vm_provisioning: number;
  vm_running: number;
  vm_terminated: number;
  vm_error: number;
  active_challenge: string | null;
  total_score_awarded: number;
}

export interface MlopsSubmissionBucket {
  hour: string;
  challenge: string;
  total: number;
  pending: number;
  grading: number;
  graded: number;
}

export interface MlopsSubmissionsOverTimeResponse {
  buckets: MlopsSubmissionBucket[];
}

export interface MlopsChallengeBreakdownEntry {
  challenge: string;
  total_submissions: number;
  teams_attempted: number;
  avg_score: number;
  max_score: number;
  graded: number;
  in_flight: number;
}

export interface MlopsChallengeBreakdownResponse {
  challenges: MlopsChallengeBreakdownEntry[];
}

export interface MlopsAdminTeamEntry {
  id: string;
  name: string;
  best_score: number;
  submissions_count: number;
  github_repo_link: string | null;
  member_count: number;
  created_at: string;
}

export interface MlopsVmEntry {
  id: string;
  team_id: string;
  team_name: string | null;
  challenge: string;
  status: MlopsVmStatus;
  public_ip: string | null;
  endpoint_url: string | null;
  expires_at: string | null;
  created_at: string;
}

export interface MlopsVmsResponse {
  vms: MlopsVmEntry[];
}

export interface MlopsSubmissionEntry {
  id: string;
  user_id: string;
  team_id: string | null;
  team_name: string | null;
  challenge: string;
  status: MlopsSubmissionStatus;
  score: number;
  created_at: string;
}

export interface MlopsSubmissionsResponse {
  submissions: MlopsSubmissionEntry[];
  total: number;
}
