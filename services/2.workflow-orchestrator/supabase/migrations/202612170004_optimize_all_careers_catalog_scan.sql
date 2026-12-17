-- Optimize all-careers shortlist construction.
-- Apply after 202612170003_fix_all_careers_json_type.sql.
-- The approved catalog and CV skill JSON are prepared once per RPC call.
BEGIN;

DO $$
DECLARE
    body text;
    start_pos integer;
    end_pos integer;
    replacement text := $patch$
    IF p_all_careers THEN
        WITH approved AS MATERIALIZED (
            SELECT DISTINCT ON (career_id) id,title,data
            FROM matcher_catalog_versions
            WHERE review_status='approved'
            ORDER BY career_id,version DESC
        ),
        cv_skills AS (
            SELECT CASE
                WHEN jsonb_typeof((cv.data->'skills')::jsonb)='array'
                    THEN (cv.data->'skills')::jsonb
                ELSE '[]'::jsonb
            END AS skills
        ),
        shortlist AS (
            SELECT c.id,c.title,
                (SELECT count(*)
                 FROM jsonb_array_elements_text(
                    CASE
                        WHEN jsonb_typeof((c.data->'skills')::jsonb)='array'
                            THEN (c.data->'skills')::jsonb
                        ELSE '[]'::jsonb
                    END
                 ) required
                 WHERE EXISTS (
                    SELECT 1
                    FROM cv_skills,
                         jsonb_array_elements_text(cv_skills.skills) candidate
                    WHERE lower(candidate)=lower(required)
                 )) AS overlap
            FROM approved c
            ORDER BY overlap DESC,c.title,c.id
            LIMIT 15
        )
        SELECT
            (SELECT count(*) FROM approved),
            coalesce(
                (SELECT jsonb_agg(id ORDER BY overlap DESC,title) FROM shortlist),
                '[]'::jsonb
            )
        INTO total,targets;
        IF total=0 THEN
            RAISE EXCEPTION 'Career catalog is empty' USING ERRCODE='P0002';
        END IF;
        selected := jsonb_array_length(targets);
        mode_name := 'all_careers';
    ELSIF p_reference_id IS NOT NULL THEN
$patch$;
BEGIN
    SELECT p.prosrc INTO body
    FROM pg_proc p
    WHERE p.oid = to_regprocedure(
        'public.workflow_comparison_create(text,text,text,jsonb,text,boolean)'
    );

    IF body IS NULL THEN
        RAISE EXCEPTION 'workflow_comparison_create is not installed';
    END IF;

    start_pos := position('    IF p_all_careers THEN' IN body);
    end_pos := position('    ELSIF p_reference_id IS NOT NULL THEN' IN body);
    IF start_pos = 0 OR end_pos <= start_pos THEN
        RAISE EXCEPTION 'Could not locate all-careers branch';
    END IF;

    body := substr(body,1,start_pos-1)
        || replacement
        || substr(body,end_pos + length('    ELSIF p_reference_id IS NOT NULL THEN'));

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
