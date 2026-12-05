BEGIN;
ALTER TABLE public.advisor_github_jobs ALTER COLUMN cv_revision_id DROP NOT NULL;
ALTER TABLE public.advisor_github_jobs ALTER COLUMN cv DROP NOT NULL;
ALTER FUNCTION public.advisor_github(text,text,jsonb) RENAME TO advisor_github_v1;
CREATE FUNCTION public.advisor_github(p_user_id text,p_action text,p_args jsonb DEFAULT '{}') RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path=public,pg_temp AS $$
DECLARE c advisor_github_connections%ROWTYPE; j advisor_github_jobs%ROWTYPE; items jsonb; pending jsonb;
BEGIN
 IF p_action NOT IN ('create','claim','retry','progress','preview','begin_send','finish','fail') THEN
  items=public.advisor_github_v1(p_user_id,p_action,p_args);
  IF p_action IN ('delete','disconnect') AND to_regprocedure('public.cv_builder_purge_status(text)') IS NOT NULL THEN
   EXECUTE 'SELECT public.cv_builder_purge_status($1)' INTO pending USING p_user_id;
   items=items||pending;
  END IF;
  RETURN items;
 END IF;
 PERFORM public.parser_lock_account(p_user_id);
 IF EXISTS(SELECT 1 FROM parser_deletions WHERE user_id=p_user_id) THEN RAISE EXCEPTION 'Account unavailable' USING ERRCODE='P0002'; END IF;
 SELECT * INTO c FROM advisor_github_connections WHERE user_id=p_user_id FOR UPDATE;
 SELECT * INTO j FROM advisor_github_jobs WHERE id=(p_args->>'id')::uuid FOR UPDATE;
 IF (p_action='create' AND p_args->>'cvRevisionId' IS NOT NULL) OR (j.id IS NOT NULL AND j.cv_revision_id IS NOT NULL) THEN
  RETURN public.advisor_github_v1(p_user_id,p_action,p_args);
 END IF;
 IF NOT coalesce(c.connected AND c.expires_at>now(),false) THEN RAISE EXCEPTION 'Connection unavailable' USING ERRCODE='P0002'; END IF;
 IF p_action='create' THEN
  IF j.id IS NOT NULL THEN
   IF j.user_id<>p_user_id OR j.repos IS DISTINCT FROM p_args->'repos' THEN RAISE EXCEPTION 'Conflict' USING ERRCODE='23505'; END IF;
   RETURN jsonb_build_object('id',j.id);
  END IF;
  IF c.generation::text IS DISTINCT FROM p_args->>'connectionGeneration' OR jsonb_array_length(p_args->'repos') NOT BETWEEN 1 AND 3
   OR (SELECT count(*) FROM advisor_github_jobs WHERE user_id=p_user_id AND state IN ('QUEUED','RUNNING','GENERATING'))>=2 THEN
   RAISE EXCEPTION 'Input or queue conflict' USING ERRCODE='22023'; END IF;
  INSERT INTO advisor_github_jobs(id,user_id,connection_generation,cv_revision_id,cv,repos,state,generation)
   VALUES((p_args->>'id')::uuid,p_user_id,c.generation,NULL,NULL,p_args->'repos','QUEUED',(p_args->>'generation')::uuid);
  RETURN jsonb_build_object('id',p_args->>'id');
 END IF;
 IF j.id IS NULL OR j.user_id<>p_user_id THEN RAISE EXCEPTION 'Job unavailable' USING ERRCODE='P0002'; END IF;
 IF j.connection_generation<>c.generation THEN RAISE EXCEPTION 'Connection changed' USING ERRCODE='22023'; END IF;
 IF p_action='claim' THEN
  IF j.state<>'QUEUED' AND NOT(j.state='RUNNING' AND j.lease_until<clock_timestamp()) THEN RAISE EXCEPTION 'Busy' USING ERRCODE='P0001'; END IF;
  UPDATE advisor_github_jobs SET state='RUNNING',token=(p_args->>'token')::uuid,lease_until=clock_timestamp()+interval '150 seconds' WHERE id=j.id RETURNING * INTO j;
  RETURN to_jsonb(j);
 ELSIF p_action='progress' THEN
  IF j.state<>'RUNNING' OR j.token::text IS DISTINCT FROM p_args->>'token' OR j.lease_until<=clock_timestamp() THEN RAISE EXCEPTION 'Lease lost' USING ERRCODE='P0001'; END IF;
  UPDATE advisor_github_jobs SET repos=p_args->'repos',state=CASE WHEN p_args->>'done'='true' THEN 'REVIEW' ELSE 'RUNNING' END WHERE id=j.id;
 ELSIF p_action='retry' THEN
  IF j.state NOT IN ('REVIEW','STOPPED') THEN RAISE EXCEPTION 'Busy' USING ERRCODE='P0001'; END IF;
  SELECT jsonb_agg(CASE WHEN r->>'repositoryId'=p_args->>'repositoryId' AND r->>'state'='FAILED' THEN r||'{"state":"QUEUED"}'::jsonb ELSE r END) INTO items FROM jsonb_array_elements(j.repos) r;
  UPDATE advisor_github_jobs SET repos=items,state='QUEUED',generation=(p_args->>'generation')::uuid WHERE id=j.id;
 ELSE RAISE EXCEPTION 'Repo-only jobs use CV Builder' USING ERRCODE='22023';
 END IF;
 RETURN '{"ok":true}';
END $$;

-- Owner/version read contract, called again by Builder under account lock before commit.
CREATE FUNCTION public.advisor_builder_evidence(p_user_id text,p_job_id uuid) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path=public,pg_temp AS $$
DECLARE j advisor_github_jobs%ROWTYPE; repos jsonb;
BEGIN
 PERFORM public.parser_lock_account(p_user_id);
 SELECT * INTO j FROM advisor_github_jobs WHERE id=p_job_id AND user_id=p_user_id;
 IF j.id IS NULL OR j.state NOT IN ('REVIEW','COMPLETED') OR EXISTS(SELECT 1 FROM parser_deletions WHERE user_id=p_user_id)
  OR NOT EXISTS(SELECT 1 FROM advisor_github_connections c WHERE c.user_id=p_user_id AND c.connected AND c.expires_at>now() AND c.generation=j.connection_generation) THEN
  RAISE EXCEPTION 'Source unavailable' USING ERRCODE='P0002'; END IF;
 SELECT jsonb_agg(jsonb_build_object('repositoryId',r->'repositoryId','sha',r->'sha','state',r->'state','scope',r->'scope',
  'findings',coalesce((SELECT jsonb_agg(jsonb_build_object('id',f->'id','skill',f->'skill','level',f->'level'))
    FROM jsonb_array_elements(coalesce(r->'findings','[]')) f),'[]'::jsonb)) ORDER BY r->>'repositoryId') INTO repos FROM jsonb_array_elements(j.repos) r;
 RETURN jsonb_build_object('schemaVersion',1,'jobId',j.id,'generation',j.generation,'connectionGeneration',j.connection_generation,'repos',repos);
END $$;
REVOKE ALL ON FUNCTION public.advisor_github(text,text,jsonb),public.advisor_github_v1(text,text,jsonb),public.advisor_builder_evidence(text,uuid) FROM PUBLIC,anon,authenticated;
GRANT EXECUTE ON FUNCTION public.advisor_github(text,text,jsonb),public.advisor_builder_evidence(text,uuid) TO service_role;
NOTIFY pgrst,'reload schema';
COMMIT;
