-------------------------------
-- Drops
-------------------------------
DROP TABLE IF EXISTS public.datasc_submissions;

DROP TABLE IF EXISTS public.mlops_submissions;

DROP TYPE IF EXISTS public.datasc_submission_status;

-------------------------------
-- Types
-------------------------------
CREATE TYPE public.datasc_submission_status AS ENUM ('pending', 'processing', 'accepted', 'rejected');

-------------------------------
-- Tables
-------------------------------
CREATE TABLE public.datasc_submissions (
    id UUID DEFAULT gen_random_uuid() PRIMARY KEY,
    user_id UUID REFERENCES public.profiles(id) ON DELETE CASCADE NOT NULL,
    team_id UUID REFERENCES public.datasc_teams(id) ON DELETE SET NULL,
    s3_key TEXT,
    status public.datasc_submission_status NOT NULL DEFAULT 'pending',
    size DOUBLE PRECISION NOT NULL DEFAULT 0.0,
    latency DOUBLE PRECISION NOT NULL DEFAULT 0.0,
    accuracy DOUBLE PRECISION NOT NULL DEFAULT 0.0,
    final_score DOUBLE PRECISION NOT NULL DEFAULT 0.0,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT timezone('utc'::text, now()) NOT NULL
);

-------------------------------
-- Indexes
-------------------------------
CREATE INDEX idx_datasc_submissions_user_id ON public.datasc_submissions (user_id);

CREATE INDEX idx_datasc_submissions_team_id ON public.datasc_submissions (team_id);

CREATE INDEX idx_datasc_submissions_status ON public.datasc_submissions (status);

CREATE INDEX idx_datasc_submissions_created_at ON public.datasc_submissions (created_at DESC);

-------------------------------
-- RLS
-------------------------------
ALTER TABLE public.datasc_submissions ENABLE ROW LEVEL SECURITY;

-- Team members and admins can view submissions
CREATE POLICY "Team members can view their team submissions" ON public.datasc_submissions FOR
SELECT USING (
        private.is_admin ()
        OR EXISTS (
            SELECT 1
            FROM public.profiles
            WHERE
                profiles.team_id = datasc_submissions.team_id
                AND profiles.id = (
                    select auth.uid ()
                )
        )
    );

-- Users can't update or delete submissions, only view them
-- This will allow us to manage submissions cleanly from the backend.

-------------------------------
-- Permissions
-------------------------------
GRANT SELECT ON public.datasc_submissions TO authenticated;

GRANT SELECT, INSERT, UPDATE, DELETE ON public.datasc_submissions TO service_role;

-------------------------------
-- MLOps submissions
-------------------------------
-- Black-box grading: each submission targets a team's running VM endpoint, which
-- the grader (a sandboxed container) calls. status is free-form TEXT because the
-- grader reports a range of terminal outcomes (graded / unreachable /
-- failed_correctness / ...); the full breakdown lives in `metrics`.
CREATE TABLE public.mlops_submissions (
    id UUID DEFAULT gen_random_uuid() PRIMARY KEY,
    user_id UUID REFERENCES public.profiles(id) ON DELETE CASCADE NOT NULL,
    team_id UUID REFERENCES public.mlops_teams(id) ON DELETE SET NULL,
    challenge TEXT NOT NULL,
    endpoint_url TEXT,                        -- set by provisioning (team VM endpoint)
    status TEXT NOT NULL DEFAULT 'pending',   -- pending | grading | graded | <grader status> | error
    score DOUBLE PRECISION NOT NULL DEFAULT 0.0,
    seed BIGINT,                              -- per-grade seed, logged for dispute replay
    metrics JSONB,                            -- full grader result (correctness, throughput, p99, ...)
    created_at TIMESTAMP WITH TIME ZONE DEFAULT timezone('utc'::text, now()) NOT NULL
);

CREATE INDEX idx_mlops_submissions_user_id ON public.mlops_submissions (user_id);

CREATE INDEX idx_mlops_submissions_team_id ON public.mlops_submissions (team_id);

CREATE INDEX idx_mlops_submissions_challenge ON public.mlops_submissions (challenge);

CREATE INDEX idx_mlops_submissions_status ON public.mlops_submissions (status);

CREATE INDEX idx_mlops_submissions_created_at ON public.mlops_submissions (created_at DESC);

ALTER TABLE public.mlops_submissions ENABLE ROW LEVEL SECURITY;

-- Team members and admins can view submissions; backend (service_role) manages them.
CREATE POLICY "Team members can view their mlops submissions" ON public.mlops_submissions FOR
SELECT USING (
        private.is_admin ()
        OR EXISTS (
            SELECT 1
            FROM public.profiles
            WHERE
                profiles.team_id = mlops_submissions.team_id
                AND profiles.id = (
                    select auth.uid ()
                )
        )
    );

GRANT SELECT ON public.mlops_submissions TO authenticated;

GRANT SELECT, INSERT, UPDATE, DELETE ON public.mlops_submissions TO service_role;
