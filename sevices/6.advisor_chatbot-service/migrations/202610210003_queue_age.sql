BEGIN;

CREATE FUNCTION public.advisor_github_queue_age(p_user_id text,p_job_id uuid) RETURNS bigint
LANGUAGE plpgsql SECURITY DEFINER SET search_path=public,pg_temp AS $$
DECLARE age_ms bigint;
BEGIN
 SELECT greatest(0,floor(extract(epoch FROM (clock_timestamp()-created_at))*1000))::bigint INTO age_ms
 FROM advisor_github_jobs WHERE id=p_job_id AND user_id=p_user_id AND state IN ('QUEUED','RUNNING');
 IF age_ms IS NULL THEN RAISE EXCEPTION 'Job unavailable' USING ERRCODE='P0002'; END IF;
 RETURN age_ms;
END $$;

REVOKE ALL ON FUNCTION public.advisor_github_queue_age(text,uuid) FROM PUBLIC,anon,authenticated;
GRANT EXECUTE ON FUNCTION public.advisor_github_queue_age(text,uuid) TO service_role;
NOTIFY pgrst,'reload schema';
COMMIT;
