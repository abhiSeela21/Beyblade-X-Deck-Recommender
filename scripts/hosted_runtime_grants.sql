-- Run as deck_scout_operator in the dedicated app database after Alembic.
BEGIN;

REVOKE ALL ON SCHEMA public FROM PUBLIC;
GRANT USAGE ON SCHEMA public TO deck_scout_runtime;

-- New objects are private until their migration explicitly grants access.
ALTER DEFAULT PRIVILEGES REVOKE ALL ON TABLES FROM PUBLIC;
ALTER DEFAULT PRIVILEGES REVOKE ALL ON SEQUENCES FROM PUBLIC;
ALTER DEFAULT PRIVILEGES REVOKE EXECUTE ON ROUTINES FROM PUBLIC;
ALTER DEFAULT PRIVILEGES REVOKE USAGE ON TYPES FROM PUBLIC;

GRANT SELECT ON TABLE public.parts, public.aliases, public.source_parts,
    public.events, public.combos, public.combo_components, public.observations
    TO deck_scout_runtime;

GRANT SELECT ON public.hosted_projects, public.hosted_owners TO deck_scout_runtime;
GRANT INSERT (id, project_id, uid) ON public.hosted_owners TO deck_scout_runtime;
GRANT UPDATE (inventory_version, inventory_rows) ON public.hosted_owners TO deck_scout_runtime;
GRANT SELECT, INSERT, DELETE ON public.hosted_sessions TO deck_scout_runtime;
GRANT SELECT, DELETE ON public.hosted_signin_approvals TO deck_scout_runtime;
GRANT UPDATE (challenge_hash) ON public.hosted_signin_approvals TO deck_scout_runtime;
GRANT EXECUTE ON FUNCTION public.delete_hosted_account(uuid, text, text) TO deck_scout_runtime;
GRANT SELECT, INSERT, UPDATE, DELETE ON public.hosted_traffic TO deck_scout_runtime;

COMMIT;
