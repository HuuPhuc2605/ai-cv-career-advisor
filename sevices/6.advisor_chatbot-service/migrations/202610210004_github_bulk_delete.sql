BEGIN;

-- Delete only jobs owned by the authenticated user. NULL means all jobs;
-- a supplied list is validated in full before any rows are removed.
CREATE FUNCTION public.advisor_github_delete_jobs(p_user_id text,p_job_ids uuid[] DEFAULT NULL)
RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path=public,pg_temp AS $$
DECLARE deleted_count integer; requested_count integer;
BEGIN
 PERFORM public.parser_lock_account(p_user_id);
 IF EXISTS(SELECT 1 FROM public.parser_deletions WHERE user_id=p_user_id) THEN
  RAISE EXCEPTION 'Account unavailable' USING ERRCODE='P0002';
 END IF;

 IF p_job_ids IS NOT NULL THEN
  requested_count=cardinality(p_job_ids);
  IF requested_count NOT BETWEEN 1 AND 500 THEN
   RAISE EXCEPTION 'Invalid GitHub job selection' USING ERRCODE='22023';
  END IF;
  IF (SELECT count(DISTINCT item) FROM unnest(p_job_ids) AS ids(item))<>requested_count THEN
   RAISE EXCEPTION 'Duplicate GitHub job selection' USING ERRCODE='22023';
  END IF;
  IF (SELECT count(*) FROM public.advisor_github_jobs WHERE user_id=p_user_id AND id=ANY(p_job_ids))<>requested_count THEN
   RAISE EXCEPTION 'GitHub job unavailable' USING ERRCODE='P0002';
  END IF;
 END IF;

 DELETE FROM public.advisor_github_jobs
  WHERE user_id=p_user_id AND (p_job_ids IS NULL OR id=ANY(p_job_ids));
 GET DIAGNOSTICS deleted_count=ROW_COUNT;
 RETURN jsonb_build_object('deleted',deleted_count,'all',p_job_ids IS NULL);
END $$;

REVOKE ALL ON FUNCTION public.advisor_github_delete_jobs(text,uuid[]) FROM PUBLIC,anon,authenticated;
GRANT EXECUTE ON FUNCTION public.advisor_github_delete_jobs(text,uuid[]) TO service_role;
NOTIFY pgrst,'reload schema';
COMMIT;
