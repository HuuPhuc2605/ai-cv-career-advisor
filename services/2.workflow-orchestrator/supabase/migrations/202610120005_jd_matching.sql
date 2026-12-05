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
