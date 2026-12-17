-- Make the all-careers shortlist tolerant of catalog snapshots whose skills
-- field is missing or not a JSON array. This is a follow-up migration because
-- an already-applied CREATE OR REPLACE migration is not replayed by Supabase.
BEGIN;

DO $$
DECLARE
    body text;
BEGIN
    SELECT p.prosrc INTO body
    FROM pg_proc p
    WHERE p.oid = to_regprocedure(
        'public.workflow_comparison_create(text,text,text,jsonb,text,boolean)'
    );

    IF body IS NULL THEN
        RAISE EXCEPTION 'workflow_comparison_create is not installed';
    END IF;

    body := replace(body,
        'coalesce(c.data->''skills'',''[]''::jsonb)',
        'CASE WHEN jsonb_typeof(c.data->''skills'')=''array'' THEN c.data->''skills'' ELSE ''[]''::jsonb END');
    body := replace(body,
        'coalesce(cv.data->''skills'',''[]''::jsonb)',
        'CASE WHEN jsonb_typeof(cv.data->''skills'')=''array'' THEN cv.data->''skills'' ELSE ''[]''::jsonb END');

    EXECUTE format($ddl$
        CREATE OR REPLACE FUNCTION public.workflow_comparison_create(
            p_comparison_id text,
            p_user_id text,
            p_cv_revision_id text,
            p_jd_revision_ids jsonb DEFAULT '[]'::jsonb,
            p_reference_id text DEFAULT NULL,
            p_all_careers boolean DEFAULT false
        )
        RETURNS jsonb LANGUAGE plpgsql SECURITY DEFINER
        SET search_path=public,pg_temp AS $body$%s$body$;
    $ddl$, body);
END $$;

NOTIFY pgrst,'reload schema';
COMMIT;
