-- Fix all-careers comparison for deployments where parser/catalog data columns
-- are JSON rather than JSONB. Keep the existing function logic and cast only
-- the skills values before using JSONB functions.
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

    body := replace(
        body,
        'jsonb_typeof(c.data->''skills'')',
        'jsonb_typeof((c.data->''skills'')::jsonb)'
    );
    body := replace(
        body,
        'THEN c.data->''skills'' ELSE',
        'THEN (c.data->''skills'')::jsonb ELSE'
    );
    body := replace(
        body,
        'jsonb_typeof(cv.data->''skills'')',
        'jsonb_typeof((cv.data->''skills'')::jsonb)'
    );
    body := replace(
        body,
        'THEN cv.data->''skills'' ELSE',
        'THEN (cv.data->''skills'')::jsonb ELSE'
    );

    IF position('jsonb_typeof((c.data->''skills'')::jsonb)' IN body) = 0
        OR position('jsonb_typeof((cv.data->''skills'')::jsonb)' IN body) = 0 THEN
        RAISE EXCEPTION 'Could not patch skills JSON expressions';
    END IF;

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
