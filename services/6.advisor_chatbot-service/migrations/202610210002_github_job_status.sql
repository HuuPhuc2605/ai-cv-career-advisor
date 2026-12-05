BEGIN;

CREATE FUNCTION public.advisor_github_job_status(p_user_id text,p_job_id uuid) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path=public,pg_temp AS $$
DECLARE value jsonb;
BEGIN
 PERFORM public.parser_lock_account(p_user_id);
 IF EXISTS(SELECT 1 FROM parser_deletions WHERE user_id=p_user_id) THEN
  RAISE EXCEPTION 'Account unavailable' USING ERRCODE='P0002';
 END IF;
 SELECT jsonb_build_object('id',j.id,'state',j.state,
  'usable',coalesce(c.connected AND c.expires_at>now() AND c.generation=j.connection_generation,false),
  'repos',coalesce((SELECT jsonb_agg(jsonb_build_object(
   'repositoryId',r->'repositoryId','name',r->'name','state',r->'state','sha',r->'sha','error',r->'error','scope',r->'scope')
   ORDER BY r->>'repositoryId') FROM jsonb_array_elements(j.repos) r),'[]'::jsonb)) INTO value
 FROM advisor_github_jobs j LEFT JOIN advisor_github_connections c ON c.user_id=j.user_id
 WHERE j.id=p_job_id AND j.user_id=p_user_id;
 IF value IS NULL THEN RAISE EXCEPTION 'Job unavailable' USING ERRCODE='P0002'; END IF;
 RETURN value;
END $$;

REVOKE ALL ON FUNCTION public.advisor_github_job_status(text,uuid) FROM PUBLIC,anon,authenticated;
GRANT EXECUTE ON FUNCTION public.advisor_github_job_status(text,uuid) TO service_role;
NOTIFY pgrst,'reload schema';
COMMIT;
