-- Apply after Parser001/002. Fences source/version/workflow generation; no cloud DDL was executed.
BEGIN;
SET LOCAL search_path = public, pg_catalog;
ALTER TABLE public.parser_outbox ADD COLUMN IF NOT EXISTS lease_token varchar(64);
ALTER TABLE public.parser_outbox ADD COLUMN IF NOT EXISTS lease_until timestamptz;
CREATE UNIQUE INDEX IF NOT EXISTS parser_revision_parent_unique ON public.parser_revisions(parent_id);

CREATE OR REPLACE FUNCTION public.parser_lock_account(p_user text) RETURNS void
LANGUAGE plpgsql SET search_path=public,pg_temp AS $$
BEGIN
 INSERT INTO parser_account_locks(user_id) VALUES(p_user) ON CONFLICT DO NOTHING;
 PERFORM 1 FROM parser_account_locks WHERE user_id=p_user FOR UPDATE;
END $$;

CREATE OR REPLACE FUNCTION public.parser_operation(p_operation text, p_args jsonb DEFAULT '{}')
RETURNS jsonb LANGUAGE plpgsql SECURITY DEFINER SET search_path=public,pg_temp AS $$
DECLARE
 j parser_jobs%ROWTYPE; o parser_outbox%ROWTYPE; r parser_revisions%ROWTYPE;
 c cvs%ROWTYPE; w workflows%ROWTYPE;
 req jsonb; body jsonb; result jsonb; ident text; owner_id text; token text;
 version_number integer; attempt_number integer; seconds integer;
BEGIN
 IF p_operation='health' THEN
  PERFORM 1 FROM parser_jobs LIMIT 0; PERFORM 1 FROM parser_outbox LIMIT 0;
  PERFORM 1 FROM parser_revisions LIMIT 0; PERFORM 1 FROM parser_deletions LIMIT 0;
  PERFORM id,user_id,file_url,version,deleted_at FROM cvs LIMIT 0;
  PERFORM id,cv_id,task_id,extracted_data,status FROM cv_analyses LIMIT 0;
  PERFORM name FROM skills LIMIT 0;
  RETURN '{"status":"ready","adapter":"supabase-rpc","contractVersion":2}'::jsonb;
 ELSIF p_operation='skill' THEN
  SELECT to_jsonb(name) INTO result FROM skills
  WHERE lower(regexp_replace(trim(name),'\s+',' ','g'))=lower(trim(p_args->>'name'))
  ORDER BY id LIMIT 1;
  RETURN result;
 ELSIF p_operation='accept' THEN
  req=p_args->'request';
  IF coalesce(req->>'taskId','')='' OR coalesce(req->>'cvId','')='' THEN
   RAISE EXCEPTION 'Invalid identity' USING ERRCODE='22023';
  END IF;
  SELECT * INTO c FROM cvs WHERE id=req->>'cvId' AND deleted_at IS NULL;
  IF NOT FOUND THEN RAISE EXCEPTION 'Document missing' USING ERRCODE='P0002'; END IF;
  owner_id=c.user_id;
  PERFORM parser_lock_account(owner_id);
  SELECT * INTO c FROM cvs WHERE id=req->>'cvId' AND deleted_at IS NULL FOR SHARE;
  IF NOT FOUND THEN RAISE EXCEPTION 'Document missing' USING ERRCODE='P0002'; END IF;
  IF c.user_id<>owner_id THEN RAISE EXCEPTION 'Owner changed' USING ERRCODE='42501'; END IF;
  SELECT * INTO w FROM workflows WHERE id=req->>'taskId' FOR SHARE;
  IF NOT FOUND THEN RAISE EXCEPTION 'Workflow missing' USING ERRCODE='P0002'; END IF;
  IF w.user_id<>c.user_id OR w.cv_id<>c.id OR
     (req->>'userId' IS NOT NULL AND req->>'userId'<>c.user_id) THEN
   RAISE EXCEPTION 'Owner mismatch' USING ERRCODE='42501';
  END IF;
  version_number=c.version; attempt_number=coalesce((req->>'attempt')::integer,0);
  IF w.deleted_at IS NOT NULL OR w.current_state<>'PARSING' OR w.retry_count<>attempt_number OR
     c.file_url<>req->>'fileUrl' OR lower(c.file_type)<>req->>'fileType' OR
     (coalesce((p_args->>'explicit_version')::boolean,false) AND version_number<>(req->>'documentVersion')::integer) THEN
   RAISE EXCEPTION 'Stale or mismatched request' USING ERRCODE='22023';
  END IF;
  PERFORM parser_lock_account(c.user_id);
  IF EXISTS(SELECT 1 FROM parser_deletions WHERE user_id=c.user_id) THEN
   RAISE EXCEPTION 'Account deleting' USING ERRCODE='42501';
  END IF;
  ident=md5(w.id||':'||c.id||':'||version_number||':'||attempt_number||':'||coalesce(req->>'documentType','cv')||':'||extract(epoch from w.started_at)::text);
  req=req||jsonb_build_object('userId',c.user_id,'documentVersion',version_number,'workflowGeneration',w.started_at);
  SELECT * INTO j FROM parser_jobs WHERE id=ident;
  IF FOUND THEN
   IF j.request::jsonb<>req THEN RAISE EXCEPTION 'Conflicting request' USING ERRCODE='23505'; END IF;
   RETURN to_jsonb(ident);
  END IF;
  INSERT INTO parser_jobs(id,event_id,task_id,cv_id,user_id,version,attempt,failures,request,state,created_at)
  VALUES(ident,coalesce(req->>'eventId',ident),w.id,c.id,c.user_id,version_number,attempt_number,0,req,'PENDING',now());
  RETURN to_jsonb(ident);
 ELSIF p_operation='recoverable' THEN
  SELECT coalesce(jsonb_agg(id),'[]'::jsonb) INTO result FROM (
   SELECT id FROM parser_jobs WHERE (state='PENDING' OR (state='RUNNING' AND lease_until<now()))
   AND NOT EXISTS(SELECT 1 FROM parser_deletions WHERE user_id=parser_jobs.user_id)
   ORDER BY created_at LIMIT 50) q;
  RETURN result;
 ELSIF p_operation IN ('claim','retry','finish') THEN
  SELECT * INTO j FROM parser_jobs WHERE id=p_args->>'job_id';
  IF NOT FOUND THEN RETURN NULL; END IF;
  PERFORM parser_lock_account(j.user_id);
  IF EXISTS(SELECT 1 FROM parser_deletions WHERE user_id=j.user_id) THEN RETURN NULL; END IF;
  SELECT * INTO j FROM parser_jobs WHERE id=j.id FOR UPDATE;
  SELECT * INTO c FROM cvs WHERE id=j.cv_id FOR SHARE;
  SELECT * INTO w FROM workflows WHERE id=j.task_id FOR SHARE;
  IF c.id IS NULL OR c.deleted_at IS NOT NULL OR c.version<>j.version OR
     c.user_id<>j.user_id OR w.id IS NULL OR w.deleted_at IS NOT NULL OR
     w.current_state<>'PARSING' OR w.retry_count<>j.attempt OR w.user_id<>j.user_id OR
     w.cv_id<>j.cv_id OR j.created_at<w.started_at OR c.file_url<>j.request::jsonb->>'fileUrl' OR
     (j.request::jsonb->>'workflowGeneration' IS NOT NULL AND
      (j.request::jsonb->>'workflowGeneration')::timestamptz<>w.started_at) THEN
   IF j.state IN ('PENDING','RUNNING') THEN
    UPDATE parser_jobs SET state='CANCELLED',lease_token=NULL,lease_until=NULL WHERE id=j.id;
   END IF;
   IF p_operation='claim' THEN RETURN NULL; END IF;
   RETURN 'false'::jsonb;
  END IF;
  IF p_operation='claim' THEN
   IF j.state<>'PENDING' AND NOT (j.state='RUNNING' AND j.lease_until<now()) THEN RETURN NULL; END IF;
   seconds=(p_args->>'seconds')::integer;
   IF seconds<60 OR seconds>3600 THEN RAISE EXCEPTION 'Invalid lease' USING ERRCODE='22023'; END IF;
   UPDATE parser_jobs SET state='RUNNING',lease_token=p_args->>'token',
    lease_until=now()+make_interval(secs=>seconds) WHERE id=j.id RETURNING * INTO j;
   RETURN to_jsonb(j);
  END IF;
  IF j.state<>'RUNNING' OR j.lease_token IS DISTINCT FROM p_args->>'token' OR j.lease_until<=now() THEN
   RETURN 'false'::jsonb;
  END IF;
  IF p_operation='retry' THEN
   seconds=greatest(1,least(300,(p_args->>'delay')::integer));
   UPDATE parser_jobs SET failures=failures+1,lease_token=NULL,
    lease_until=now()+make_interval(secs=>seconds) WHERE id=j.id;
   RETURN 'true'::jsonb;
  END IF;
  body=p_args->'payload';
  IF p_args->>'routing_key' NOT IN ('cv.parsed','cv.parse.failed') OR jsonb_typeof(body)<>'object' THEN
   RAISE EXCEPTION 'Invalid result envelope' USING ERRCODE='22023'; END IF;
  IF coalesce((p_args->>'save_analysis')::boolean,false) AND
     (p_args->>'routing_key'<>'cv.parsed' OR jsonb_typeof(body->'extractedData') IS DISTINCT FROM 'object') THEN
   RAISE EXCEPTION 'Invalid extracted result' USING ERRCODE='22023'; END IF;
  body=body||jsonb_build_object('eventId',j.id,'taskId',j.task_id,'cvId',j.cv_id,
   'attempt',j.attempt,'documentVersion',j.version,'userId',j.user_id,
   'schemaVersion','1.0','workflowGeneration',j.request::jsonb->>'workflowGeneration','occurredAt',now());
  IF coalesce((p_args->>'save_analysis')::boolean,false) THEN
   -- The legacy status column retains its default; parser_jobs owns parse state.
   INSERT INTO cv_analyses(task_id,cv_id,extracted_data,created_at,updated_at)
    VALUES(j.task_id,j.cv_id,body->'extractedData',now(),now());
  END IF;
  UPDATE parser_jobs SET state=CASE WHEN p_args->>'routing_key'='cv.parsed' THEN 'COMPLETED' ELSE 'FAILED' END,
    result=body,lease_token=NULL,lease_until=NULL WHERE id=j.id;
  INSERT INTO parser_outbox(id,job_id,routing_key,payload) VALUES(j.id,j.id,p_args->>'routing_key',body);
  RETURN 'true'::jsonb;
 ELSIF p_operation='latest' THEN
  SELECT * INTO j FROM parser_jobs WHERE cv_id=p_args->>'cv_id'
   AND (p_args->>'user_id' IS NULL OR user_id=p_args->>'user_id') ORDER BY created_at DESC LIMIT 1;
  IF NOT FOUND OR EXISTS(SELECT 1 FROM parser_deletions WHERE user_id=j.user_id) THEN RETURN NULL; END IF;
  RETURN to_jsonb(j);
 ELSIF p_operation='outbox_claim' THEN
  SELECT b.* INTO o FROM parser_outbox b JOIN parser_jobs pj ON pj.id=b.job_id
   WHERE b.sent_at IS NULL AND (b.lease_until IS NULL OR b.lease_until<now())
    AND NOT EXISTS(SELECT 1 FROM parser_deletions d WHERE d.user_id=pj.user_id)
   ORDER BY b.id LIMIT 1;
  IF NOT FOUND THEN RETURN NULL; END IF;
  SELECT user_id INTO owner_id FROM parser_jobs WHERE id=o.job_id;
  PERFORM parser_lock_account(owner_id);
  IF EXISTS(SELECT 1 FROM parser_deletions WHERE user_id=owner_id) THEN RETURN NULL; END IF;
  SELECT * INTO o FROM parser_outbox WHERE id=o.id AND sent_at IS NULL
   AND (lease_until IS NULL OR lease_until<now()) FOR UPDATE SKIP LOCKED;
  IF NOT FOUND THEN RETURN NULL; END IF;
  UPDATE parser_outbox SET lease_token=p_args->>'token',lease_until=now()+interval '30 seconds'
   WHERE id=o.id RETURNING * INTO o;
  RETURN to_jsonb(o);
 ELSIF p_operation='outbox_sent' THEN
  UPDATE parser_outbox SET sent_at=now(),lease_token=NULL,lease_until=NULL
   WHERE id=p_args->>'job_id' AND lease_token=p_args->>'token';
  RETURN 'true'::jsonb;
 ELSIF p_operation IN ('revise','confirm') THEN
  owner_id=p_args->>'user_id'; PERFORM parser_lock_account(owner_id);
  IF EXISTS(SELECT 1 FROM parser_deletions WHERE user_id=owner_id) THEN
   RAISE EXCEPTION 'Account deleting' USING ERRCODE='42501'; END IF;
  IF p_operation='revise' THEN
   IF NOT EXISTS(SELECT 1 FROM parser_jobs WHERE id=p_args->>'parent_id' AND user_id=owner_id
     AND cv_id=p_args->>'cv_id' AND state='COMPLETED') AND NOT EXISTS(
     SELECT 1 FROM parser_revisions WHERE id=p_args->>'parent_id' AND user_id=owner_id AND cv_id=p_args->>'cv_id') THEN
    RAISE EXCEPTION 'Parent missing' USING ERRCODE='P0002'; END IF;
   IF EXISTS(SELECT 1 FROM parser_revisions WHERE parent_id=p_args->>'parent_id') THEN
    RAISE EXCEPTION 'Revision superseded' USING ERRCODE='23505'; END IF;
   INSERT INTO parser_revisions(id,cv_id,user_id,parent_id,data,confirmed,created_at)
    VALUES(p_args->>'revision_id',p_args->>'cv_id',owner_id,p_args->>'parent_id',p_args->'data',false,now());
   RETURN to_jsonb(p_args->>'revision_id');
  END IF;
  SELECT * INTO r FROM parser_revisions WHERE id=p_args->>'revision_id' AND user_id=owner_id;
  IF NOT FOUND THEN RAISE EXCEPTION 'Revision missing' USING ERRCODE='P0002'; END IF;
  IF EXISTS(SELECT 1 FROM parser_revisions WHERE parent_id=r.id) THEN
   RAISE EXCEPTION 'Revision superseded' USING ERRCODE='23505'; END IF;
  UPDATE parser_revisions SET confirmed=true WHERE id=r.id;
  RETURN 'true'::jsonb;
 ELSIF p_operation='delete_start' THEN
  owner_id=p_args->>'user_id'; PERFORM parser_lock_account(owner_id);
  INSERT INTO parser_deletions(user_id,request_id,created_at)
   VALUES(owner_id,p_args->>'request_id',now()) ON CONFLICT DO NOTHING;
  SELECT coalesce(jsonb_agg(file_url),'[]'::jsonb) INTO result FROM cvs WHERE user_id=owner_id;
  RETURN result;
 ELSIF p_operation='delete_finish' THEN
  owner_id=p_args->>'user_id'; PERFORM parser_lock_account(owner_id);
  IF NOT EXISTS(SELECT 1 FROM parser_deletions WHERE user_id=owner_id) THEN
   RAISE EXCEPTION 'Deletion not started' USING ERRCODE='22023'; END IF;
  IF EXISTS(SELECT 1 FROM parser_outbox b JOIN parser_jobs pj ON pj.id=b.job_id
   WHERE pj.user_id=owner_id AND b.lease_until>now()) THEN
   RAISE EXCEPTION 'Wait for in-flight delivery' USING ERRCODE='23505'; END IF;
  DELETE FROM parser_outbox WHERE job_id IN (SELECT id FROM parser_jobs WHERE user_id=owner_id);
  DELETE FROM parser_revisions WHERE user_id=owner_id;
  DELETE FROM parser_jobs WHERE user_id=owner_id;
  DELETE FROM cv_analyses WHERE cv_id IN (SELECT id FROM cvs WHERE user_id=owner_id);
  DELETE FROM cvs WHERE user_id=owner_id;
  RETURN 'true'::jsonb;
 ELSE
  RAISE EXCEPTION 'Unknown operation' USING ERRCODE='22023';
 END IF;
END $$;

REVOKE ALL ON FUNCTION public.parser_lock_account(text) FROM PUBLIC,anon,authenticated;
REVOKE ALL ON FUNCTION public.parser_operation(text,jsonb) FROM PUBLIC,anon,authenticated;
GRANT EXECUTE ON FUNCTION public.parser_operation(text,jsonb) TO service_role;
NOTIFY pgrst, 'reload schema';
-- Preserve resumable jobs created by the previous protocol. Pre-restart jobs stay stale.
UPDATE public.parser_jobs j SET request=(j.request::jsonb ||
 jsonb_build_object('workflowGeneration',w.started_at))::json
FROM public.workflows w WHERE w.id=j.task_id AND j.created_at>=w.started_at
 AND j.request::jsonb->>'workflowGeneration' IS NULL;
COMMIT;
