-------------------------------
-- Drops
-------------------------------
DROP FUNCTION IF EXISTS public.mlops_claim_vm_slot (UUID, TEXT, TEXT[], INT);

-------------------------------
-- Atomic VM-slot claim
-------------------------------
-- When a challenge window opens, every team hammers the provision button at once. The
-- old "count active rows per account in Python, then insert" balancer raced under that
-- burst and could over-commit an account past its vCPU quota. This does the whole claim
-- atomically under one advisory lock: replay check -> one-at-a-time check -> pick the
-- least-loaded account with a free slot -> insert the provisioning row stamped with it.
--
-- p_accounts / p_slots_per_account come from the backend env (accounts.discover() +
-- account_vcpu_limit // instance_vcpus), so account config stays in the env while the
-- decision stays atomic in the DB. Returns one row:
--   status: 'ok' | 'already_played' | 'busy' | 'no_capacity'
--   vm_id / account: set only when status = 'ok'.
CREATE OR REPLACE FUNCTION public.mlops_claim_vm_slot(
    p_team_id UUID,
    p_challenge TEXT,
    p_accounts TEXT[],
    p_slots_per_account INT
)
RETURNS TABLE (status TEXT, vm_id UUID, account TEXT)
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = public
AS $$
DECLARE
    v_account TEXT;
    v_id UUID;
BEGIN
    -- serialize all claims; provisioning is low-throughput (a handful of teams), so one
    -- global lock is simpler than per-account locks and removes the count/insert race.
    PERFORM pg_advisory_xact_lock(hashtext('mlops_claim_vm_slot'));

    -- Columns are qualified (mv.*) throughout: the RETURNS TABLE OUT params `status` and
    -- `account` share names with mlops_vms columns, so bare references are ambiguous.

    -- replay: a row existing AT ALL (even terminated) means this challenge was played.
    IF EXISTS (
        SELECT 1 FROM public.mlops_vms mv
        WHERE mv.team_id = p_team_id AND mv.challenge = p_challenge
    ) THEN
        RETURN QUERY SELECT 'already_played'::TEXT, NULL::UUID, NULL::TEXT;
        RETURN;
    END IF;

    -- one challenge at a time: no other active VM for this team.
    IF EXISTS (
        SELECT 1 FROM public.mlops_vms mv
        WHERE mv.team_id = p_team_id AND mv.status IN ('provisioning', 'running')
    ) THEN
        RETURN QUERY SELECT 'busy'::TEXT, NULL::UUID, NULL::TEXT;
        RETURN;
    END IF;

    -- least-loaded account that still has a free slot.
    SELECT a INTO v_account
    FROM unnest(p_accounts) AS a
    LEFT JOIN (
        SELECT mv.account AS acct, COUNT(*) AS n
        FROM public.mlops_vms mv
        WHERE mv.status IN ('provisioning', 'running') AND mv.account = ANY(p_accounts)
        GROUP BY mv.account
    ) c ON c.acct = a
    WHERE COALESCE(c.n, 0) < p_slots_per_account
    ORDER BY COALESCE(c.n, 0) ASC, a ASC
    LIMIT 1;

    IF v_account IS NULL THEN
        RETURN QUERY SELECT 'no_capacity'::TEXT, NULL::UUID, NULL::TEXT;
        RETURN;
    END IF;

    INSERT INTO public.mlops_vms (team_id, challenge, status, account)
    VALUES (p_team_id, p_challenge, 'provisioning', v_account)
    RETURNING id INTO v_id;

    RETURN QUERY SELECT 'ok'::TEXT, v_id, v_account;
END;
$$;

-------------------------------
-- Permissions
-------------------------------
-- SECURITY DEFINER defaults to EXECUTE for PUBLIC (exposes it via /rest/v1/rpc). Revoke
-- and grant only the backend.
REVOKE EXECUTE ON FUNCTION public.mlops_claim_vm_slot (UUID, TEXT, TEXT[], INT) FROM PUBLIC;

REVOKE EXECUTE ON FUNCTION public.mlops_claim_vm_slot (UUID, TEXT, TEXT[], INT) FROM authenticated;

REVOKE EXECUTE ON FUNCTION public.mlops_claim_vm_slot (UUID, TEXT, TEXT[], INT) FROM anon;

GRANT EXECUTE ON FUNCTION public.mlops_claim_vm_slot (UUID, TEXT, TEXT[], INT) TO service_role;
