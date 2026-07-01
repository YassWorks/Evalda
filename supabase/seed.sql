-- Seed the challenge schedule (mlops_challenge_windows): three sequential windows with a
-- 5-minute grace gap between each, so the previous challenge's VMs are torn down and clear
-- the per-account vCPU quota before the next provisioning burst.
--
-- Order: toxic-pie (2h) -> serve-sla (3h) -> scale-out (3h). The `challenge` slug uses
-- UNDERSCORES (matches mlops_settings.challenges + the schedule gate); the instance
-- Challenge tag is hyphenated and normalized on the janitor side.
--
-- Anchored to now() so a `supabase db reset` gives an immediately-usable schedule that
-- starts at reset time. For the real event, edit opens_at/closes_at to the actual clock
-- (this is admin data, not migration data). Idempotent via ON CONFLICT.

-- Drop any stale window (e.g. a previously-seeded placeholder/4th challenge) so re-seeding
-- an existing DB leaves exactly the three catalog challenges.
DELETE FROM public.mlops_challenge_windows
WHERE challenge NOT IN ('toxic_pie', 'serve_sla', 'scale_out');

INSERT INTO public.mlops_challenge_windows (challenge, opens_at, closes_at, sort_order)
VALUES
    -- 1. toxic-pie: [T0, T0+2h]
    ('toxic_pie',
     now(),
     now() + INTERVAL '2 hours',
     1),
    -- 2. serve-sla: [T0+2h05m, T0+5h05m]
    ('serve_sla',
     now() + INTERVAL '2 hours 5 minutes',
     now() + INTERVAL '5 hours 5 minutes',
     2),
    -- 3. scale-out: [T0+5h10m, T0+8h10m]
    ('scale_out',
     now() + INTERVAL '5 hours 10 minutes',
     now() + INTERVAL '8 hours 10 minutes',
     3)
ON CONFLICT (challenge) DO UPDATE SET
    opens_at = EXCLUDED.opens_at,
    closes_at = EXCLUDED.closes_at,
    sort_order = EXCLUDED.sort_order;
