-- After Matcher001/002 and Workflow006. Additive runtime contract v2.
BEGIN;
ALTER TABLE public.matcher_jd_runs ADD COLUMN failures integer NOT NULL DEFAULT 0;
ALTER TABLE public.matcher_jd_runs ADD COLUMN next_attempt_at timestamptz;
ALTER TABLE public.matcher_jd_runs ADD CONSTRAINT matcher_state
 CHECK(state IN ('PENDING','RUNNING','COMPLETED','FAILED'));
CREATE INDEX matcher_pending_outbox ON public.matcher_jd_outbox(id) WHERE published_at IS NULL;

CREATE FUNCTION public.matcher_cleanup() RETURNS integer LANGUAGE plpgsql SECURITY DEFINER
 SET search_path=public,pg_temp AS $$
DECLARE owner text; removed integer=0; n integer;
BEGIN
 FOR owner IN SELECT DISTINCT r.user_id FROM matcher_jd_runs r JOIN workflows w ON w.id=r.task_id
 WHERE w.deleted_at IS NOT NULL OR EXISTS(SELECT 1 FROM parser_deletions d WHERE d.user_id=r.user_id)
  OR NOT EXISTS(SELECT 1 FROM workflow_jd_inputs i WHERE i.task_id=r.task_id) LOOP
  PERFORM parser_lock_account(owner);
  DELETE FROM matcher_jd_outbox WHERE task_id IN(SELECT r.task_id FROM matcher_jd_runs r JOIN workflows w ON w.id=r.task_id
   WHERE r.user_id=owner AND (w.deleted_at IS NOT NULL OR EXISTS(SELECT 1 FROM parser_deletions d WHERE d.user_id=owner)
    OR NOT EXISTS(SELECT 1 FROM workflow_jd_inputs i WHERE i.task_id=r.task_id)));
  DELETE FROM matcher_jd_runs r USING workflows w WHERE w.id=r.task_id AND r.user_id=owner
   AND (w.deleted_at IS NOT NULL OR EXISTS(SELECT 1 FROM parser_deletions d WHERE d.user_id=owner)
    OR NOT EXISTS(SELECT 1 FROM workflow_jd_inputs i WHERE i.task_id=r.task_id));
  GET DIAGNOSTICS n=ROW_COUNT; removed=removed+n;
 END LOOP;
 RETURN removed;
END $$;
REVOKE ALL ON FUNCTION public.matcher_cleanup() FROM PUBLIC,anon,authenticated;
GRANT EXECUTE ON FUNCTION public.matcher_cleanup() TO service_role;

CREATE OR REPLACE FUNCTION public.matcher_jd_claim(p_task_id text,p_attempt integer,p_token text)
RETURNS jsonb LANGUAGE plpgsql SECURITY DEFINER SET search_path=public,pg_temp AS $$
DECLARE w workflows%ROWTYPE; inputs workflow_jd_inputs%ROWTYPE; r matcher_jd_runs%ROWTYPE;
 cv parser_revisions%ROWTYPE; jd parser_revisions%ROWTYPE; reference matcher_catalog_versions%ROWTYPE;
 input_error text; output jsonb;
BEGIN
 IF p_attempt IS NULL OR p_attempt<0 OR p_token IS NULL OR p_token='' THEN
  RAISE EXCEPTION 'Invalid command' USING ERRCODE='22023'; END IF;
 SELECT * INTO w FROM workflows WHERE id=p_task_id;
 IF NOT FOUND THEN RETURN NULL; END IF;
 PERFORM parser_lock_account(w.user_id);
 SELECT * INTO w FROM workflows WHERE id=p_task_id FOR UPDATE;
 IF w.current_state<>'MATCHING' OR w.retry_count<>p_attempt OR w.deleted_at IS NOT NULL
  OR EXISTS(SELECT 1 FROM parser_deletions WHERE user_id=w.user_id) THEN RETURN NULL; END IF;
 SELECT * INTO inputs FROM workflow_jd_inputs WHERE task_id=p_task_id;
 IF NOT FOUND THEN RETURN NULL; END IF;
 INSERT INTO matcher_jd_runs(task_id,user_id,attempt,state) VALUES(p_task_id,w.user_id,p_attempt,'PENDING')
 ON CONFLICT(task_id) DO NOTHING;
 SELECT * INTO r FROM matcher_jd_runs WHERE task_id=p_task_id FOR UPDATE;
 IF r.attempt=p_attempt AND (r.state IN ('COMPLETED','FAILED') OR r.lease_until>now()
  OR r.next_attempt_at>now()) THEN RETURN NULL; END IF;
 SELECT * INTO cv FROM parser_revisions WHERE id=inputs.cv_revision_id AND user_id=w.user_id AND confirmed;
 IF cv.id IS NULL OR cv.data->>'documentType' IS DISTINCT FROM 'cv'
  OR NOT EXISTS(SELECT 1 FROM cvs WHERE id=cv.cv_id AND user_id=w.user_id AND deleted_at IS NULL) THEN
  input_error='MATCH_INPUT_UNAVAILABLE'; END IF;
 IF inputs.jd_revision_id IS NOT NULL THEN
  SELECT * INTO jd FROM parser_revisions WHERE id=inputs.jd_revision_id AND user_id=w.user_id AND confirmed;
  IF jd.id IS NULL OR jd.data->>'documentType' IS DISTINCT FROM 'jd'
   OR NOT EXISTS(SELECT 1 FROM cvs WHERE id=jd.cv_id AND user_id=w.user_id AND deleted_at IS NULL) THEN
   input_error='MATCH_INPUT_UNAVAILABLE'; END IF;
  output=jsonb_build_object('cv',cv.data,'jd',jd.data,'mode','specific_jd');
 ELSE
  SELECT * INTO reference FROM matcher_catalog_versions WHERE id=inputs.reference_id AND review_status='approved';
  IF reference.id IS NULL THEN input_error='MATCH_REFERENCE_UNAVAILABLE'; END IF;
  output=jsonb_build_object('cv',cv.data,'jd',reference.data,'mode','career_reference',
   'reference',jsonb_build_object('id',reference.id,'careerId',reference.career_id,'version',reference.version,
       'sourceKind',reference.source_kind,'sourceUri',reference.source_uri,'title',reference.title));
 END IF;
 IF EXISTS(SELECT 1 FROM parser_revisions WHERE parent_id IN(inputs.cv_revision_id,inputs.jd_revision_id)) THEN
  input_error='INPUT_SUPERSEDED'; END IF;
 IF r.attempt=p_attempt AND r.state='RUNNING' AND r.lease_until<=now() THEN
  UPDATE matcher_jd_runs SET failures=failures+1 WHERE task_id=p_task_id;
  r.failures=r.failures+1;
 END IF;
 IF r.attempt=p_attempt AND r.failures>=3 THEN input_error='MATCH_RETRY_EXHAUSTED'; END IF;
 UPDATE matcher_jd_runs SET attempt=p_attempt,state=CASE WHEN input_error IS NULL THEN 'RUNNING' ELSE 'FAILED' END,
  failures=CASE WHEN attempt=p_attempt THEN failures ELSE 0 END,
  lease_token=CASE WHEN input_error IS NULL THEN p_token END,
  lease_until=CASE WHEN input_error IS NULL THEN now()+interval '120 seconds' END,
  next_attempt_at=NULL,result=NULL,error_code=input_error,updated_at=now() WHERE task_id=p_task_id;
 IF input_error IS NOT NULL THEN
  INSERT INTO matcher_jd_outbox(task_id,attempt,routing_key,payload) VALUES(p_task_id,p_attempt,'matching.failed',
   jsonb_build_object('taskId',p_task_id,'attempt',p_attempt,'reason',input_error,'permanent',true)) ON CONFLICT DO NOTHING;
  RETURN NULL;
 END IF;
 RETURN output;
END $$;

CREATE OR REPLACE FUNCTION public.matcher_jd_release(p_task_id text,p_token text)
RETURNS boolean LANGUAGE plpgsql SECURITY DEFINER SET search_path=public,pg_temp AS $$
DECLARE r matcher_jd_runs%ROWTYPE;
BEGIN
 UPDATE matcher_jd_runs SET lease_token=NULL,lease_until=NULL,state='PENDING',failures=failures+1,
  next_attempt_at=now()+interval '5 seconds',updated_at=now()
 WHERE task_id=p_task_id AND lease_token=p_token AND state='RUNNING' RETURNING * INTO r;
 RETURN r.task_id IS NOT NULL;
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
 IF r.task_id IS NULL OR inputs.task_id IS NULL OR r.lease_token IS DISTINCT FROM p_token OR r.state<>'RUNNING'
  OR r.lease_until<=now() OR w.deleted_at IS NOT NULL OR w.current_state<>'MATCHING' OR w.retry_count<>r.attempt
  OR EXISTS(SELECT 1 FROM parser_deletions WHERE user_id=w.user_id) THEN RETURN false; END IF;
 IF EXISTS(SELECT 1 FROM parser_revisions WHERE parent_id IN(inputs.cv_revision_id,inputs.jd_revision_id)) THEN
  p_error='INPUT_SUPERSEDED'; p_result=NULL; END IF;
 IF EXISTS(SELECT 1 FROM parser_revisions pr JOIN cvs c ON c.id=pr.cv_id
   WHERE pr.id IN(inputs.cv_revision_id,inputs.jd_revision_id) AND c.deleted_at IS NOT NULL)
  OR (inputs.reference_id IS NOT NULL AND NOT EXISTS(SELECT 1 FROM matcher_catalog_versions
      WHERE id=inputs.reference_id AND review_status='approved')) THEN
  p_error='MATCH_INPUT_UNAVAILABLE'; p_result=NULL; END IF;
 IF p_error IS NULL AND (p_result IS NULL OR jsonb_typeof(p_result->'requirements') IS DISTINCT FROM 'array'
    OR jsonb_typeof(p_result->'score') IS DISTINCT FROM 'number') THEN
  RAISE EXCEPTION 'Invalid result' USING ERRCODE='22023'; END IF;
 UPDATE matcher_jd_runs SET state=CASE WHEN p_error IS NULL THEN 'COMPLETED' ELSE 'FAILED' END,
  result=CASE WHEN p_error IS NULL THEN p_result END,error_code=p_error,lease_token=NULL,lease_until=NULL,
  next_attempt_at=NULL,updated_at=now() WHERE task_id=p_task_id;
 INSERT INTO matcher_jd_outbox(task_id,attempt,routing_key,payload) VALUES(p_task_id,r.attempt,
  CASE WHEN p_error IS NULL THEN 'matching.completed' ELSE 'matching.failed' END,
  jsonb_build_object('taskId',p_task_id,'attempt',r.attempt,'recommendations','[]'::jsonb,
   'gaps','[]'::jsonb,'reason',p_error,'permanent',p_error IS NOT NULL,'resultId',p_task_id)) ON CONFLICT DO NOTHING;
 RETURN true;
END $$;

CREATE OR REPLACE FUNCTION public.matcher_jd_pending()
RETURNS jsonb LANGUAGE sql SECURITY DEFINER SET search_path=public,pg_temp AS $$
 SELECT coalesce(jsonb_agg(jsonb_build_object('taskId',q.id,'attempt',q.retry_count)),'[]') FROM (
  SELECT w.id,w.retry_count FROM workflows w JOIN workflow_jd_inputs i ON i.task_id=w.id
  LEFT JOIN matcher_jd_runs r ON r.task_id=w.id WHERE w.current_state='MATCHING' AND w.deleted_at IS NULL
  AND NOT EXISTS(SELECT 1 FROM parser_deletions WHERE user_id=w.user_id)
  AND (r.task_id IS NULL OR r.attempt<>w.retry_count OR (r.state NOT IN ('COMPLETED','FAILED')
   AND (r.lease_until IS NULL OR r.lease_until<=now()) AND (r.next_attempt_at IS NULL OR r.next_attempt_at<=now())))
  ORDER BY w.started_at LIMIT 10) q;
$$;

CREATE OR REPLACE FUNCTION public.matcher_jd_read(p_task_id text,p_user_id text)
RETURNS jsonb LANGUAGE plpgsql SECURITY DEFINER SET search_path=public,pg_temp AS $$
DECLARE w workflows%ROWTYPE; r matcher_jd_runs%ROWTYPE; inputs workflow_jd_inputs%ROWTYPE;
BEGIN
 SELECT * INTO w FROM workflows WHERE id=p_task_id AND user_id=p_user_id AND deleted_at IS NULL;
 SELECT * INTO inputs FROM workflow_jd_inputs WHERE task_id=p_task_id;
 IF w.id IS NULL OR inputs.task_id IS NULL OR EXISTS(SELECT 1 FROM parser_deletions WHERE user_id=p_user_id)
  OR EXISTS(SELECT 1 FROM parser_revisions pr JOIN cvs c ON c.id=pr.cv_id
    WHERE pr.id IN(inputs.cv_revision_id,inputs.jd_revision_id) AND c.deleted_at IS NOT NULL) THEN
  RAISE EXCEPTION 'Match not found' USING ERRCODE='P0002'; END IF;
 SELECT * INTO r FROM matcher_jd_runs WHERE task_id=p_task_id;
 RETURN jsonb_build_object('taskId',p_task_id,'state',CASE WHEN w.current_state IN ('CANCELLED','FAILED')
  THEN w.current_state ELSE coalesce(r.state,'PENDING') END,
  'result',CASE WHEN r.attempt=w.retry_count THEN r.result END,'errorCode',r.error_code,
  'mode',CASE WHEN inputs.jd_revision_id IS NULL THEN 'career_reference' ELSE 'specific_jd' END,
  'cvRevisionId',inputs.cv_revision_id,'jdRevisionId',inputs.jd_revision_id,'referenceId',inputs.reference_id,
  'superseded',EXISTS(SELECT 1 FROM parser_revisions WHERE parent_id IN(inputs.cv_revision_id,inputs.jd_revision_id)));
END $$;

CREATE OR REPLACE FUNCTION public.matcher_jd_health()
RETURNS jsonb LANGUAGE plpgsql SECURITY DEFINER SET search_path=public,pg_temp AS $$
BEGIN PERFORM failures FROM matcher_jd_runs LIMIT 0; PERFORM reference_id FROM workflow_jd_inputs LIMIT 0;
 PERFORM 1 FROM matcher_catalog_versions LIMIT 0;
 RETURN '{"status":"ready","contractVersion":2}'::jsonb; END $$;
NOTIFY pgrst,'reload schema';
COMMIT;
