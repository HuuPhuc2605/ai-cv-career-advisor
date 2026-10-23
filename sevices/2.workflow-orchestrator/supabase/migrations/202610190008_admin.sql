-- Workflow owner; after User Admin002 and Matcher Admin005.
BEGIN;
CREATE FUNCTION public.workflow_admin_stats(p_actor uuid) RETURNS jsonb LANGUAGE plpgsql
 SECURITY DEFINER SET search_path='' AS $$
BEGIN
 PERFORM public.user_require_admin(p_actor);
 RETURN jsonb_build_object('workflows',(SELECT coalesce(jsonb_object_agg(current_state,c),'{}')
  FROM (SELECT current_state,count(*) c FROM public.workflows WHERE deleted_at IS NULL GROUP BY current_state) s));
END $$;
REVOKE ALL ON FUNCTION public.workflow_admin_stats(uuid) FROM PUBLIC,anon,authenticated;
GRANT EXECUTE ON FUNCTION public.workflow_admin_stats(uuid) TO service_role;

-- Prevent selecting a withdrawn source for a new workflow. Replays keep their pinned snapshot.
CREATE OR REPLACE FUNCTION public.workflow_reference_create(
 p_task_id text,p_user_id text,p_cv_revision_id text,p_reference_id text)
RETURNS jsonb LANGUAGE plpgsql SECURITY DEFINER SET search_path='' AS $$
DECLARE cv public.parser_revisions%ROWTYPE; inputs public.workflow_jd_inputs%ROWTYPE; reference public.matcher_catalog_versions%ROWTYPE;
BEGIN
 PERFORM public.parser_lock_account(p_user_id);
 SELECT * INTO inputs FROM public.workflow_jd_inputs WHERE task_id=p_task_id;
 IF FOUND THEN
  IF inputs.cv_revision_id<>p_cv_revision_id OR inputs.reference_id IS DISTINCT FROM p_reference_id OR NOT EXISTS(
   SELECT 1 FROM public.workflows WHERE id=p_task_id AND user_id=p_user_id AND deleted_at IS NULL) THEN
   RAISE EXCEPTION 'Request identity conflict' USING ERRCODE='23505'; END IF;
  RETURN jsonb_build_object('taskId',p_task_id);
 END IF;
 SELECT * INTO cv FROM public.parser_revisions WHERE id=p_cv_revision_id AND user_id=p_user_id AND confirmed;
 SELECT * INTO reference FROM public.matcher_catalog_versions WHERE id=p_reference_id AND review_status='approved'
  AND publication_status='published' FOR SHARE;
 IF cv.id IS NULL OR cv.data->>'documentType' IS DISTINCT FROM 'cv'
  OR EXISTS(SELECT 1 FROM public.parser_deletions WHERE user_id=p_user_id)
  OR NOT EXISTS(SELECT 1 FROM public.cvs WHERE id=cv.cv_id AND user_id=p_user_id AND deleted_at IS NULL)
  OR reference.id IS NULL THEN
  RAISE EXCEPTION 'Confirmed owned CV and published career required' USING ERRCODE='42501'; END IF;
 IF EXISTS(SELECT 1 FROM public.parser_revisions WHERE parent_id=cv.id) THEN
  RAISE EXCEPTION 'Revision superseded' USING ERRCODE='23505'; END IF;
 INSERT INTO public.workflows(id,user_id,cv_id,current_state,status) VALUES(p_task_id,p_user_id,cv.cv_id,'MATCHING','PROCESSING');
 INSERT INTO public.workflow_jd_inputs(task_id,cv_revision_id,reference_id) VALUES(p_task_id,cv.id,p_reference_id);
 INSERT INTO public.workflow_histories(task_id,from_state,to_state,event,triggered_by)
 VALUES(p_task_id,'PENDING','MATCHING','START','CAREER_REFERENCE');
 INSERT INTO public.workflow_outbox(event_key,routing_key,task_id,payload)
 VALUES(p_task_id||':reference:0','match.requested',p_task_id,
  jsonb_build_object('taskId',p_task_id,'userId',p_user_id,'attempt',0,'occurredAt',now()));
 RETURN jsonb_build_object('taskId',p_task_id);
END $$;
NOTIFY pgrst,'reload schema';
COMMIT;
