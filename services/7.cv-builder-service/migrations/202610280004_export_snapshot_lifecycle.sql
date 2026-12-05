BEGIN;

-- Export creation and completion use the approved immutable revision. They do
-- not pass through the live source fence used by CV generation.
CREATE OR REPLACE FUNCTION public.cv_builder_create_export_snapshot(
  p_user_id text, p_draft uuid, p_expected_version integer, p_request_id uuid
) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path=public,pg_temp AS $$
DECLARE
  d cv_builder_drafts%ROWTYPE;
  j cv_builder_jobs%ROWTYPE;
  saved cv_builder_requests%ROWTYPE;
  value jsonb;
  body jsonb := jsonb_build_object('_action','export_snapshot','expectedVersion',p_expected_version,'requestId',p_request_id);
BEGIN
  PERFORM public.parser_lock_account(p_user_id);
  IF EXISTS(SELECT 1 FROM parser_deletions WHERE user_id=p_user_id) THEN RAISE EXCEPTION 'Account deleted' USING ERRCODE='P0002'; END IF;
  SELECT * INTO d FROM cv_builder_drafts WHERE id=p_draft AND user_id=p_user_id AND deleted_at IS NULL FOR UPDATE;
  IF d.id IS NULL THEN RAISE EXCEPTION 'Draft missing' USING ERRCODE='P0002'; END IF;
  SELECT * INTO saved FROM cv_builder_requests WHERE user_id=p_user_id AND request_id=p_request_id;
  IF saved.request_id IS NOT NULL THEN
    IF saved.draft_id<>p_draft OR saved.body IS DISTINCT FROM body THEN RAISE EXCEPTION 'Request conflict' USING ERRCODE='23505'; END IF;
    RETURN saved.result;
  END IF;
  IF d.version IS DISTINCT FROM p_expected_version THEN RAISE EXCEPTION 'Version changed' USING ERRCODE='22023'; END IF;
  IF d.approved_revision IS NULL THEN RAISE EXCEPTION 'Approval required' USING ERRCODE='22023'; END IF;
  IF (SELECT count(*) FROM cv_builder_jobs WHERE user_id=p_user_id AND state IN ('QUEUED','RUNNING'))>=2 THEN RAISE EXCEPTION 'Queue busy' USING ERRCODE='P0001'; END IF;
  SELECT document||jsonb_build_object('revisionId',id,'contentHash',content_hash,'templateVersion',1)
    INTO value FROM cv_builder_revisions WHERE id=d.approved_revision;
  IF value IS NULL THEN RAISE EXCEPTION 'Approval snapshot missing' USING ERRCODE='22023'; END IF;
  INSERT INTO cv_builder_jobs(id,draft_id,user_id,kind,input_version,input,request_hash,object_key)
    VALUES(p_request_id,d.id,p_user_id,'export',d.version,value,md5(body::text),NULL) RETURNING * INTO j;
  value=jsonb_build_object('id',j.id,'state',j.state,'kind',j.kind);
  INSERT INTO cv_builder_requests(user_id,request_id,draft_id,body,result) VALUES(p_user_id,p_request_id,d.id,body,value);
  RETURN value;
END $$;

CREATE OR REPLACE FUNCTION public.cv_builder_finish_export_snapshot(
  p_user text, p_job uuid, p_token uuid, p_result jsonb
) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path=public,pg_temp AS $$
DECLARE j cv_builder_jobs%ROWTYPE; d cv_builder_drafts%ROWTYPE;
BEGIN
  PERFORM public.parser_lock_account(p_user);
  SELECT * INTO j FROM cv_builder_jobs WHERE id=p_job AND user_id=p_user FOR UPDATE;
  IF j.id IS NULL THEN RAISE EXCEPTION 'Job missing' USING ERRCODE='P0002'; END IF;
  SELECT * INTO d FROM cv_builder_drafts WHERE id=j.draft_id AND user_id=p_user FOR UPDATE;
  IF d.id IS NULL OR d.deleted_at IS NOT NULL THEN RAISE EXCEPTION 'Draft missing' USING ERRCODE='P0002'; END IF;
  IF j.kind<>'export' OR j.state<>'RUNNING' OR j.token IS DISTINCT FROM p_token
     OR j.lease_until<=clock_timestamp() OR j.input_version<>d.version
     OR d.approved_revision IS NULL OR d.approved_revision::text IS DISTINCT FROM j.input->>'revisionId' THEN
    RAISE EXCEPTION 'Lease/input changed' USING ERRCODE='22023';
  END IF;
  UPDATE cv_builder_jobs SET state='COMPLETED',token=NULL,lease_until=NULL,result=p_result WHERE id=j.id;
  RETURN jsonb_build_object('ok',true);
END $$;

REVOKE ALL ON FUNCTION public.cv_builder_create_export_snapshot(text,uuid,integer,uuid),
  public.cv_builder_finish_export_snapshot(text,uuid,uuid,jsonb) FROM PUBLIC,anon,authenticated;
GRANT EXECUTE ON FUNCTION public.cv_builder_create_export_snapshot(text,uuid,integer,uuid),
  public.cv_builder_finish_export_snapshot(text,uuid,uuid,jsonb) TO service_role;

NOTIFY pgrst,'reload schema';
COMMIT;
