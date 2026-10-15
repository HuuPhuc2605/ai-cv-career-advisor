-- Read-only history; Parser owns document/revision writes, Workflow owns progress.
BEGIN;
CREATE INDEX IF NOT EXISTS matcher_history_owner ON public.workflows(user_id,started_at DESC,id DESC) WHERE deleted_at IS NULL;
CREATE OR REPLACE FUNCTION public.matcher_history(p_user_id text,p_args jsonb)
RETURNS jsonb LANGUAGE plpgsql SECURITY DEFINER SET search_path=public,pg_temp AS $$
DECLARE items jsonb; entry jsonb; n integer:=coalesce((p_args->>'limit')::integer,20); more boolean; last_row jsonb;
BEGIN
 IF n<1 OR n>50 THEN RAISE EXCEPTION 'Invalid limit' USING ERRCODE='22023'; END IF;
 IF EXISTS(SELECT 1 FROM parser_deletions WHERE user_id=p_user_id) THEN
  RAISE EXCEPTION 'History unavailable' USING ERRCODE='P0002'; END IF;
 SELECT coalesce(jsonb_agg(to_jsonb(x) ORDER BY x."createdAt" DESC,x."taskId" DESC),'[]') INTO items FROM (
  SELECT w.id "taskId",w.started_at "createdAt",c.id "cvId",
   coalesce(c.original_filename,'CV · '||right(c.id,8)) filename,
   CASE WHEN i.jd_revision_id IS NULL THEN 'career_reference' ELSE 'specific_jd' END mode,
   coalesce(jd.original_filename,cat.title,'JD · '||right(jd.id,8)) target,
   i.cv_revision_id "cvRevisionId",i.jd_revision_id "jdRevisionId",i.reference_id "referenceId",
   CASE WHEN w.current_state IN('FAILED','CANCELLED') THEN w.current_state
    WHEN r.attempt=w.retry_count THEN r.state ELSE 'PENDING' END state,
   CASE WHEN r.attempt=w.retry_count AND r.state='COMPLETED' THEN r.result->'score' END score
  FROM workflows w JOIN workflow_jd_inputs i ON i.task_id=w.id
   JOIN parser_revisions cv ON cv.id=i.cv_revision_id AND cv.user_id=p_user_id
   JOIN cvs c ON c.id=cv.cv_id AND c.user_id=p_user_id AND c.deleted_at IS NULL
   LEFT JOIN parser_revisions jr ON jr.id=i.jd_revision_id AND jr.user_id=p_user_id
   LEFT JOIN cvs jd ON jd.id=jr.cv_id AND jd.user_id=p_user_id AND jd.deleted_at IS NULL
   LEFT JOIN matcher_catalog_versions cat ON cat.id=i.reference_id
   LEFT JOIN matcher_jd_runs r ON r.task_id=w.id
  WHERE w.user_id=p_user_id AND w.deleted_at IS NULL
   AND (i.jd_revision_id IS NULL OR jd.id IS NOT NULL)
   AND (p_args->>'taskId' IS NULL OR w.id=p_args->>'taskId')
   AND (p_args->>'mode' IS NULL OR (CASE WHEN i.jd_revision_id IS NULL THEN 'career_reference' ELSE 'specific_jd' END)=p_args->>'mode')
   AND (p_args->>'status' IS NULL OR (CASE WHEN w.current_state IN('FAILED','CANCELLED') THEN w.current_state
    WHEN r.attempt=w.retry_count THEN r.state ELSE 'PENDING' END)=p_args->>'status')
   AND (p_args->>'cursorTime' IS NULL OR (w.started_at,w.id)<((p_args->>'cursorTime')::timestamptz,p_args->>'cursorId'))
  ORDER BY w.started_at DESC,w.id DESC LIMIT n+1
 ) x;
 IF p_args->>'taskId' IS NOT NULL THEN
  entry=items->0;
  IF entry IS NULL THEN RAISE EXCEPTION 'Match unavailable' USING ERRCODE='P0002'; END IF;
  RETURN entry||jsonb_build_object('match',public.matcher_jd_read(p_args->>'taskId',p_user_id));
 END IF;
 more=jsonb_array_length(items)>n;
 IF more THEN items=items-n; END IF;
 last_row=items->(jsonb_array_length(items)-1);
 RETURN jsonb_build_object('items',items,'next',CASE WHEN more THEN jsonb_build_object('time',last_row->>'createdAt','id',last_row->>'taskId') ELSE NULL END);
END $$;
REVOKE ALL ON FUNCTION public.matcher_history(text,jsonb) FROM PUBLIC,anon,authenticated;
GRANT EXECUTE ON FUNCTION public.matcher_history(text,jsonb) TO service_role;
NOTIFY pgrst,'reload schema';
COMMIT;
