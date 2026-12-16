-- Serialize retries of the same comparison request before the existing
-- idempotent RPC checks the parent row. Without this lock, two browser
-- submissions can both observe no parent and race on the same child rows.
BEGIN;

CREATE OR REPLACE FUNCTION public.workflow_comparison_create_serialized(
    p_comparison_id text,
    p_user_id text,
    p_cv_revision_id text,
    p_jd_revision_ids jsonb DEFAULT '[]'::jsonb,
    p_reference_id text DEFAULT NULL,
    p_all_careers boolean DEFAULT false
)
RETURNS jsonb LANGUAGE plpgsql SECURITY DEFINER SET search_path=public,pg_temp AS $$
BEGIN
    PERFORM pg_advisory_xact_lock(hashtextextended(coalesce(p_comparison_id, ''), 0));
    RETURN public.workflow_comparison_create(
        p_comparison_id,
        p_user_id,
        p_cv_revision_id,
        p_jd_revision_ids,
        p_reference_id,
        p_all_careers
    );
END $$;

REVOKE ALL ON FUNCTION public.workflow_comparison_create_serialized(text,text,text,jsonb,text,boolean)
    FROM PUBLIC,anon,authenticated;
GRANT EXECUTE ON FUNCTION public.workflow_comparison_create_serialized(text,text,text,jsonb,text,boolean)
    TO service_role;
NOTIFY pgrst,'reload schema';
COMMIT;
