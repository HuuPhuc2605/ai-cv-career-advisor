-- Mock interview mode for advisor agent sessions (wave 2).
-- An interview is an agent session whose binding also carries {interview:{questionCount}}: at least one
-- confirmed CV is required, GitHub analyses and matching results stay optional, 3..10 questions.
-- Plain agent bindings are produced exactly as in 202612090001, so stored sessions keep matching.
BEGIN;
CREATE OR REPLACE FUNCTION public.advisor_agent_binding(p_user_id text,p_context jsonb) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path=public,pg_temp AS $$
DECLARE src jsonb:=coalesce(p_context->'sources','{}'::jsonb); cvs jsonb; tasks jsonb; jobs jsonb; binding jsonb; v text;
 iv jsonb:=p_context->'interview'; n int;
BEGIN
 IF EXISTS(SELECT 1 FROM parser_deletions WHERE user_id=p_user_id) THEN
  RAISE EXCEPTION 'Account unavailable' USING ERRCODE='P0002'; END IF;
 IF jsonb_typeof(src)<>'object' OR EXISTS(SELECT 1 FROM jsonb_object_keys(src) k WHERE k NOT IN ('cvRevisionIds','taskIds','githubJobIds')) THEN
  RAISE EXCEPTION 'Invalid context' USING ERRCODE='22023'; END IF;
 SELECT coalesce(jsonb_agg(DISTINCT x ORDER BY x),'[]') INTO cvs FROM jsonb_array_elements_text(coalesce(src->'cvRevisionIds','[]')) x;
 SELECT coalesce(jsonb_agg(DISTINCT x ORDER BY x),'[]') INTO tasks FROM jsonb_array_elements_text(coalesce(src->'taskIds','[]')) x;
 SELECT coalesce(jsonb_agg(DISTINCT x ORDER BY x),'[]') INTO jobs FROM jsonb_array_elements_text(coalesce(src->'githubJobIds','[]')) x;
 IF jsonb_array_length(cvs)>3 OR jsonb_array_length(tasks)>3 OR jsonb_array_length(jobs)>2
  OR jsonb_array_length(cvs)+jsonb_array_length(tasks)+jsonb_array_length(jobs)=0 THEN
  RAISE EXCEPTION 'Invalid context' USING ERRCODE='22023'; END IF;
 binding=jsonb_build_object('kind','agent','sources',jsonb_build_object('cvRevisionIds',cvs,'taskIds',tasks,'githubJobIds',jobs),'consentVersion',1);
 IF iv IS NOT NULL THEN
  IF jsonb_typeof(iv)<>'object' OR EXISTS(SELECT 1 FROM jsonb_object_keys(iv) k WHERE k<>'questionCount')
   OR jsonb_typeof(iv->'questionCount')<>'number' THEN
   RAISE EXCEPTION 'Invalid context' USING ERRCODE='22023'; END IF;
  n=(iv->>'questionCount')::numeric;
  IF n IS NULL OR (iv->>'questionCount')::numeric<>n OR n<3 OR n>10 OR jsonb_array_length(cvs)=0 THEN
   RAISE EXCEPTION 'Invalid context' USING ERRCODE='22023'; END IF;
  binding=binding||jsonb_build_object('interview',jsonb_build_object('questionCount',n));
 END IF;
 IF p_context ? 'consentVersion' THEN
  -- Stored session: the allowlist and interview length are fixed.
  IF p_context<>binding THEN RAISE EXCEPTION 'Context changed' USING ERRCODE='22023'; END IF;
  RETURN jsonb_build_object('binding',binding);
 END IF;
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
REVOKE ALL ON FUNCTION public.advisor_agent_binding(text,jsonb) FROM PUBLIC,anon,authenticated;
GRANT EXECUTE ON FUNCTION public.advisor_agent_binding(text,jsonb) TO service_role;
NOTIFY pgrst,'reload schema';
COMMIT;
