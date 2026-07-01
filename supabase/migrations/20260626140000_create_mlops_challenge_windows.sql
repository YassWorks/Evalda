-------------------------------
-- mlops_challenge_windows: the schedule source of truth
-------------------------------
-- Challenges unlock sequentially behind a clock. One row per challenge gives its
-- [opens_at, closes_at) window; the backend reads this for three things: the launch
-- gate (only the currently-open challenge is launchable), VM expiry (a VM lives until
-- its challenge's closes_at), and the janitor (sweep VMs of a closed challenge).
--
-- Dev convenience: an EMPTY table means "unscheduled" and everything is treated as
-- always-open (mirrors competition_window when start/end are unset). Populate the table
-- to enforce the sequence in prod. Leave a 5-min grace gap between one window's
-- closes_at and the next window's opens_at so teardown of the old challenge's VMs frees
-- the per-account vCPU quota before the next provisioning burst.
CREATE TABLE public.mlops_challenge_windows (
    challenge TEXT PRIMARY KEY,
    opens_at TIMESTAMP WITH TIME ZONE NOT NULL,
    closes_at TIMESTAMP WITH TIME ZONE NOT NULL,
    sort_order INT NOT NULL DEFAULT 0,
    CONSTRAINT closes_after_opens CHECK (closes_at > opens_at)
);

CREATE INDEX idx_mlops_challenge_windows_order ON public.mlops_challenge_windows (sort_order);

-------------------------------
-- RLS
-------------------------------
ALTER TABLE public.mlops_challenge_windows ENABLE ROW LEVEL SECURITY;

-- Anyone authenticated can read the schedule (the frontend renders locked/active/closed
-- cards from it). Only the backend (service_role) / admin writes it.
CREATE POLICY "Authenticated can view the challenge schedule"
ON public.mlops_challenge_windows FOR SELECT TO authenticated USING (true);

-------------------------------
-- Permissions
-------------------------------
GRANT SELECT ON public.mlops_challenge_windows TO authenticated;

GRANT SELECT, INSERT, UPDATE, DELETE ON public.mlops_challenge_windows TO service_role;
