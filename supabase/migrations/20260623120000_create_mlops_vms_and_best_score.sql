-------------------------------
-- Drops
-------------------------------
DROP TABLE IF EXISTS public.mlops_vms;

DROP FUNCTION IF EXISTS public.mlops_update_best_score (UUID);

-------------------------------
-- Tables
-------------------------------
-- One disposable VM per team per challenge. The UNIQUE (team_id, challenge) is the
-- "no regeneration" rule: a row existing AT ALL (even terminated/error) blocks any
-- future launch of that challenge by that team. endpoint_url is copied onto each
-- submission at submit-time; ssh_private_key is service_role-only and handed back to
-- the team for the VM's lifetime.
CREATE TABLE public.mlops_vms (
    id UUID DEFAULT gen_random_uuid() PRIMARY KEY,
    team_id UUID REFERENCES public.mlops_teams(id) ON DELETE CASCADE NOT NULL,
    challenge TEXT NOT NULL,
    instance_id TEXT,
    account TEXT,
    endpoint_url TEXT,
    public_ip TEXT,
    ssh_private_key TEXT,
    status TEXT NOT NULL DEFAULT 'provisioning',  -- provisioning | running | terminated | error
    expires_at TIMESTAMP WITH TIME ZONE,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT timezone('utc'::text, now()) NOT NULL,
    UNIQUE (team_id, challenge)
);

-------------------------------
-- Indexes
-------------------------------
CREATE INDEX idx_mlops_vms_team_status ON public.mlops_vms (team_id, status);

CREATE INDEX idx_mlops_vms_status ON public.mlops_vms (status);

CREATE INDEX idx_mlops_vms_expires_at ON public.mlops_vms (expires_at);

-------------------------------
-- Functions
-------------------------------
-- MLOps team score = sum across challenges of the best score per challenge (each
-- challenge is worth 300-1000 pts). Mirrors datasc_update_best_score, but summed.
-- Excludes in-flight and our-side failures (pending/grading/grader_error/error);
-- their-fault outcomes (unreachable/predict_failed/bad_response/failed_correctness)
-- carry a real score and stay in the MAX.
CREATE OR REPLACE FUNCTION public.mlops_update_best_score(p_team_id UUID)
RETURNS void
LANGUAGE sql
SECURITY DEFINER
SET search_path = public
AS $$
    UPDATE public.mlops_teams
    SET best_score = COALESCE((
        SELECT SUM(mx) FROM (
            SELECT MAX(score) AS mx
            FROM public.mlops_submissions
            WHERE team_id = p_team_id
              AND status NOT IN ('pending', 'grading', 'grader_error', 'error')
            GROUP BY challenge
        ) t
    ), 0.0)
    WHERE id = p_team_id;
$$;

-------------------------------
-- RLS
-------------------------------
ALTER TABLE public.mlops_vms ENABLE ROW LEVEL SECURITY;

-- Team members and admins can view their team's VMs; backend (service_role) manages
-- them. ssh_private_key is never exposed by a broad SELECT — the VM route returns a
-- curated projection.
CREATE POLICY "Team members can view their mlops vms" ON public.mlops_vms FOR
SELECT USING (
        private.is_admin ()
        OR EXISTS (
            SELECT 1
            FROM public.profiles
            WHERE
                profiles.team_id = mlops_vms.team_id
                AND profiles.id = (
                    select auth.uid ()
                )
        )
    );

-------------------------------
-- Permissions
-------------------------------
GRANT SELECT ON public.mlops_vms TO authenticated;

GRANT SELECT, INSERT, UPDATE, DELETE ON public.mlops_vms TO service_role;

-- A SECURITY DEFINER function defaults to EXECUTE for PUBLIC, which exposes it via
-- /rest/v1/rpc to anon/authenticated. Revoke that and grant only the backend.
REVOKE EXECUTE ON FUNCTION public.mlops_update_best_score (UUID) FROM PUBLIC;

REVOKE EXECUTE ON FUNCTION public.mlops_update_best_score (UUID) FROM authenticated;

REVOKE EXECUTE ON FUNCTION public.mlops_update_best_score (UUID) FROM anon;

GRANT EXECUTE ON FUNCTION public.mlops_update_best_score (UUID) TO service_role;
