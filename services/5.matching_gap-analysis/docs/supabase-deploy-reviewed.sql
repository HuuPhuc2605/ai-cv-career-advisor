-- REVIEW BEFORE RUNNING. New Matcher deployment only; upstream Parser001-004/Workflow001-004 required.
-- Each source migration retains its own transaction. Do not rerun completed sections.

-- Source: services/4.document_parser-service/migrations/202610120006_document_roles.sql

-- Additive. Apply after Parser004. Review before executing on the shared project.
BEGIN;
ALTER TABLE public.cvs ADD COLUMN IF NOT EXISTS document_type text NOT NULL DEFAULT 'cv'
 CHECK(document_type IN ('cv','jd'));
CREATE OR REPLACE FUNCTION public.parser_register_document(
 p_cv_id text,p_user_id text,p_file_url text,p_file_type text,p_file_hash text,p_document_type text)
RETURNS jsonb LANGUAGE plpgsql SECURITY DEFINER SET search_path=public,pg_temp AS $$
DECLARE result jsonb; existing_kind text;
BEGIN
 IF p_document_type NOT IN ('cv','jd') OR p_document_type IS NULL THEN
  RAISE EXCEPTION 'Invalid role' USING ERRCODE='22023'; END IF;
 PERFORM parser_lock_account(p_user_id);
 SELECT document_type INTO existing_kind FROM cvs WHERE user_id=p_user_id
  AND (id=p_cv_id OR file_hash=p_file_hash) AND deleted_at IS NULL LIMIT 1;
 IF existing_kind IS NOT NULL AND existing_kind<>p_document_type THEN
  RAISE EXCEPTION 'Document role conflict' USING ERRCODE='23505'; END IF;
 result=parser_register_upload(p_cv_id,p_user_id,p_file_url,p_file_type,p_file_hash);
 UPDATE cvs SET document_type=p_document_type WHERE id=result->>'id';
 RETURN result||jsonb_build_object('document_type',p_document_type);
END $$;
REVOKE ALL ON FUNCTION public.parser_register_document(text,text,text,text,text,text) FROM PUBLIC,anon,authenticated;
GRANT EXECUTE ON FUNCTION public.parser_register_document(text,text,text,text,text,text) TO service_role;
NOTIFY pgrst,'reload schema';
COMMIT;

-- Source: services/2.workflow-orchestrator/supabase/migrations/202610120005_jd_matching.sql

-- Apply after Workflow004 and Parser006. Workflow owns routing and overall states.
BEGIN;
CREATE TABLE public.workflow_jd_inputs(
 task_id text PRIMARY KEY REFERENCES public.workflows(id) ON DELETE CASCADE,
 cv_revision_id text NOT NULL REFERENCES public.parser_revisions(id),
 jd_revision_id text NOT NULL REFERENCES public.parser_revisions(id)
);
ALTER TABLE public.workflow_jd_inputs ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON public.workflow_jd_inputs FROM PUBLIC,anon,authenticated;
GRANT ALL ON public.workflow_jd_inputs TO service_role;

CREATE OR REPLACE FUNCTION public.workflow_document_route()
RETURNS trigger LANGUAGE plpgsql SECURITY DEFINER SET search_path=public,pg_temp AS $$
DECLARE inputs workflow_jd_inputs%ROWTYPE; kind text;
BEGIN
 IF NEW.routing_key='cv.parse.requested' THEN
  SELECT document_type INTO kind FROM cvs WHERE id=NEW.payload->>'cvId';
  NEW.payload=NEW.payload||jsonb_build_object('documentType',coalesce(kind,'cv'));
 ELSIF NEW.routing_key='match.requested' THEN
  SELECT * INTO inputs FROM workflow_jd_inputs WHERE task_id=NEW.task_id;
  IF FOUND THEN
   NEW.routing_key='matching.jd.requested';
   NEW.payload=NEW.payload||jsonb_build_object('cvRevisionId',inputs.cv_revision_id,'jdRevisionId',inputs.jd_revision_id);
  END IF;
 END IF;
 RETURN NEW;
END $$;
CREATE TRIGGER workflow_document_route BEFORE INSERT ON public.workflow_outbox
 FOR EACH ROW EXECUTE FUNCTION public.workflow_document_route();

CREATE OR REPLACE FUNCTION public.workflow_jd_create(
 p_task_id text,p_user_id text,p_cv_revision_id text,p_jd_revision_id text)
RETURNS jsonb LANGUAGE plpgsql SECURITY DEFINER SET search_path=public,pg_temp AS $$
DECLARE cv parser_revisions%ROWTYPE; jd parser_revisions%ROWTYPE; inputs workflow_jd_inputs%ROWTYPE;
BEGIN
 PERFORM parser_lock_account(p_user_id);
 IF EXISTS(SELECT 1 FROM parser_deletions WHERE user_id=p_user_id) THEN
  RAISE EXCEPTION 'Account unavailable' USING ERRCODE='42501'; END IF;
 SELECT * INTO cv FROM parser_revisions WHERE id=p_cv_revision_id AND user_id=p_user_id AND confirmed;
 SELECT * INTO jd FROM parser_revisions WHERE id=p_jd_revision_id AND user_id=p_user_id AND confirmed;
 IF cv.id IS NULL OR jd.id IS NULL OR cv.id=jd.id OR cv.data->>'documentType'<>'cv'
  OR jd.data->>'documentType'<>'jd' OR NOT EXISTS(SELECT 1 FROM cvs WHERE id=cv.cv_id AND deleted_at IS NULL)
  OR NOT EXISTS(SELECT 1 FROM cvs WHERE id=jd.cv_id AND deleted_at IS NULL) THEN
  RAISE EXCEPTION 'Confirmed owned CV and JD required' USING ERRCODE='42501'; END IF;
 IF EXISTS(SELECT 1 FROM parser_revisions WHERE parent_id IN (cv.id,jd.id)) THEN
  RAISE EXCEPTION 'Revision superseded' USING ERRCODE='23505'; END IF;
 SELECT * INTO inputs FROM workflow_jd_inputs WHERE task_id=p_task_id;
 IF FOUND THEN
  IF inputs.cv_revision_id<>cv.id OR inputs.jd_revision_id<>jd.id OR NOT EXISTS(
   SELECT 1 FROM workflows WHERE id=p_task_id AND user_id=p_user_id) THEN
   RAISE EXCEPTION 'Request identity conflict' USING ERRCODE='23505'; END IF;
  RETURN jsonb_build_object('taskId',p_task_id);
 END IF;
 INSERT INTO workflows(id,user_id,cv_id,current_state,status) VALUES(p_task_id,p_user_id,cv.cv_id,'MATCHING','PROCESSING');
 INSERT INTO workflow_jd_inputs VALUES(p_task_id,cv.id,jd.id);
 INSERT INTO workflow_histories(task_id,from_state,to_state,event,triggered_by)
 VALUES(p_task_id,'PENDING','MATCHING','START','JD_MATCH');
 INSERT INTO workflow_outbox(event_key,routing_key,task_id,payload)
 VALUES(p_task_id||':jd:0','match.requested',p_task_id,
  jsonb_build_object('taskId',p_task_id,'userId',p_user_id,'attempt',0,'occurredAt',now()));
 RETURN jsonb_build_object('taskId',p_task_id);
END $$;
REVOKE ALL ON FUNCTION public.workflow_jd_create(text,text,text,text) FROM PUBLIC,anon,authenticated;
GRANT EXECUTE ON FUNCTION public.workflow_jd_create(text,text,text,text) TO service_role;
NOTIFY pgrst,'reload schema';
COMMIT;

-- Source: services/5.matching_gap-analysis/migrations/202610120001_jd_matching.sql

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

-- Source: services/5.matching_gap-analysis/migrations/202610140002_catalog.sql

-- Matcher owns approved immutable career criteria. No production data is seeded.
BEGIN;
CREATE TABLE public.matcher_catalog_versions (
 id text PRIMARY KEY, career_id text NOT NULL, title text NOT NULL,
 version integer NOT NULL CHECK(version>0), language text NOT NULL CHECK(language IN ('vi','en')),
 source_kind text NOT NULL CHECK(source_kind IN ('catalog','sample_jd')),
 source_uri text NOT NULL, collected_at timestamptz NOT NULL,
 review_status text NOT NULL CHECK(review_status IN ('draft','approved','withdrawn')),
 reviewed_by text, reviewed_at timestamptz, data jsonb NOT NULL,
 UNIQUE(career_id,version),
 CHECK(data->>'documentType'='jd'),
 CHECK(review_status<>'approved' OR (reviewed_by IS NOT NULL AND reviewed_at IS NOT NULL))
);
ALTER TABLE public.matcher_catalog_versions ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON public.matcher_catalog_versions FROM PUBLIC,anon,authenticated;
GRANT ALL ON public.matcher_catalog_versions TO service_role;
CREATE FUNCTION public.matcher_catalog_immutable() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
 IF OLD.review_status IN ('approved','withdrawn') AND
 (NEW.data IS DISTINCT FROM OLD.data OR NEW.version<>OLD.version OR NEW.career_id<>OLD.career_id
  OR NEW.title<>OLD.title OR NEW.source_kind<>OLD.source_kind OR NEW.source_uri<>OLD.source_uri
  OR NEW.language<>OLD.language OR NEW.collected_at<>OLD.collected_at) THEN
  RAISE EXCEPTION 'Create a new catalog version' USING ERRCODE='23505';
 END IF;
 RETURN NEW;
END $$;
CREATE TRIGGER matcher_catalog_immutable BEFORE UPDATE ON public.matcher_catalog_versions
 FOR EACH ROW EXECUTE FUNCTION public.matcher_catalog_immutable();
CREATE FUNCTION public.matcher_catalog_list() RETURNS jsonb LANGUAGE sql SECURITY DEFINER
 SET search_path=public,pg_temp AS $$
 SELECT coalesce(jsonb_agg(jsonb_build_object('referenceId',id,'careerId',career_id,
 'title',title,'version',version,'language',language,'sourceKind',source_kind,
 'sourceUri',source_uri,'collectedAt',collected_at)),'[]'::jsonb)
 FROM (SELECT DISTINCT ON(career_id) * FROM matcher_catalog_versions
 WHERE review_status='approved' ORDER BY career_id,version DESC) c;
$$;
REVOKE ALL ON FUNCTION public.matcher_catalog_list() FROM PUBLIC,anon,authenticated;
GRANT EXECUTE ON FUNCTION public.matcher_catalog_list() TO service_role;
NOTIFY pgrst,'reload schema';
COMMIT;

-- Source: services/2.workflow-orchestrator/supabase/migrations/202610140006_matching_modes.sql

-- After Workflow005 and Matcher002; Workflow owns inputs and request dispatch.
BEGIN;
ALTER TABLE public.workflow_jd_inputs ALTER COLUMN jd_revision_id DROP NOT NULL;
ALTER TABLE public.workflow_jd_inputs DROP CONSTRAINT workflow_jd_inputs_cv_revision_id_fkey;
ALTER TABLE public.workflow_jd_inputs DROP CONSTRAINT workflow_jd_inputs_jd_revision_id_fkey;
ALTER TABLE public.workflow_jd_inputs ADD FOREIGN KEY(cv_revision_id)
 REFERENCES public.parser_revisions(id) ON DELETE CASCADE;
ALTER TABLE public.workflow_jd_inputs ADD FOREIGN KEY(jd_revision_id)
 REFERENCES public.parser_revisions(id) ON DELETE CASCADE;
ALTER TABLE public.workflow_jd_inputs ADD COLUMN reference_id text
 REFERENCES public.matcher_catalog_versions(id);
ALTER TABLE public.workflow_jd_inputs ADD CONSTRAINT workflow_matching_mode
 CHECK((jd_revision_id IS NULL)<>(reference_id IS NULL));
CREATE OR REPLACE FUNCTION public.workflow_document_route()
RETURNS trigger LANGUAGE plpgsql SECURITY DEFINER SET search_path=public,pg_temp AS $$
DECLARE inputs workflow_jd_inputs%ROWTYPE; kind text;
BEGIN
 IF NEW.routing_key='cv.parse.requested' THEN
  SELECT document_type INTO kind FROM cvs WHERE id=NEW.payload->>'cvId';
  NEW.payload=NEW.payload||jsonb_build_object('documentType',coalesce(kind,'cv'));
 ELSIF NEW.routing_key='match.requested' THEN
  SELECT * INTO inputs FROM workflow_jd_inputs WHERE task_id=NEW.task_id;
  IF FOUND THEN
   NEW.routing_key=CASE WHEN inputs.jd_revision_id IS NULL THEN 'matching.reference.requested'
                       ELSE 'matching.jd.requested' END;
   NEW.payload=NEW.payload||jsonb_build_object('cvRevisionId',inputs.cv_revision_id,
                    'jdRevisionId',inputs.jd_revision_id,'referenceId',inputs.reference_id);
  END IF;
 END IF;
 RETURN NEW;
END $$;
-- Original INSERT without a column list is incompatible with the added column.
CREATE OR REPLACE FUNCTION public.workflow_jd_create(
 p_task_id text,p_user_id text,p_cv_revision_id text,p_jd_revision_id text)
RETURNS jsonb LANGUAGE plpgsql SECURITY DEFINER SET search_path=public,pg_temp AS $$
DECLARE cv parser_revisions%ROWTYPE; jd parser_revisions%ROWTYPE; inputs workflow_jd_inputs%ROWTYPE;
BEGIN
 PERFORM parser_lock_account(p_user_id);
 IF EXISTS(SELECT 1 FROM parser_deletions WHERE user_id=p_user_id) THEN
  RAISE EXCEPTION 'Account unavailable' USING ERRCODE='42501'; END IF;
 SELECT * INTO cv FROM parser_revisions WHERE id=p_cv_revision_id AND user_id=p_user_id AND confirmed;
 SELECT * INTO jd FROM parser_revisions WHERE id=p_jd_revision_id AND user_id=p_user_id AND confirmed;
 IF cv.id IS NULL OR jd.id IS NULL OR cv.id=jd.id OR cv.data->>'documentType' IS DISTINCT FROM 'cv'
  OR jd.data->>'documentType' IS DISTINCT FROM 'jd'
  OR NOT EXISTS(SELECT 1 FROM cvs WHERE id=cv.cv_id AND user_id=p_user_id AND deleted_at IS NULL)
  OR NOT EXISTS(SELECT 1 FROM cvs WHERE id=jd.cv_id AND user_id=p_user_id AND deleted_at IS NULL) THEN
  RAISE EXCEPTION 'Confirmed owned CV and JD required' USING ERRCODE='42501'; END IF;
 IF EXISTS(SELECT 1 FROM parser_revisions WHERE parent_id IN(cv.id,jd.id)) THEN
  RAISE EXCEPTION 'Revision superseded' USING ERRCODE='23505'; END IF;
 SELECT * INTO inputs FROM workflow_jd_inputs WHERE task_id=p_task_id;
 IF FOUND THEN
  IF inputs.cv_revision_id<>cv.id OR inputs.jd_revision_id IS DISTINCT FROM jd.id OR NOT EXISTS(
   SELECT 1 FROM workflows WHERE id=p_task_id AND user_id=p_user_id AND deleted_at IS NULL) THEN
   RAISE EXCEPTION 'Request identity conflict' USING ERRCODE='23505'; END IF;
  RETURN jsonb_build_object('taskId',p_task_id);
 END IF;
 INSERT INTO workflows(id,user_id,cv_id,current_state,status) VALUES(p_task_id,p_user_id,cv.cv_id,'MATCHING','PROCESSING');
 INSERT INTO workflow_jd_inputs(task_id,cv_revision_id,jd_revision_id) VALUES(p_task_id,cv.id,jd.id);
 INSERT INTO workflow_histories(task_id,from_state,to_state,event,triggered_by)
 VALUES(p_task_id,'PENDING','MATCHING','START','JD_MATCH');
 INSERT INTO workflow_outbox(event_key,routing_key,task_id,payload)
 VALUES(p_task_id||':jd:0','match.requested',p_task_id,
  jsonb_build_object('taskId',p_task_id,'userId',p_user_id,'attempt',0,'occurredAt',now()));
 RETURN jsonb_build_object('taskId',p_task_id);
END $$;
CREATE FUNCTION public.workflow_reference_create(
 p_task_id text,p_user_id text,p_cv_revision_id text,p_reference_id text)
RETURNS jsonb LANGUAGE plpgsql SECURITY DEFINER SET search_path=public,pg_temp AS $$
DECLARE cv parser_revisions%ROWTYPE; inputs workflow_jd_inputs%ROWTYPE;
BEGIN
 PERFORM parser_lock_account(p_user_id);
 SELECT * INTO cv FROM parser_revisions WHERE id=p_cv_revision_id AND user_id=p_user_id AND confirmed;
 IF cv.id IS NULL OR cv.data->>'documentType' IS DISTINCT FROM 'cv'
  OR EXISTS(SELECT 1 FROM parser_deletions WHERE user_id=p_user_id)
  OR NOT EXISTS(SELECT 1 FROM cvs WHERE id=cv.cv_id AND user_id=p_user_id AND deleted_at IS NULL)
  OR NOT EXISTS(SELECT 1 FROM matcher_catalog_versions WHERE id=p_reference_id AND review_status='approved') THEN
  RAISE EXCEPTION 'Confirmed owned CV and approved career required' USING ERRCODE='42501'; END IF;
 IF EXISTS(SELECT 1 FROM parser_revisions WHERE parent_id=cv.id) THEN
  RAISE EXCEPTION 'Revision superseded' USING ERRCODE='23505'; END IF;
 SELECT * INTO inputs FROM workflow_jd_inputs WHERE task_id=p_task_id;
 IF FOUND THEN
  IF inputs.cv_revision_id<>cv.id OR inputs.reference_id IS DISTINCT FROM p_reference_id OR NOT EXISTS(
   SELECT 1 FROM workflows WHERE id=p_task_id AND user_id=p_user_id AND deleted_at IS NULL) THEN
   RAISE EXCEPTION 'Request identity conflict' USING ERRCODE='23505'; END IF;
  RETURN jsonb_build_object('taskId',p_task_id);
 END IF;
 INSERT INTO workflows(id,user_id,cv_id,current_state,status) VALUES(p_task_id,p_user_id,cv.cv_id,'MATCHING','PROCESSING');
 INSERT INTO workflow_jd_inputs(task_id,cv_revision_id,reference_id) VALUES(p_task_id,cv.id,p_reference_id);
 INSERT INTO workflow_histories(task_id,from_state,to_state,event,triggered_by)
 VALUES(p_task_id,'PENDING','MATCHING','START','CAREER_REFERENCE');
 INSERT INTO workflow_outbox(event_key,routing_key,task_id,payload)
 VALUES(p_task_id||':reference:0','match.requested',p_task_id,
  jsonb_build_object('taskId',p_task_id,'userId',p_user_id,'attempt',0,'occurredAt',now()));
 RETURN jsonb_build_object('taskId',p_task_id);
END $$;
REVOKE ALL ON FUNCTION public.workflow_reference_create(text,text,text,text) FROM PUBLIC,anon,authenticated;
GRANT EXECUTE ON FUNCTION public.workflow_reference_create(text,text,text,text) TO service_role;
NOTIFY pgrst,'reload schema';
COMMIT;

-- Source: services/5.matching_gap-analysis/migrations/202610140003_runtime.sql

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
