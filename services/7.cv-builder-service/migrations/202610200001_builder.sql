BEGIN;
CREATE TABLE public.cv_builder_drafts (
 id uuid PRIMARY KEY, user_id text NOT NULL, github_job_id uuid NOT NULL, cv_revision_id text,
 source jsonb NOT NULL, cv jsonb, profile jsonb NOT NULL DEFAULT '{}', selections jsonb NOT NULL DEFAULT '[]',
 sections jsonb NOT NULL DEFAULT '[]', version integer NOT NULL DEFAULT 1,
 preview jsonb, preview_hash text, approved_revision uuid, deleted_at timestamptz,
 created_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE public.cv_builder_revisions (
 id uuid PRIMARY KEY, draft_id uuid NOT NULL REFERENCES cv_builder_drafts(id), version integer NOT NULL,
 document jsonb NOT NULL, content_hash text NOT NULL, UNIQUE(draft_id,version)
);
CREATE TABLE public.cv_builder_jobs (
 id uuid PRIMARY KEY, draft_id uuid NOT NULL REFERENCES cv_builder_drafts(id), user_id text NOT NULL,
 kind text NOT NULL CHECK(kind IN ('generate','export')), input_version integer NOT NULL,
 input jsonb NOT NULL, request_hash text NOT NULL, state text NOT NULL DEFAULT 'QUEUED',
 token uuid, lease_until timestamptz, attempts integer NOT NULL DEFAULT 0,
 object_key text, error_code text, result jsonb, created_at timestamptz NOT NULL DEFAULT now(),
 CHECK(state IN ('QUEUED','RUNNING','COMPLETED','FAILED'))
);
CREATE TABLE public.cv_builder_requests (
 user_id text NOT NULL, request_id uuid NOT NULL, draft_id uuid NOT NULL REFERENCES cv_builder_drafts(id),
 body jsonb NOT NULL, result jsonb NOT NULL, PRIMARY KEY(user_id,request_id)
);
CREATE TABLE public.cv_builder_cleanup (
 object_key text PRIMARY KEY, draft_id uuid NOT NULL, not_before timestamptz NOT NULL, attempts integer NOT NULL DEFAULT 0,
 cleaned_at timestamptz
);
CREATE INDEX cv_builder_queue ON cv_builder_jobs(state,created_at);
CREATE INDEX cv_builder_owner ON cv_builder_drafts(user_id,created_at DESC);
DO $$ DECLARE t text; BEGIN
 FOREACH t IN ARRAY ARRAY['cv_builder_drafts','cv_builder_revisions','cv_builder_jobs','cv_builder_requests','cv_builder_cleanup'] LOOP
  EXECUTE format('ALTER TABLE public.%I ENABLE ROW LEVEL SECURITY',t);
  EXECUTE format('REVOKE ALL ON public.%I FROM PUBLIC,anon,authenticated',t);
  EXECUTE format('GRANT ALL ON public.%I TO service_role',t);
 END LOOP;
END $$;

CREATE FUNCTION public.cv_builder_purge_status(p_user_id text) RETURNS jsonb
LANGUAGE sql SECURITY DEFINER SET search_path=public,pg_temp AS $$
 SELECT jsonb_build_object('deletionPending',EXISTS(SELECT 1 FROM cv_builder_cleanup c JOIN cv_builder_drafts d ON d.id=c.draft_id WHERE d.user_id=p_user_id AND c.cleaned_at IS NULL))
$$;

-- Builder-owned deletion handler; candidate keys are retained until all possible uploads expire.
CREATE FUNCTION public.cv_builder_purge(p_id uuid) RETURNS void
LANGUAGE plpgsql SECURITY DEFINER SET search_path=public,pg_temp AS $$
BEGIN
 INSERT INTO cv_builder_cleanup(object_key,draft_id,not_before)
  SELECT object_key,draft_id,clock_timestamp()+interval '180 seconds' FROM cv_builder_jobs WHERE draft_id=p_id AND object_key IS NOT NULL
  ON CONFLICT(object_key) DO UPDATE SET not_before=greatest(cv_builder_cleanup.not_before,excluded.not_before),cleaned_at=NULL;
 UPDATE cv_builder_drafts SET deleted_at=now(),version=version+1,source='{}',cv=NULL,profile='{}',
  selections='[]',sections='[]',preview=NULL,preview_hash=NULL,approved_revision=NULL WHERE id=p_id AND deleted_at IS NULL;
 DELETE FROM cv_builder_jobs WHERE draft_id=p_id;
 DELETE FROM cv_builder_revisions WHERE draft_id=p_id;
 DELETE FROM cv_builder_requests WHERE draft_id=p_id;
END $$;

CREATE FUNCTION public.cv_builder_source_purge() RETURNS trigger
LANGUAGE plpgsql SECURITY DEFINER SET search_path=public,pg_temp AS $$
DECLARE d record; uid text;
BEGIN
 IF TG_TABLE_NAME='parser_deletions' THEN uid=NEW.user_id;
 ELSE uid=OLD.user_id; END IF;
 PERFORM public.parser_lock_account(uid);
 FOR d IN SELECT b.id FROM cv_builder_drafts b WHERE b.user_id=uid AND b.deleted_at IS NULL AND
  (TG_TABLE_NAME='parser_deletions'
   OR (TG_TABLE_NAME='advisor_github_jobs' AND b.github_job_id::text=to_jsonb(OLD)->>'id')
   OR (TG_TABLE_NAME='parser_revisions' AND b.cv_revision_id=to_jsonb(OLD)->>'id')
   OR (TG_TABLE_NAME='cvs' AND b.cv->>'cvId'=to_jsonb(OLD)->>'id'))
 LOOP PERFORM public.cv_builder_purge(d.id); END LOOP;
 RETURN CASE WHEN TG_OP='DELETE' THEN OLD ELSE NEW END;
END $$;
CREATE TRIGGER cv_builder_github_purge BEFORE DELETE ON public.advisor_github_jobs FOR EACH ROW EXECUTE FUNCTION public.cv_builder_source_purge();
CREATE TRIGGER cv_builder_account_purge AFTER INSERT ON public.parser_deletions FOR EACH ROW EXECUTE FUNCTION public.cv_builder_source_purge();
CREATE TRIGGER cv_builder_cv_revision_purge BEFORE DELETE ON public.parser_revisions FOR EACH ROW EXECUTE FUNCTION public.cv_builder_source_purge();
CREATE TRIGGER cv_builder_cv_purge AFTER UPDATE OF deleted_at ON public.cvs FOR EACH ROW WHEN (NEW.deleted_at IS NOT NULL AND OLD.deleted_at IS NULL) EXECUTE FUNCTION public.cv_builder_source_purge();
CREATE TRIGGER cv_builder_cv_hard_purge BEFORE DELETE ON public.cvs FOR EACH ROW EXECUTE FUNCTION public.cv_builder_source_purge();

CREATE FUNCTION public.cv_builder_check_source(p_user text,p_draft uuid) RETURNS void
LANGUAGE plpgsql SECURITY DEFINER SET search_path=public,pg_temp AS $$
DECLARE d cv_builder_drafts%ROWTYPE; c jsonb;
BEGIN
 SELECT * INTO d FROM cv_builder_drafts WHERE id=p_draft AND user_id=p_user AND deleted_at IS NULL;
 IF d.id IS NULL OR EXISTS(SELECT 1 FROM parser_deletions WHERE user_id=p_user) THEN RAISE EXCEPTION 'Unavailable' USING ERRCODE='P0002'; END IF;
 IF public.advisor_builder_evidence(p_user,d.github_job_id) IS DISTINCT FROM d.source THEN RAISE EXCEPTION 'Source changed' USING ERRCODE='22023'; END IF;
 IF d.cv_revision_id IS NOT NULL THEN
  c=public.advisor_context(p_user,jsonb_build_object('kind','cv','cvRevisionId',d.cv_revision_id))->'cv';
  IF c IS DISTINCT FROM d.cv OR coalesce((c->>'superseded')::boolean,false) THEN RAISE EXCEPTION 'CV changed' USING ERRCODE='22023'; END IF;
 END IF;
END $$;

CREATE FUNCTION public.cv_builder_operation(p_user_id text,p_action text,p_args jsonb DEFAULT '{}') RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path=public,pg_temp AS $$
DECLARE d cv_builder_drafts%ROWTYPE; j cv_builder_jobs%ROWTYPE; saved cv_builder_requests%ROWTYPE;
 items jsonb; value jsonb; source jsonb; cv jsonb; rid uuid;
BEGIN
 IF p_action='health' THEN RETURN '{"status":"ready","contractVersion":1}'; END IF;
 IF p_action='cleanup_register' THEN
  IF p_args->>'objectKey' !~ '^cv-builder/[0-9a-f-]{36}/[0-9a-f-]{36}/[0-9a-f-]{36}\.pdf$' THEN RAISE EXCEPTION 'Invalid object' USING ERRCODE='22023'; END IF;
  PERFORM public.parser_lock_account(split_part(p_args->>'objectKey','/',2));
  -- A committed finish may lose its HTTP response. Never clean the winning PDF.
  IF EXISTS(SELECT 1 FROM cv_builder_jobs WHERE object_key=p_args->>'objectKey' AND state='COMPLETED') THEN RETURN '{}'; END IF;
  INSERT INTO cv_builder_cleanup(object_key,draft_id,not_before) VALUES(p_args->>'objectKey',(p_args->>'draftId')::uuid,clock_timestamp())
   ON CONFLICT(object_key) DO UPDATE SET not_before=clock_timestamp(),cleaned_at=NULL;
  RETURN '{}';
 END IF;
 IF p_action='cleanup_next' THEN
  SELECT to_jsonb(x) INTO value FROM cv_builder_cleanup x WHERE not_before<=clock_timestamp() ORDER BY not_before LIMIT 1;
  RETURN coalesce(value,'{}');
 ELSIF p_action='cleanup_done' THEN
  -- Keep tombstone registry for reconciliation after a paused uploader resumes.
  UPDATE cv_builder_cleanup SET cleaned_at=clock_timestamp(),not_before=clock_timestamp()+interval '1 hour' WHERE object_key=p_args->>'objectKey' AND not_before<=clock_timestamp(); RETURN '{}';
 ELSIF p_action='cleanup_fail' THEN
  UPDATE cv_builder_cleanup SET attempts=attempts+1,cleaned_at=NULL,not_before=clock_timestamp()+interval '30 seconds' WHERE object_key=p_args->>'objectKey'; RETURN '{}';
 ELSIF p_action='next' THEN
  SELECT * INTO j FROM cv_builder_jobs WHERE state='QUEUED' OR (state='RUNNING' AND lease_until<clock_timestamp()) ORDER BY created_at LIMIT 1;
  RETURN CASE WHEN j.id IS NULL THEN '{}'::jsonb ELSE jsonb_build_object('user',j.user_id,'id',j.id,'draftId',j.draft_id) END;
 END IF;
 PERFORM public.parser_lock_account(p_user_id);
 IF EXISTS(SELECT 1 FROM parser_deletions WHERE user_id=p_user_id) THEN RAISE EXCEPTION 'Account deleted' USING ERRCODE='P0002'; END IF;
 IF p_action='list' THEN
  SELECT coalesce(jsonb_agg(to_jsonb(x)),'[]') INTO items FROM (SELECT id,version,profile->>'name' AS name,created_at FROM cv_builder_drafts
   WHERE user_id=p_user_id AND deleted_at IS NULL ORDER BY created_at DESC LIMIT 50) x;
  RETURN jsonb_build_object('items',items);
 END IF;
 IF p_action='deletion_status' THEN
  SELECT * INTO d FROM cv_builder_drafts WHERE id=(p_args->>'draftId')::uuid AND user_id=p_user_id;
  IF d.id IS NULL OR d.deleted_at IS NULL THEN RAISE EXCEPTION 'Deletion missing' USING ERRCODE='P0002'; END IF;
  RETURN jsonb_build_object('deleted',NOT EXISTS(SELECT 1 FROM cv_builder_cleanup WHERE draft_id=d.id AND cleaned_at IS NULL),
   'deletionPending',EXISTS(SELECT 1 FROM cv_builder_cleanup WHERE draft_id=d.id AND cleaned_at IS NULL));
 END IF;
 IF p_action IN ('job','claim','finish','fail','invalidate_job') THEN
  SELECT * INTO j FROM cv_builder_jobs WHERE id=(p_args->>'id')::uuid AND user_id=p_user_id FOR UPDATE;
  IF j.id IS NULL THEN RAISE EXCEPTION 'Job missing' USING ERRCODE='P0002'; END IF;
  p_args=p_args||jsonb_build_object('draftId',j.draft_id);
 END IF;
 SELECT * INTO d FROM cv_builder_drafts WHERE id=(p_args->>'draftId')::uuid AND user_id=p_user_id FOR UPDATE;
 IF p_action='create' THEN
  IF d.id IS NOT NULL THEN
   IF d.deleted_at IS NOT NULL OR d.github_job_id::text IS DISTINCT FROM p_args->>'githubJobId' OR d.cv_revision_id IS DISTINCT FROM p_args->>'cvRevisionId' THEN RAISE EXCEPTION 'Create conflict' USING ERRCODE='23505'; END IF;
   RETURN to_jsonb(d);
  END IF;
  source=public.advisor_builder_evidence(p_user_id,(p_args->>'githubJobId')::uuid);
  IF p_args->>'cvRevisionId' IS NOT NULL THEN
   cv=public.advisor_context(p_user_id,jsonb_build_object('kind','cv','cvRevisionId',p_args->>'cvRevisionId'))->'cv';
   IF coalesce((cv->>'superseded')::boolean,false) THEN RAISE EXCEPTION 'CV superseded' USING ERRCODE='22023'; END IF;
  END IF;
  INSERT INTO cv_builder_drafts(id,user_id,github_job_id,cv_revision_id,source,cv,sections)
   VALUES((p_args->>'draftId')::uuid,p_user_id,(p_args->>'githubJobId')::uuid,p_args->>'cvRevisionId',source,cv,coalesce(p_args->'sections','[]')) RETURNING * INTO d;
  RETURN to_jsonb(d);
 END IF;
 IF d.id IS NULL THEN RAISE EXCEPTION 'Draft missing' USING ERRCODE='P0002'; END IF;
 IF p_action='delete' THEN PERFORM public.cv_builder_purge(d.id); RETURN '{"deleted":false,"deletionPending":true}'; END IF;
 IF d.deleted_at IS NOT NULL THEN RAISE EXCEPTION 'Draft deleted' USING ERRCODE='P0002'; END IF;
 IF p_action='read' THEN
  SELECT coalesce(jsonb_agg(to_jsonb(x)-'input'-'token'-'lease_until'-'user_id'),'[]') INTO items FROM
   (SELECT * FROM cv_builder_jobs WHERE draft_id=d.id ORDER BY created_at DESC LIMIT 20) x;
  RETURN to_jsonb(d)||jsonb_build_object('jobs',items);
 ELSIF p_action='job' THEN RETURN to_jsonb(j)-'input'-'token'-'lease_until'-'user_id';
 ELSIF p_action='invalidate_job' THEN
  UPDATE cv_builder_jobs SET state='FAILED',error_code='SOURCE_UNAVAILABLE' WHERE id=j.id AND (state='QUEUED' OR lease_until<clock_timestamp());
  RETURN '{}';
 ELSIF p_action='fail' THEN
  UPDATE cv_builder_jobs SET state='FAILED',token=NULL,lease_until=NULL,error_code='PROCESSING_UNAVAILABLE'
   WHERE id=j.id AND token::text=p_args->>'token' AND state='RUNNING'; RETURN '{}';
 END IF;
 PERFORM public.cv_builder_check_source(p_user_id,d.id);
 IF p_action='claim' THEN
  IF j.state NOT IN ('QUEUED','RUNNING') OR (j.state='RUNNING' AND j.lease_until>clock_timestamp()) THEN RAISE EXCEPTION 'Busy' USING ERRCODE='P0001'; END IF;
  IF j.input_version<>d.version OR j.attempts>=3 THEN UPDATE cv_builder_jobs SET state='FAILED',error_code='INPUT_CHANGED_OR_RETRY_LIMIT' WHERE id=j.id; RETURN '{}'; END IF;
  IF j.kind='export' AND j.object_key IS NOT NULL THEN
   INSERT INTO cv_builder_cleanup(object_key,draft_id,not_before) VALUES(j.object_key,j.draft_id,clock_timestamp())
    ON CONFLICT(object_key) DO UPDATE SET not_before=clock_timestamp(),cleaned_at=NULL;
  END IF;
  UPDATE cv_builder_jobs SET state='RUNNING',token=(p_args->>'token')::uuid,lease_until=clock_timestamp()+interval '120 seconds',attempts=attempts+1,
   object_key=CASE WHEN kind='export' THEN 'cv-builder/'||p_user_id||'/'||d.id||'/'||(p_args->>'token')||'.pdf' ELSE NULL END
   WHERE id=j.id RETURNING * INTO j;
  RETURN to_jsonb(j);
 ELSIF p_action='finish' THEN
  IF j.state<>'RUNNING' OR j.token::text IS DISTINCT FROM p_args->>'token' OR j.lease_until<=clock_timestamp() OR j.input_version<>d.version THEN RAISE EXCEPTION 'Lease/input changed' USING ERRCODE='22023'; END IF;
  IF j.kind='generate' THEN
   UPDATE cv_builder_drafts SET sections=p_args->'sections',version=version+1,approved_revision=NULL,preview=NULL,preview_hash=NULL WHERE id=d.id;
  ELSE
   IF d.approved_revision::text IS DISTINCT FROM j.input->>'revisionId' THEN RAISE EXCEPTION 'Approval changed' USING ERRCODE='22023'; END IF;
  END IF;
  UPDATE cv_builder_jobs SET state='COMPLETED',token=NULL,lease_until=NULL,result=p_args->'result' WHERE id=j.id;
  RETURN '{"ok":true}';
 END IF;
 IF p_action IN ('save','generate','export') THEN
  SELECT * INTO saved FROM cv_builder_requests WHERE user_id=p_user_id AND request_id=(p_args->>'requestId')::uuid;
  IF saved.request_id IS NOT NULL THEN
   IF saved.draft_id<>d.id OR saved.body IS DISTINCT FROM (p_args||jsonb_build_object('_action',p_action)) THEN RAISE EXCEPTION 'Request conflict' USING ERRCODE='23505'; END IF;
   RETURN saved.result;
  END IF;
 END IF;
 IF d.version IS DISTINCT FROM (p_args->>'expectedVersion')::integer THEN RAISE EXCEPTION 'Version changed' USING ERRCODE='22023'; END IF;
 IF p_action='save' THEN
  IF octet_length(p_args::text)>65536 THEN RAISE EXCEPTION 'Too large' USING ERRCODE='22023'; END IF;
  UPDATE cv_builder_drafts SET profile=p_args->'profile',selections=p_args->'selections',sections=p_args->'sections',version=version+1,
   preview=NULL,preview_hash=NULL,approved_revision=NULL WHERE id=d.id RETURNING * INTO d;
  value=to_jsonb(d);
 ELSIF p_action='preview' THEN
  UPDATE cv_builder_drafts SET preview=p_args->'payload',preview_hash=p_args->>'hash' WHERE id=d.id;
  RETURN jsonb_build_object('hash',p_args->>'hash','payload',p_args->'payload');
 ELSIF p_action='approve' THEN
  IF jsonb_array_length(d.sections)=0 THEN RAISE EXCEPTION 'Empty CV' USING ERRCODE='22023'; END IF;
  IF d.approved_revision IS NULL THEN
   rid=(p_args->>'revisionId')::uuid;
   INSERT INTO cv_builder_revisions VALUES(rid,d.id,d.version,jsonb_build_object('profile',d.profile,'sections',d.sections),p_args->>'contentHash');
   UPDATE cv_builder_drafts SET approved_revision=rid WHERE id=d.id RETURNING * INTO d;
  END IF;
  RETURN to_jsonb(d);
 ELSIF p_action IN ('generate','export') THEN
  IF (SELECT count(*) FROM cv_builder_jobs WHERE user_id=p_user_id AND state IN ('QUEUED','RUNNING'))>=2 THEN RAISE EXCEPTION 'Queue busy' USING ERRCODE='P0001'; END IF;
  IF p_action='generate' THEN
   IF d.preview IS NULL OR d.preview_hash IS DISTINCT FROM p_args->>'hash' THEN RAISE EXCEPTION 'Consent changed' USING ERRCODE='22023'; END IF;
   IF NOT coalesce((p_args->>'acceptPartial')::boolean,false) AND EXISTS(SELECT 1 FROM jsonb_array_elements(d.source->'repos') r WHERE r->>'state'<>'COMPLETED' OR coalesce((r->'scope'->>'limited')::boolean,true)) THEN RAISE EXCEPTION 'Accept partial required' USING ERRCODE='22023'; END IF;
   value=d.preview;
  ELSE
   IF d.approved_revision IS NULL THEN RAISE EXCEPTION 'Approval required' USING ERRCODE='22023'; END IF;
   SELECT document||jsonb_build_object('revisionId',id,'contentHash',content_hash,'templateVersion',1) INTO value FROM cv_builder_revisions WHERE id=d.approved_revision;
  END IF;
  INSERT INTO cv_builder_jobs(id,draft_id,user_id,kind,input_version,input,request_hash,object_key)
   VALUES((p_args->>'requestId')::uuid,d.id,p_user_id,p_action,d.version,value,md5(p_args::text),
    NULL) RETURNING * INTO j;
  value=jsonb_build_object('id',j.id,'state',j.state,'kind',j.kind);
 ELSE RAISE EXCEPTION 'Unknown action' USING ERRCODE='22023'; END IF;
 INSERT INTO cv_builder_requests VALUES(p_user_id,(p_args->>'requestId')::uuid,d.id,p_args||jsonb_build_object('_action',p_action),value);
 RETURN value;
END $$;
REVOKE ALL ON FUNCTION public.cv_builder_purge(uuid),public.cv_builder_source_purge(),public.cv_builder_check_source(text,uuid),public.cv_builder_operation(text,text,jsonb),public.cv_builder_purge_status(text) FROM PUBLIC,anon,authenticated;
GRANT EXECUTE ON FUNCTION public.cv_builder_operation(text,text,jsonb),public.cv_builder_check_source(text,uuid),public.cv_builder_purge_status(text) TO service_role;
NOTIFY pgrst,'reload schema';
COMMIT;
