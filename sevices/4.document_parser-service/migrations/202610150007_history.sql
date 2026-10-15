-- Parser-owned display metadata and immutable extraction reads. No AI calls.
BEGIN;
ALTER TABLE public.cvs ADD COLUMN IF NOT EXISTS original_filename text;
CREATE INDEX IF NOT EXISTS parser_history_owner ON public.cvs(user_id,uploaded_at DESC,id DESC) WHERE deleted_at IS NULL;
CREATE INDEX IF NOT EXISTS parser_history_jobs ON public.parser_jobs(user_id,cv_id,created_at DESC,id DESC);
CREATE OR REPLACE FUNCTION public.parser_history(p_user_id text,p_args jsonb)
RETURNS jsonb LANGUAGE plpgsql SECURITY DEFINER SET search_path=public,pg_temp AS $$
DECLARE doc cvs%ROWTYPE; j parser_jobs%ROWTYPE; rev parser_revisions%ROWTYPE; items jsonb;
 n integer:=coalesce((p_args->>'limit')::integer,20); last_row jsonb; more boolean;
BEGIN
 IF n<1 OR n>50 THEN RAISE EXCEPTION 'Invalid limit' USING ERRCODE='22023'; END IF;
 IF EXISTS(SELECT 1 FROM parser_deletions WHERE user_id=p_user_id) THEN
  RAISE EXCEPTION 'History unavailable' USING ERRCODE='P0002'; END IF;
 IF p_args->>'operation'='filename' THEN
  UPDATE cvs SET original_filename=p_args->>'filename' WHERE id=p_args->>'cvId' AND user_id=p_user_id
   AND deleted_at IS NULL AND original_filename IS NULL;
  RETURN '{}'::jsonb;
 END IF;
 IF p_args->>'operation'='health' THEN RETURN '{"status":"ready","contractVersion":1}'::jsonb; END IF;
 IF p_args->>'operation'='revision' THEN
  SELECT r.* INTO rev FROM parser_revisions r JOIN cvs c ON c.id=r.cv_id
   WHERE r.id=p_args->>'revisionId' AND r.user_id=p_user_id AND c.user_id=p_user_id AND c.deleted_at IS NULL;
  IF rev.id IS NULL THEN RAISE EXCEPTION 'Revision unavailable' USING ERRCODE='P0002'; END IF;
  RETURN jsonb_build_object('revisionId',rev.id,'cvId',rev.cv_id,'parentId',rev.parent_id,'confirmed',rev.confirmed,
   'createdAt',rev.created_at,'data',rev.data,'superseded',EXISTS(SELECT 1 FROM parser_revisions WHERE parent_id=rev.id));
 END IF;
 IF p_args->>'operation'='extraction' THEN
  SELECT * INTO doc FROM cvs WHERE id=p_args->>'cvId' AND user_id=p_user_id AND deleted_at IS NULL;
  SELECT * INTO j FROM parser_jobs WHERE id=p_args->>'jobId' AND cv_id=doc.id AND user_id=p_user_id;
  IF doc.id IS NULL OR j.id IS NULL THEN RAISE EXCEPTION 'Extraction unavailable' USING ERRCODE='P0002'; END IF;
  -- The newest saved edit is explicit; never substitute it for the extracted result.
  WITH RECURSIVE chain AS (
   SELECT r.*,1 depth FROM parser_revisions r WHERE r.parent_id=j.id AND r.cv_id=doc.id AND r.user_id=p_user_id
   UNION ALL SELECT r.*,chain.depth+1 FROM parser_revisions r JOIN chain ON r.parent_id=chain.id
    WHERE r.cv_id=doc.id AND r.user_id=p_user_id AND chain.depth<100
  ) SELECT id INTO rev.id FROM chain ORDER BY depth DESC LIMIT 1;
  RETURN jsonb_build_object('cvId',doc.id,'filename',coalesce(doc.original_filename,upper(doc.document_type)||' · '||right(doc.id,8)),
   'documentType',doc.document_type,'jobId',j.id,'taskId',j.task_id,'attempt',j.attempt,'state',j.state,
   'createdAt',j.created_at,'result',j.result,'latestRevisionId',rev.id);
 END IF;
 IF p_args->>'operation'='extractions' THEN
  SELECT * INTO doc FROM cvs WHERE id=p_args->>'cvId' AND user_id=p_user_id AND deleted_at IS NULL;
  IF doc.id IS NULL THEN RAISE EXCEPTION 'Document unavailable' USING ERRCODE='P0002'; END IF;
  SELECT coalesce(jsonb_agg(to_jsonb(x) ORDER BY x."createdAt" DESC,x."jobId" DESC),'[]') INTO items FROM (
   SELECT id "jobId",task_id "taskId",state,attempt,created_at "createdAt" FROM parser_jobs
   WHERE cv_id=doc.id AND user_id=p_user_id AND (p_args->>'cursorTime' IS NULL OR
    (created_at,id)<((p_args->>'cursorTime')::timestamptz,p_args->>'cursorId'))
   ORDER BY created_at DESC,id DESC LIMIT n+1
  ) x;
 ELSE
  SELECT coalesce(jsonb_agg(to_jsonb(x) ORDER BY x."createdAt" DESC,x."cvId" DESC),'[]') INTO items FROM (
   SELECT c.id "cvId",coalesce(c.original_filename,upper(c.document_type)||' · '||right(c.id,8)) filename,
    c.document_type "documentType",c.uploaded_at "createdAt",coalesce(latest_job.state,'UPLOADED') state,latest_job.id "jobId",latest_job.task_id "taskId"
   FROM cvs c LEFT JOIN LATERAL (SELECT id,task_id,state FROM parser_jobs WHERE cv_id=c.id AND user_id=p_user_id
    ORDER BY created_at DESC,id DESC LIMIT 1) latest_job ON true
   WHERE c.user_id=p_user_id AND c.deleted_at IS NULL
    AND (p_args->>'type' IS NULL OR c.document_type=p_args->>'type')
    AND (p_args->>'status' IS NULL OR coalesce(latest_job.state,'UPLOADED')=p_args->>'status')
    AND (coalesce(p_args->>'q','')='' OR position(lower(p_args->>'q') in lower(coalesce(c.original_filename,c.id)))>0)
    AND (p_args->>'cursorTime' IS NULL OR (c.uploaded_at,c.id)<((p_args->>'cursorTime')::timestamptz,p_args->>'cursorId'))
   ORDER BY c.uploaded_at DESC,c.id DESC LIMIT n+1
  ) x;
 END IF;
 more=jsonb_array_length(items)>n;
 IF more THEN items=items-n; END IF;
 last_row=items->(jsonb_array_length(items)-1);
 RETURN jsonb_build_object('items',items,'next',CASE WHEN more THEN jsonb_build_object('time',last_row->>'createdAt',
  'id',coalesce(last_row->>'cvId',last_row->>'jobId')) ELSE NULL END);
END $$;
REVOKE ALL ON FUNCTION public.parser_history(text,jsonb) FROM PUBLIC,anon,authenticated;
GRANT EXECUTE ON FUNCTION public.parser_history(text,jsonb) TO service_role;
NOTIFY pgrst,'reload schema';
COMMIT;
