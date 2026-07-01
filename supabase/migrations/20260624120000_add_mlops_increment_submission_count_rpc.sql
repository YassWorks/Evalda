-------------------------------
-- Functions
-------------------------------
-- Mirrors datasc_increment_submission_count. Bumps the team's accepted-submission
-- tally shown on the team page. Quota itself is a live COUNT over mlops_submissions,
-- so this column is display-only; the worker increments it only on quota-counting
-- grades (same gate as mlops_update_best_score).
CREATE OR REPLACE FUNCTION public.mlops_increment_submission_count(team_id UUID)
RETURNS void
LANGUAGE sql
SECURITY DEFINER
SET search_path = public
AS $$
    UPDATE public.mlops_teams
    SET submissions_count = submissions_count + 1
    WHERE id = team_id;
$$;

-------------------------------
-- Permissions
-------------------------------
REVOKE EXECUTE ON FUNCTION public.mlops_increment_submission_count (UUID) FROM PUBLIC;

REVOKE EXECUTE ON FUNCTION public.mlops_increment_submission_count (UUID) FROM authenticated;

REVOKE EXECUTE ON FUNCTION public.mlops_increment_submission_count (UUID) FROM anon;

GRANT EXECUTE ON FUNCTION public.mlops_increment_submission_count (UUID) TO service_role;
