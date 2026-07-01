-- create a secure function to list old submission files
CREATE OR REPLACE FUNCTION public.datasc_get_expired_submissions()
RETURNS TABLE (name TEXT)
LANGUAGE sql
SECURITY DEFINER
SET search_path = public, storage, pg_catalog
AS $$
    SELECT name
    FROM storage.objects
    WHERE bucket_id = 'datasc_submissions'
        AND created_at < (NOW() - INTERVAL '1 hour');
$$;

-- Backend-only: not callable via /rest/v1/rpc (security advisor lints 0028 / 0029).
REVOKE EXECUTE ON FUNCTION public.datasc_get_expired_submissions () FROM PUBLIC, anon, authenticated;

-- Grant access to your backend
GRANT EXECUTE ON FUNCTION public.datasc_get_expired_submissions TO service_role;
