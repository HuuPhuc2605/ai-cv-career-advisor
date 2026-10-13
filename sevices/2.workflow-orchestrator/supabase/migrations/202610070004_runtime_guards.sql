-- Apply AFTER Workflow001/002/003. Readiness and write gates verify atomic outbox triggers.
BEGIN;
CREATE OR REPLACE FUNCTION public.workflow_runtime_health()
RETURNS jsonb LANGUAGE plpgsql SECURITY INVOKER SET search_path='' AS $health$
BEGIN
 IF to_regclass('public.workflow_outbox') IS NULL OR
    to_regprocedure('public.workflow_create(text,text,text)') IS NULL OR
    to_regprocedure('public.workflow_transition(text,text,text,text,text,jsonb)') IS NULL OR
    NOT EXISTS(SELECT 1 FROM pg_catalog.pg_trigger
     WHERE tgrelid=to_regclass('public.workflows') AND tgname='workflow_runtime_before' AND tgenabled<>'D') OR
    NOT EXISTS(SELECT 1 FROM pg_catalog.pg_trigger
     WHERE tgrelid=to_regclass('public.workflows') AND tgname='workflow_runtime_after' AND tgenabled<>'D') THEN
  RAISE EXCEPTION 'Workflow runtime migration incomplete' USING ERRCODE='55000';
 END IF;
 PERFORM id,event_key,routing_key,payload,published_at FROM public.workflow_outbox LIMIT 0;
 RETURN '{"status":"ready","contractVersion":2}'::jsonb;
END $health$;
REVOKE ALL ON FUNCTION public.workflow_runtime_health() FROM PUBLIC,anon,authenticated;
GRANT EXECUTE ON FUNCTION public.workflow_runtime_health() TO service_role;

CREATE OR REPLACE FUNCTION public.workflow_create(p_task_id text, p_user_id text, p_cv_id text)
RETURNS public.workflows
LANGUAGE plpgsql SECURITY INVOKER SET search_path = ''
AS $$
DECLARE result public.workflows;
BEGIN
    PERFORM public.workflow_runtime_health();
    INSERT INTO public.workflows(id, user_id, cv_id)
    VALUES(p_task_id, p_user_id, p_cv_id) RETURNING * INTO result;
    INSERT INTO public.workflow_histories(task_id, to_state, event, triggered_by)
    VALUES(p_task_id, 'PENDING', 'INIT', p_user_id);
    RETURN result;
END;
$$;

CREATE OR REPLACE FUNCTION public.workflow_transition(
    p_task_id text, p_expected_state text, p_state text, p_status text,
    p_error_code text, p_history jsonb)
RETURNS public.workflows
LANGUAGE plpgsql SECURITY INVOKER SET search_path = ''
AS $$
DECLARE result public.workflows; item jsonb; current_step text; target text; event_code text;
BEGIN
    PERFORM public.workflow_runtime_health();
    SELECT * INTO result FROM public.workflows
    WHERE id = p_task_id AND deleted_at IS NULL FOR UPDATE;
    IF NOT FOUND OR result.current_state <> p_expected_state THEN
        RAISE EXCEPTION 'Concurrent or invalid workflow state' USING ERRCODE = '23505';
    END IF;
    IF jsonb_typeof(p_history) IS DISTINCT FROM 'array' OR jsonb_array_length(p_history) < 1 THEN
        RAISE EXCEPTION 'Transition history required' USING ERRCODE = '23514';
    END IF;
    current_step := result.current_state;
    FOR item IN SELECT value FROM jsonb_array_elements(p_history) LOOP
        target := item->>'to_state'; event_code := item->>'event';
        IF item->>'from_state' IS DISTINCT FROM current_step OR NOT COALESCE(
            (current_step='PENDING' AND event_code='START' AND target='PARSING') OR
            (current_step='PARSING' AND event_code='PARSE_SUCCESS' AND target='MATCHING') OR
            (current_step='PARSING' AND event_code='PARSE_FAILED' AND target='RETRYING') OR
            (current_step='MATCHING' AND event_code='MATCH_SUCCESS' AND target='ANALYZING_GAP') OR
            (current_step='MATCHING' AND event_code='MATCH_FAILED' AND target='RETRYING') OR
            (current_step='ANALYZING_GAP' AND event_code='GAP_SUCCESS' AND target='COMPLETED') OR
            (current_step='ANALYZING_GAP' AND event_code='GAP_FAILED' AND target='RETRYING') OR
            (current_step='RETRYING' AND event_code='RETRY' AND target='PARSING') OR
            (current_step='RETRYING' AND event_code='FAIL' AND target='FAILED') OR
            (current_step='FAILED' AND event_code='FORCE_RETRY' AND target='PARSING') OR
            (current_step IN ('PENDING','PARSING','MATCHING','ANALYZING_GAP','RETRYING')
                AND event_code='CANCEL' AND target='CANCELLED'), FALSE) THEN
            RAISE EXCEPTION 'Invalid transition' USING ERRCODE = '23514';
        END IF;
        INSERT INTO public.workflow_histories(task_id, from_state, to_state, event, triggered_by, error_code)
        VALUES(p_task_id, current_step, target, event_code, item->>'triggered_by', item->>'error_code');
        current_step := target;
    END LOOP;
    IF current_step IS DISTINCT FROM p_state OR p_status IS DISTINCT FROM (CASE
        WHEN p_state='PENDING' THEN 'QUEUED'
        WHEN p_state='COMPLETED' THEN 'DONE'
        WHEN p_state='FAILED' THEN 'FAILED'
        WHEN p_state='CANCELLED' THEN 'CANCELLED'
        ELSE 'PROCESSING' END) THEN
        RAISE EXCEPTION 'State/status mismatch' USING ERRCODE = '23514';
    END IF;
    UPDATE public.workflows SET current_state=p_state, status=p_status, last_error_code=p_error_code,
        completed_at=CASE WHEN p_state IN ('COMPLETED','FAILED','CANCELLED') THEN now() ELSE NULL END
    WHERE id=p_task_id RETURNING * INTO result;
    RETURN result;
END;
$$;

REVOKE ALL ON FUNCTION public.workflow_create(text,text,text) FROM PUBLIC, anon, authenticated;
REVOKE ALL ON FUNCTION public.workflow_transition(text,text,text,text,text,jsonb) FROM PUBLIC, anon, authenticated;
GRANT EXECUTE ON FUNCTION public.workflow_create(text,text,text) TO service_role;
GRANT EXECUTE ON FUNCTION public.workflow_transition(text,text,text,text,text,jsonb) TO service_role;
NOTIFY pgrst, 'reload schema';
COMMIT;
