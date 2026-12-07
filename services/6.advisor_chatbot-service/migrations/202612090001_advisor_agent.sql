-- Advisor agent sessions: the user picks which sources the agent may read (consent by allowlist).
-- The binding stores only owner-checked ids. Read-only tools fetch data per turn through the existing
-- owner-bound functions (advisor_context for cv/matching, advisor_builder_project_evidence for GitHub)
-- and refuse any id outside this binding. Other context kinds are unchanged.
BEGIN;
CREATE OR REPLACE FUNCTION public.advisor_agent_binding(p_user_id text,p_context jsonb) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path=public,pg_temp AS $$
DECLARE src jsonb:=coalesce(p_context->'sources','{}'::jsonb); cvs jsonb; tasks jsonb; jobs jsonb; binding jsonb; v text;
BEGIN
 IF EXISTS(SELECT 1 FROM parser_deletions WHERE user_id=p_user_id) THEN
  RAISE EXCEPTION 'Account unavailable' USING ERRCODE='P0002'; END IF;
 IF jsonb_typeof(src)<>'object' OR EXISTS(SELECT 1 FROM jsonb_object_keys(src) k WHERE k NOT IN ('cvRevisionIds','taskIds','githubJobIds')) THEN
  RAISE EXCEPTION 'Invalid context' USING ERRCODE='22023'; END IF;
 -- Normalize: distinct, sorted string ids; bounded counts.
 SELECT coalesce(jsonb_agg(DISTINCT x ORDER BY x),'[]') INTO cvs FROM jsonb_array_elements_text(coalesce(src->'cvRevisionIds','[]')) x;
 SELECT coalesce(jsonb_agg(DISTINCT x ORDER BY x),'[]') INTO tasks FROM jsonb_array_elements_text(coalesce(src->'taskIds','[]')) x;
 SELECT coalesce(jsonb_agg(DISTINCT x ORDER BY x),'[]') INTO jobs FROM jsonb_array_elements_text(coalesce(src->'githubJobIds','[]')) x;
 IF jsonb_array_length(cvs)>3 OR jsonb_array_length(tasks)>3 OR jsonb_array_length(jobs)>2
  OR jsonb_array_length(cvs)+jsonb_array_length(tasks)+jsonb_array_length(jobs)=0 THEN
  RAISE EXCEPTION 'Invalid context' USING ERRCODE='22023'; END IF;
 binding=jsonb_build_object('kind','agent','sources',jsonb_build_object('cvRevisionIds',cvs,'taskIds',tasks,'githubJobIds',jobs),'consentVersion',1);
 IF p_context ? 'consentVersion' THEN
  -- Stored session: the allowlist is fixed. A source deleted later is reported by its tool,
  -- not by failing the whole session.
  IF p_context<>binding THEN RAISE EXCEPTION 'Context changed' USING ERRCODE='22023'; END IF;
  RETURN jsonb_build_object('binding',binding);
 END IF;
 -- New session: every source must belong to the user and be usable now.
 FOR v IN SELECT jsonb_array_elements_text(cvs) LOOP
  PERFORM public.advisor_context_base(p_user_id,jsonb_build_object('kind','cv','cvRevisionId',v)); END LOOP;
 FOR v IN SELECT jsonb_array_elements_text(tasks) LOOP
  PERFORM public.advisor_context_base(p_user_id,jsonb_build_object('kind','matching','taskId',v)); END LOOP;
 FOR v IN SELECT jsonb_array_elements_text(jobs) LOOP
  IF NOT EXISTS(SELECT 1 FROM advisor_github_jobs j WHERE j.id::text=v AND j.user_id=p_user_id AND j.state IN ('REVIEW','COMPLETED')
   AND EXISTS(SELECT 1 FROM advisor_github_connections c WHERE c.user_id=p_user_id AND c.connected AND c.expires_at>now() AND c.generation=j.connection_generation)) THEN
   RAISE EXCEPTION 'GitHub source unavailable' USING ERRCODE='P0002'; END IF;
 END LOOP;
 RETURN jsonb_build_object('binding',binding);
END $$;

CREATE OR REPLACE FUNCTION public.advisor_context(p_user_id text,p_context jsonb) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path=public,pg_temp AS $$
DECLARE j advisor_github_jobs%ROWTYPE; binding jsonb;
BEGIN
 IF p_context->>'kind'='agent' THEN RETURN public.advisor_agent_binding(p_user_id,p_context); END IF;
 IF p_context->>'kind'<>'github' THEN RETURN public.advisor_context_base(p_user_id,p_context); END IF;
 SELECT * INTO j FROM advisor_github_jobs WHERE id=(p_context->>'githubJobId')::uuid AND user_id=p_user_id;
 IF j.id IS NULL OR j.state<>'COMPLETED' OR NOT EXISTS(SELECT 1 FROM advisor_github_connections c WHERE c.user_id=p_user_id AND c.connected AND c.expires_at>now() AND c.generation=j.connection_generation) THEN
  RAISE EXCEPTION 'GitHub source unavailable' USING ERRCODE='P0002'; END IF;
 PERFORM public.advisor_context_base(p_user_id,jsonb_build_object('kind','cv','cvRevisionId',j.cv_revision_id));
 binding=jsonb_build_object('kind','github','githubJobId',j.id,'consentHash',j.approved_hash);
 IF p_context ? 'consentHash' AND p_context<>binding THEN RAISE EXCEPTION 'Consent changed' USING ERRCODE='22023'; END IF;
 RETURN jsonb_build_object('binding',binding,'github',j.preview);
END $$;
REVOKE ALL ON FUNCTION public.advisor_agent_binding(text,jsonb),public.advisor_context(text,jsonb) FROM PUBLIC,anon,authenticated;
GRANT EXECUTE ON FUNCTION public.advisor_agent_binding(text,jsonb),public.advisor_context(text,jsonb) TO service_role;
NOTIFY pgrst,'reload schema';
COMMIT;
