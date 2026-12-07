-- Adds where brokers/databases are applied (applications: per skill, areas with file evidence) to the
-- CV Builder project evidence. Same conditions as 202612070002; advisor_builder_evidence is unchanged.
BEGIN;
CREATE OR REPLACE FUNCTION public.advisor_builder_project_evidence(p_user_id text,p_job_id uuid) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path=public,pg_temp AS $$
DECLARE j advisor_github_jobs%ROWTYPE; repos jsonb;
BEGIN
 SELECT * INTO j FROM advisor_github_jobs WHERE id=p_job_id AND user_id=p_user_id;
 IF j.id IS NULL OR j.state NOT IN ('REVIEW','COMPLETED') OR EXISTS(SELECT 1 FROM parser_deletions WHERE user_id=p_user_id)
  OR NOT EXISTS(SELECT 1 FROM advisor_github_connections c WHERE c.user_id=p_user_id AND c.connected AND c.expires_at>now() AND c.generation=j.connection_generation) THEN
  RAISE EXCEPTION 'Source unavailable' USING ERRCODE='P0002'; END IF;
 SELECT jsonb_agg(jsonb_build_object('repositoryId',r->'repositoryId','name',r->'name','sha',r->'sha','state',r->'state',
  'project',r->'project','resources',coalesce(r->'resources','{"httpRoutes":false,"items":[]}'::jsonb),
  'applications',coalesce(r->'applications','{}'::jsonb),
  'findings',coalesce((SELECT jsonb_agg(jsonb_build_object('id',f->'id','skill',f->'skill','level',f->'level',
      'path',f->'path','locations',coalesce(f->'locations','[]'::jsonb)))
    FROM jsonb_array_elements(coalesce(r->'findings','[]')) f),'[]'::jsonb)) ORDER BY (r->>'repositoryId')::bigint) INTO repos
 FROM jsonb_array_elements(j.repos) r;
 RETURN jsonb_build_object('schemaVersion',1,'jobId',j.id,'repos',coalesce(repos,'[]'::jsonb));
END $$;
REVOKE ALL ON FUNCTION public.advisor_builder_project_evidence(text,uuid) FROM PUBLIC,anon,authenticated;
GRANT EXECUTE ON FUNCTION public.advisor_builder_project_evidence(text,uuid) TO service_role;
NOTIFY pgrst,'reload schema';
COMMIT;
