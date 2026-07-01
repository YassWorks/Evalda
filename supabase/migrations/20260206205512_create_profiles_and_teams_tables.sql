-------------------------------
-- Drops
-------------------------------
-- The app uses PostgREST (REST) exclusively, never the GraphQL API. Drop
-- pg_graphql so no table is discoverable through GraphQL introspection
-- (security advisor lints 0026 / 0027).
DROP EXTENSION IF EXISTS pg_graphql CASCADE;

DROP TABLE IF EXISTS public.team_whitelist;

DROP TABLE IF EXISTS public.profiles;

DROP TABLE IF EXISTS public.datasc_teams;

DROP TABLE IF EXISTS public.mlops_teams;

DROP FUNCTION IF EXISTS public.datasc_increment_submission_count (UUID);

DROP TRIGGER IF EXISTS on_auth_user_created ON auth.users;

DROP FUNCTION IF EXISTS public.handle_new_user ();

DROP FUNCTION IF EXISTS public.handle_updated_at ();

DROP FUNCTION IF EXISTS public.is_admin ();

DROP FUNCTION IF EXISTS public.protect_role_on_update ();

DROP FUNCTION IF EXISTS public.enforce_default_role_on_insert ();

DROP TYPE IF EXISTS public.user_role;

-------------------------------
-- Schemas
-------------------------------
-- Helper functions used inside RLS policies live in a private, non-API-exposed
-- schema so they are not callable via /rest/v1/rpc (security advisor lints
-- 0028 / 0029) while remaining usable in policy expressions.
CREATE SCHEMA IF NOT EXISTS private;

GRANT USAGE ON SCHEMA private TO authenticated, service_role;

-------------------------------
-- Types
-------------------------------
CREATE TYPE public.user_role AS ENUM ('user', 'admin');

-------------------------------
-- Tables
-------------------------------
CREATE TABLE public.datasc_teams (
    id UUID DEFAULT gen_random_uuid() PRIMARY KEY,
    name TEXT NOT NULL,
    submissions_count INTEGER NOT NULL DEFAULT 0,
    best_score DOUBLE PRECISION NOT NULL DEFAULT 0.0,
    github_repo_link TEXT,
    creator_id UUID REFERENCES auth.users(id),
    created_at TIMESTAMP WITH TIME ZONE DEFAULT timezone('utc'::text, now()) NOT NULL,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT timezone('utc'::text, now()) NOT NULL
);

CREATE TABLE public.mlops_teams (
    id UUID DEFAULT gen_random_uuid() PRIMARY KEY,
    name TEXT NOT NULL,
    submissions_count INTEGER NOT NULL DEFAULT 0,
    best_score DOUBLE PRECISION NOT NULL DEFAULT 0.0,
    github_repo_link TEXT,
    creator_id UUID REFERENCES auth.users(id),
    created_at TIMESTAMP WITH TIME ZONE DEFAULT timezone('utc'::text, now()) NOT NULL,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT timezone('utc'::text, now()) NOT NULL
);

CREATE TABLE public.profiles (
    id UUID REFERENCES auth.users(id) ON DELETE CASCADE PRIMARY KEY,
    team_id UUID,
    competition TEXT,
    email TEXT NOT NULL,
    role public.user_role NOT NULL DEFAULT 'user',
    created_at TIMESTAMP WITH TIME ZONE DEFAULT timezone('utc'::text, now()) NOT NULL,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT timezone('utc'::text, now()) NOT NULL
);

CREATE TABLE public.team_whitelist (
    email TEXT PRIMARY KEY,
    team_id UUID,
    competition TEXT NOT NULL,
    is_leader BOOLEAN NOT NULL DEFAULT FALSE
);

-------------------------------
-- Indexes
-------------------------------
CREATE INDEX idx_profiles_team_id ON public.profiles (team_id);

-------------------------------
-- Functions & Triggers
-------------------------------
create or replace function public.datasc_increment_submission_count(team_id uuid)
returns void
language sql
security definer
set search_path = public
as $$
    update public.datasc_teams
    set submissions_count = submissions_count + 1
    where id = team_id;
$$;

--------------------------------------------------------------

CREATE OR REPLACE FUNCTION public.handle_updated_at()
RETURNS TRIGGER
LANGUAGE plpgsql
SET search_path = public, pg_catalog
AS $$
BEGIN
    NEW.updated_at = timezone('utc'::text, now());
    RETURN NEW;
END;
$$;

CREATE TRIGGER handle_updated_at_profiles
    BEFORE UPDATE ON public.profiles
    FOR EACH ROW
    EXECUTE PROCEDURE public.handle_updated_at();

CREATE TRIGGER handle_updated_at_datasc_teams
    BEFORE UPDATE ON public.datasc_teams
    FOR EACH ROW
    EXECUTE PROCEDURE public.handle_updated_at();

CREATE TRIGGER handle_updated_at_mlops_teams
    BEFORE UPDATE ON public.mlops_teams
    FOR EACH ROW
    EXECUTE PROCEDURE public.handle_updated_at();

--------------------------------------------------------------

-- Auto-create profile on user signup (whitelist-gated)
CREATE OR REPLACE FUNCTION public.handle_new_user()
RETURNS TRIGGER
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = public, pg_catalog
AS $$
DECLARE
    _whitelist RECORD;
BEGIN
    -- Look up the new user's email in the whitelist
    SELECT team_id, is_leader, competition
      INTO _whitelist
      FROM public.team_whitelist
     WHERE LOWER(email) = LOWER(NEW.email);

    -- Block registration for non-whitelisted emails
    IF NOT FOUND THEN
        RAISE EXCEPTION 'Registration is restricted to whitelisted participants only.';
    END IF;

    -- Create profile linked to the whitelisted team + competition
    INSERT INTO public.profiles (id, email, team_id, competition)
    VALUES (NEW.id, NEW.email, _whitelist.team_id, _whitelist.competition);

    -- If this user is the team leader, claim the creator_id slot in the
    -- competition's own teams table.
    IF _whitelist.is_leader = TRUE THEN
        IF _whitelist.competition = 'datasc' THEN
            UPDATE public.datasc_teams
               SET creator_id = NEW.id
             WHERE id = _whitelist.team_id;
        ELSIF _whitelist.competition = 'mlops' THEN
            UPDATE public.mlops_teams
               SET creator_id = NEW.id
             WHERE id = _whitelist.team_id;
        END IF;
    END IF;

    RETURN NEW;
END;
$$;

CREATE TRIGGER on_auth_user_created
    AFTER INSERT ON auth.users
    FOR EACH ROW
    EXECUTE PROCEDURE public.handle_new_user();

--------------------------------------------------------------

-- Check if the current user is an admin
CREATE OR REPLACE FUNCTION private.is_admin()
RETURNS BOOLEAN
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = public, pg_catalog
AS $$
BEGIN
    RETURN EXISTS (
        SELECT 1 FROM public.profiles
        WHERE id = auth.uid() AND role = 'admin'
    );
END;
$$;

-- Protect role column: block role changes unless caller is admin or service_role
CREATE OR REPLACE FUNCTION public.protect_role_on_update()
RETURNS TRIGGER
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = public, pg_catalog
AS $$
BEGIN
    -- If role isn't changing, allow the update
    IF NEW.role = OLD.role THEN
        RETURN NEW;
    END IF;

    -- Allow postgres superuser (Supabase dashboard) to change roles
    IF session_user = 'postgres' THEN
        RETURN NEW;
    END IF;

    -- Allow service_role (backend/admin SDK) to change roles
    IF current_setting('role', true) = 'service_role' THEN
        RETURN NEW;
    END IF;

    -- Allow existing admins to change roles
    IF private.is_admin() THEN
        RETURN NEW;
    END IF;

    -- Block everyone else
    RAISE EXCEPTION 'Only admins can change user roles';
END;
$$;

CREATE TRIGGER protect_role_on_update
    BEFORE UPDATE ON public.profiles
    FOR EACH ROW
    EXECUTE FUNCTION public.protect_role_on_update();

--------------------------------------------------------------

-- Defense-in-depth: force role = 'user' for non-service-role inserts
CREATE OR REPLACE FUNCTION public.enforce_default_role_on_insert()
RETURNS TRIGGER
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = public, pg_catalog
AS $$
BEGIN
    -- Allow postgres superuser (Supabase dashboard) to set any role
    IF session_user = 'postgres' THEN
        RETURN NEW;
    END IF;

    -- Allow service_role (backend/admin SDK) to set any role
    IF current_setting('role', true) = 'service_role' THEN
        RETURN NEW;
    END IF;

    -- Force role to 'user' for everyone else
    NEW.role := 'user';
    RETURN NEW;
END;
$$;

CREATE TRIGGER enforce_default_role_on_insert
    BEFORE INSERT ON public.profiles
    FOR EACH ROW
    EXECUTE FUNCTION public.enforce_default_role_on_insert();

-------------------------------
-- RLS
-------------------------------
ALTER TABLE public.profiles ENABLE ROW LEVEL SECURITY;

ALTER TABLE public.datasc_teams ENABLE ROW LEVEL SECURITY;

ALTER TABLE public.mlops_teams ENABLE ROW LEVEL SECURITY;

ALTER TABLE public.team_whitelist ENABLE ROW LEVEL SECURITY;

-- Profiles: Viewable by everyone, editable by owner or team leader
CREATE POLICY "Public profiles are viewable by everyone" ON public.profiles FOR
SELECT USING (
    true
    OR private.is_admin()
);

CREATE POLICY "Users and team leaders can update profiles" ON public.profiles FOR
UPDATE USING (
    (select auth.uid()) = id
    OR private.is_admin()
    OR EXISTS (
        SELECT 1 FROM public.datasc_teams t
        WHERE t.id = profiles.team_id AND t.creator_id = (select auth.uid())
        UNION ALL
        SELECT 1 FROM public.mlops_teams t
        WHERE t.id = profiles.team_id AND t.creator_id = (select auth.uid())
    )
)
WITH
    CHECK (
        private.is_admin()
        OR (
            (select auth.uid()) = id
            AND (
                role = (
                    SELECT p.role
                    FROM public.profiles p
                    WHERE p.id = (select auth.uid())
                )
                OR private.is_admin()
            )
        )
        OR (
            EXISTS (
                SELECT 1 FROM public.datasc_teams t
                WHERE t.id = profiles.team_id AND t.creator_id = (select auth.uid())
                UNION ALL
                SELECT 1 FROM public.mlops_teams t
                WHERE t.id = profiles.team_id AND t.creator_id = (select auth.uid())
            )
            AND (
                role = (
                    SELECT p.role
                    FROM public.profiles p
                    WHERE p.id = profiles.id
                )
                OR private.is_admin()
            )
        )
    );

-- datasc_teams: visible to members, creators, and admins
CREATE POLICY "Team members and creator can view their datasc team" ON public.datasc_teams FOR
SELECT USING (
    private.is_admin()
    OR (select auth.uid()) = creator_id
    OR EXISTS (
        SELECT 1
        FROM public.profiles
        WHERE
            profiles.team_id = datasc_teams.id
            AND profiles.id = (select auth.uid())
    )
);

CREATE POLICY "Team members and creator can update their datasc team" ON public.datasc_teams FOR
UPDATE USING (
    private.is_admin()
    OR (select auth.uid()) = creator_id
    OR EXISTS (
        SELECT 1
        FROM public.profiles
        WHERE
            profiles.team_id = datasc_teams.id
            AND profiles.id = (select auth.uid())
    )
);

-- mlops_teams: visible to members, creators, and admins
CREATE POLICY "Team members and creator can view their mlops team" ON public.mlops_teams FOR
SELECT USING (
    private.is_admin()
    OR (select auth.uid()) = creator_id
    OR EXISTS (
        SELECT 1
        FROM public.profiles
        WHERE
            profiles.team_id = mlops_teams.id
            AND profiles.id = (select auth.uid())
    )
);

CREATE POLICY "Team members and creator can update their mlops team" ON public.mlops_teams FOR
UPDATE USING (
    private.is_admin()
    OR (select auth.uid()) = creator_id
    OR EXISTS (
        SELECT 1
        FROM public.profiles
        WHERE
            profiles.team_id = mlops_teams.id
            AND profiles.id = (select auth.uid())
    )
);

-- Whitelist: service_role full access, authenticated can see own entry
CREATE POLICY "Service role has full access to team_whitelist"
    ON public.team_whitelist
    FOR ALL
    TO service_role
    USING (true)
    WITH CHECK (true);

CREATE POLICY "Users can view their own whitelist entry"
    ON public.team_whitelist
    FOR SELECT
    TO authenticated
    USING (LOWER(email) = LOWER((SELECT auth.email())));

-------------------------------
-- Permissions
-------------------------------

-- Functions
-- is_admin() is referenced by RLS policies, so authenticated must keep EXECUTE;
-- it lives in the private schema so it is not reachable via /rest/v1/rpc.
GRANT EXECUTE ON FUNCTION private.is_admin() TO authenticated, service_role;

-- Trigger-only SECURITY DEFINER functions must not be callable via /rest/v1/rpc
-- (security advisor lints 0028 / 0029). Triggers still fire regardless of the
-- caller's EXECUTE privilege.
REVOKE EXECUTE ON FUNCTION public.handle_new_user () FROM PUBLIC, anon, authenticated;

REVOKE EXECUTE ON FUNCTION public.protect_role_on_update () FROM PUBLIC, anon, authenticated;

REVOKE EXECUTE ON FUNCTION public.enforce_default_role_on_insert () FROM PUBLIC, anon, authenticated;

-- Tables
GRANT SELECT, INSERT, UPDATE, DELETE ON public.profiles TO authenticated;

GRANT SELECT, INSERT, UPDATE, DELETE ON public.profiles TO service_role;

GRANT SELECT ON public.profiles TO anon;

GRANT SELECT, UPDATE ON public.datasc_teams TO authenticated;

GRANT SELECT, INSERT, UPDATE, DELETE ON public.datasc_teams TO service_role;

GRANT SELECT, UPDATE ON public.mlops_teams TO authenticated;

GRANT SELECT, INSERT, UPDATE, DELETE ON public.mlops_teams TO service_role;

GRANT SELECT ON public.team_whitelist TO authenticated;

GRANT SELECT, INSERT, UPDATE, DELETE ON public.team_whitelist TO service_role;
