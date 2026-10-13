-- Apply after Workflow005. Matcher owns results/leases/outbox, never workflow state.
BEGIN;
CREATE TABLE public.matcher_jd_runs(
 task_id text PRIMARY KEY REFERENCES public.workflows(id) ON DELETE CASCADE,
 user_id text NOT NULL, attempt integer NOT NULL, state text NOT NULL,
 lease_token text, lease_until timestamptz, result jsonb, error_code text,
 created_at timestamptz NOT NULL DEFAULT now(), updated_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE public.matcher_jd_outbox(
 id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
 task_id text NOT NULL REFERENCES public.workflows(id) ON DELETE CASCADE,
 attempt integer NOT NULL, routing_key text NOT NULL, payload jsonb NOT NULL,
 published_at timestamptz, UNIQUE(task_id,attempt)
);
ALTER TABLE public.matcher_jd_runs ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.matcher_jd_outbox ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON public.matcher_jd_runs,public.matcher_jd_outbox FROM PUBLIC,anon,authenticated;
GRANT ALL ON public.matcher_jd_runs,public.matcher_jd_outbox TO service_role;
GRANT USAGE,SELECT ON SEQUENCE public.matcher_jd_outbox_id_seq TO service_role;

CREATE OR REPLACE FUNCTION public.matcher_jd_claim(p_task_id text,p_attempt integer,p_token text)
RETURNS jsonb LANGUAGE plpgsql SECURITY DEFINER SET search_path=public,pg_temp AS $$
DECLARE w workflows%ROWTYPE; inputs workflow_jd_inputs%ROWTYPE; r matcher_jd_runs%ROWTYPE;
 cv parser_revisions%ROWTYPE; jd parser_revisions%ROWTYPE;
BEGIN
 SELECT * INTO w FROM workflows WHERE id=p_task_id;
 IF NOT FOUND THEN RETURN NULL; END IF;
 PERFORM parser_lock_account(w.user_id);
 SELECT * INTO w FROM workflows WHERE id=p_task_id FOR UPDATE;
 IF w.current_state<>'MATCHING' OR w.retry_count<>p_attempt OR w.deleted_at IS NOT NULL
  OR EXISTS(SELECT 1 FROM parser_deletions WHERE user_id=w.user_id) THEN RETURN NULL; END IF;
 SELECT * INTO inputs FROM workflow_jd_inputs WHERE task_id=p_task_id;
 IF NOT FOUND THEN RETURN NULL; END IF;
 SELECT * INTO cv FROM parser_revisions WHERE id=inputs.cv_revision_id AND user_id=w.user_id AND confirmed;
 SELECT * INTO jd FROM parser_revisions WHERE id=inputs.jd_revision_id AND user_id=w.user_id AND confirmed;
 IF cv.id IS NULL OR jd.id IS NULL OR EXISTS(SELECT 1 FROM parser_revisions WHERE parent_id IN (cv.id,jd.id))
  THEN RAISE EXCEPTION 'Revision unavailable' USING ERRCODE='23505'; END IF;
 INSERT INTO matcher_jd_runs(task_id,user_id,attempt,state) VALUES(p_task_id,w.user_id,p_attempt,'PENDING')
 ON CONFLICT(task_id) DO NOTHING;
 SELECT * INTO r FROM matcher_jd_runs WHERE task_id=p_task_id FOR UPDATE;
 IF r.attempt=p_attempt AND (r.state IN ('COMPLETED','FAILED') OR r.lease_until>now()) THEN RETURN NULL; END IF;
 UPDATE matcher_jd_runs SET attempt=p_attempt,state='RUNNING',lease_token=p_token,
  lease_until=now()+interval '120 seconds',result=NULL,error_code=NULL,updated_at=now() WHERE task_id=p_task_id;
 RETURN jsonb_build_object('cv',cv.data,'jd',jd.data);
END $$;

CREATE OR REPLACE FUNCTION public.matcher_jd_finish(p_task_id text,p_token text,p_result jsonb,p_error text)
RETURNS boolean LANGUAGE plpgsql SECURITY DEFINER SET search_path=public,pg_temp AS $$
DECLARE r matcher_jd_runs%ROWTYPE; w workflows%ROWTYPE; inputs workflow_jd_inputs%ROWTYPE;
BEGIN
 SELECT * INTO w FROM workflows WHERE id=p_task_id;
 IF NOT FOUND THEN RETURN false; END IF;
 PERFORM parser_lock_account(w.user_id);
 SELECT * INTO w FROM workflows WHERE id=p_task_id FOR UPDATE;
 SELECT * INTO r FROM matcher_jd_runs WHERE task_id=p_task_id FOR UPDATE;
 SELECT * INTO inputs FROM workflow_jd_inputs WHERE task_id=p_task_id;
 IF r.lease_token IS DISTINCT FROM p_token OR r.state<>'RUNNING' OR r.lease_until<now()
  OR w.deleted_at IS NOT NULL OR w.current_state<>'MATCHING' OR w.retry_count<>r.attempt
  OR EXISTS(SELECT 1 FROM parser_deletions WHERE user_id=w.user_id) THEN RETURN false; END IF;
 IF EXISTS(SELECT 1 FROM parser_revisions WHERE parent_id IN(inputs.cv_revision_id,inputs.jd_revision_id)) THEN
  p_error='INPUT_SUPERSEDED'; p_result=NULL; END IF;
 IF p_error IS NULL AND (p_result IS NULL OR jsonb_typeof(p_result->'requirements')<>'array') THEN
  RAISE EXCEPTION 'Invalid result' USING ERRCODE='22023'; END IF;
 UPDATE matcher_jd_runs SET state=CASE WHEN p_error IS NULL THEN 'COMPLETED' ELSE 'FAILED' END,
  result=p_result,error_code=p_error,lease_token=NULL,lease_until=NULL,updated_at=now() WHERE task_id=p_task_id;
 INSERT INTO matcher_jd_outbox(task_id,attempt,routing_key,payload) VALUES(p_task_id,r.attempt,
  CASE WHEN p_error IS NULL THEN 'matching.completed' ELSE 'matching.failed' END,
  jsonb_build_object('taskId',p_task_id,'attempt',r.attempt,'recommendations','[]'::jsonb,
   'gaps','[]'::jsonb,'reason',p_error,'resultId',p_task_id)) ON CONFLICT DO NOTHING;
 RETURN true;
END $$;

CREATE OR REPLACE FUNCTION public.matcher_jd_release(p_task_id text,p_token text)
RETURNS boolean LANGUAGE sql SECURITY DEFINER SET search_path=public,pg_temp AS $$
 UPDATE matcher_jd_runs SET lease_token=NULL,lease_until=NULL,state='PENDING'
 WHERE task_id=p_task_id AND lease_token=p_token RETURNING true;
$$;
CREATE OR REPLACE FUNCTION public.matcher_jd_pending()
RETURNS jsonb LANGUAGE sql SECURITY DEFINER SET search_path=public,pg_temp AS $$
 SELECT coalesce(jsonb_agg(jsonb_build_object('taskId',q.id,'attempt',q.retry_count)),'[]') FROM (
  SELECT w.id,w.retry_count FROM workflows w JOIN workflow_jd_inputs i ON i.task_id=w.id
  LEFT JOIN matcher_jd_runs r ON r.task_id=w.id WHERE w.current_state='MATCHING' AND w.deleted_at IS NULL
  AND NOT EXISTS(SELECT 1 FROM parser_deletions WHERE user_id=w.user_id)
  AND (r.task_id IS NULL OR r.attempt<>w.retry_count OR (r.state NOT IN ('COMPLETED','FAILED')
   AND (r.lease_until IS NULL OR r.lease_until<now()))) ORDER BY w.started_at LIMIT 10) q;
$$;
CREATE OR REPLACE FUNCTION public.matcher_jd_read(p_task_id text,p_user_id text)
RETURNS jsonb LANGUAGE plpgsql SECURITY DEFINER SET search_path=public,pg_temp AS $$
DECLARE w workflows%ROWTYPE; r matcher_jd_runs%ROWTYPE; inputs workflow_jd_inputs%ROWTYPE;
BEGIN
 SELECT * INTO w FROM workflows WHERE id=p_task_id AND user_id=p_user_id AND deleted_at IS NULL;
 SELECT * INTO inputs FROM workflow_jd_inputs WHERE task_id=p_task_id;
 IF w.id IS NULL OR inputs.task_id IS NULL OR EXISTS(SELECT 1 FROM parser_deletions WHERE user_id=p_user_id)
  THEN RAISE EXCEPTION 'Match not found' USING ERRCODE='P0002'; END IF;
 SELECT * INTO r FROM matcher_jd_runs WHERE task_id=p_task_id;
 RETURN jsonb_build_object('taskId',p_task_id,'state',CASE WHEN w.current_state IN ('CANCELLED','FAILED')
  THEN w.current_state ELSE coalesce(r.state,'PENDING') END,'result',r.result,'errorCode',r.error_code,
  'cvRevisionId',inputs.cv_revision_id,'jdRevisionId',inputs.jd_revision_id,
  'superseded',EXISTS(SELECT 1 FROM parser_revisions WHERE parent_id IN(inputs.cv_revision_id,inputs.jd_revision_id)));
END $$;
CREATE OR REPLACE FUNCTION public.matcher_jd_health()
RETURNS jsonb LANGUAGE plpgsql SECURITY DEFINER SET search_path=public,pg_temp AS $$
BEGIN PERFORM 1 FROM matcher_jd_runs LIMIT 0; PERFORM 1 FROM workflow_jd_inputs LIMIT 0;
 RETURN '{"status":"ready","contractVersion":1}'::jsonb; END $$;
DO $$ DECLARE f record; BEGIN
 FOR f IN SELECT oid::regprocedure AS signature FROM pg_proc WHERE pronamespace='public'::regnamespace
 AND proname IN ('matcher_jd_claim','matcher_jd_finish','matcher_jd_release','matcher_jd_pending','matcher_jd_read','matcher_jd_health') LOOP
 EXECUTE format('REVOKE ALL ON FUNCTION %s FROM PUBLIC,anon,authenticated',f.signature);
 EXECUTE format('GRANT EXECUTE ON FUNCTION %s TO service_role',f.signature);
 END LOOP;
END $$;
NOTIFY pgrst,'reload schema';
COMMIT;
