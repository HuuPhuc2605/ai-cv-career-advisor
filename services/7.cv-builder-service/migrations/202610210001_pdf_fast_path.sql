BEGIN;

-- Fetch and fence the export, draft, approval and source in one owner-scoped RPC.
-- Passing version/revision on the second call rechecks the same facts after storage IO.
CREATE FUNCTION public.cv_builder_pdf_metadata(
 p_user text,p_job uuid,p_version integer DEFAULT NULL,p_revision uuid DEFAULT NULL
) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path=public,pg_temp AS $$
DECLARE j cv_builder_jobs%ROWTYPE; d cv_builder_drafts%ROWTYPE;
BEGIN
 PERFORM public.parser_lock_account(p_user);
 SELECT * INTO j FROM cv_builder_jobs WHERE id=p_job AND user_id=p_user FOR UPDATE;
 IF j.id IS NULL THEN RAISE EXCEPTION 'Job unavailable' USING ERRCODE='P0002'; END IF;
 SELECT * INTO d FROM cv_builder_drafts WHERE id=j.draft_id AND user_id=p_user FOR UPDATE;
 IF d.id IS NULL OR d.deleted_at IS NOT NULL OR EXISTS(SELECT 1 FROM parser_deletions WHERE user_id=p_user) THEN
  RAISE EXCEPTION 'Draft unavailable' USING ERRCODE='P0002';
 END IF;
 IF j.kind<>'export' OR j.state<>'COMPLETED' OR j.input_version<>d.version OR d.approved_revision IS NULL
    OR d.approved_revision::text IS DISTINCT FROM j.input->>'revisionId' THEN
  RAISE EXCEPTION 'PDF unavailable or stale' USING ERRCODE='22023';
 END IF;
 IF p_version IS NOT NULL AND (d.version<>p_version OR d.approved_revision IS DISTINCT FROM p_revision) THEN
  RAISE EXCEPTION 'PDF revision changed' USING ERRCODE='22023';
 END IF;
 PERFORM public.cv_builder_check_source(p_user,d.id);
 IF j.object_key IS NULL THEN RAISE EXCEPTION 'PDF missing' USING ERRCODE='22023'; END IF;
 RETURN jsonb_build_object('draft_id',d.id,'github_job_id',d.github_job_id,'version',d.version,
  'approved_revision',d.approved_revision,'source',d.source,'object_key',j.object_key);
END $$;

CREATE FUNCTION public.cv_builder_job_status(p_user text,p_job uuid) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path=public,pg_temp AS $$
DECLARE value jsonb;
BEGIN
 PERFORM public.parser_lock_account(p_user);
 IF EXISTS(SELECT 1 FROM parser_deletions WHERE user_id=p_user) THEN
  RAISE EXCEPTION 'Account unavailable' USING ERRCODE='P0002';
 END IF;
 SELECT jsonb_build_object('id',j.id,'state',j.state,'kind',j.kind,'input_version',j.input_version,
  'error_code',j.error_code) INTO value
 FROM cv_builder_jobs j JOIN cv_builder_drafts d ON d.id=j.draft_id AND d.user_id=p_user
 WHERE j.id=p_job AND j.user_id=p_user AND d.deleted_at IS NULL;
 IF value IS NULL THEN RAISE EXCEPTION 'Job unavailable' USING ERRCODE='P0002'; END IF;
 RETURN value;
END $$;

REVOKE ALL ON FUNCTION public.cv_builder_pdf_metadata(text,uuid,integer,uuid) FROM PUBLIC,anon,authenticated;
REVOKE ALL ON FUNCTION public.cv_builder_job_status(text,uuid) FROM PUBLIC,anon,authenticated;
GRANT EXECUTE ON FUNCTION public.cv_builder_pdf_metadata(text,uuid,integer,uuid) TO service_role;
GRANT EXECUTE ON FUNCTION public.cv_builder_job_status(text,uuid) TO service_role;
NOTIFY pgrst,'reload schema';
COMMIT;
