BEGIN;
CREATE TABLE public.advisor_github_connections (
 user_id text PRIMARY KEY, generation uuid NOT NULL, github_id bigint, login text,
 credential text, expires_at timestamptz, connected boolean NOT NULL DEFAULT false
);
CREATE TABLE public.advisor_github_oauth (
 state_hash text PRIMARY KEY, user_id text NOT NULL, verifier text NOT NULL,
 expires_at timestamptz NOT NULL
);
CREATE TABLE public.advisor_github_jobs (
 id uuid PRIMARY KEY, user_id text NOT NULL, connection_generation uuid NOT NULL,
 cv_revision_id text NOT NULL, cv jsonb NOT NULL, repos jsonb NOT NULL,
 state text NOT NULL CHECK(state IN ('QUEUED','RUNNING','REVIEW','GENERATING','COMPLETED','STOPPED')),
 generation uuid NOT NULL, token uuid, lease_until timestamptz,
 preview jsonb, preview_hash text, approved_hash text, result jsonb,
 created_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX advisor_github_queue ON public.advisor_github_jobs(state,created_at);
ALTER TABLE public.advisor_github_connections ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.advisor_github_oauth ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.advisor_github_jobs ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON public.advisor_github_connections,public.advisor_github_oauth,public.advisor_github_jobs FROM PUBLIC,anon,authenticated;
GRANT ALL ON public.advisor_github_connections,public.advisor_github_oauth,public.advisor_github_jobs TO service_role;

CREATE FUNCTION public.advisor_github_purge_chat() RETURNS trigger LANGUAGE plpgsql SECURITY DEFINER SET search_path=public,pg_temp AS $$
BEGIN
 DELETE FROM advisor_sessions WHERE user_id=OLD.user_id AND context->>'kind'='github' AND context->>'githubJobId'=OLD.id::text;
 RETURN OLD;
END $$;
CREATE TRIGGER advisor_github_purge_chat BEFORE DELETE ON public.advisor_github_jobs FOR EACH ROW EXECUTE FUNCTION public.advisor_github_purge_chat();
CREATE FUNCTION public.advisor_github_account_cleanup() RETURNS trigger LANGUAGE plpgsql SECURITY DEFINER SET search_path=public,pg_temp AS $$
BEGIN
 DELETE FROM advisor_github_jobs WHERE user_id=NEW.user_id;
 DELETE FROM advisor_github_connections WHERE user_id=NEW.user_id;
 DELETE FROM advisor_github_oauth WHERE user_id=NEW.user_id;
 RETURN NEW;
END $$;
CREATE TRIGGER advisor_github_account_cleanup AFTER INSERT ON public.parser_deletions FOR EACH ROW EXECUTE FUNCTION public.advisor_github_account_cleanup();

-- Internal, service-role-only transaction boundary; browser never invokes RPC directly.
CREATE FUNCTION public.advisor_github(p_user_id text,p_action text,p_args jsonb DEFAULT '{}') RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path=public,pg_temp AS $$
DECLARE c advisor_github_connections%ROWTYPE; j advisor_github_jobs%ROWTYPE;
 o advisor_github_oauth%ROWTYPE; items jsonb; cv jsonb;
BEGIN
 IF p_action='next' THEN
  SELECT * INTO j FROM advisor_github_jobs WHERE state='QUEUED' OR
   (state='RUNNING' AND lease_until<clock_timestamp()) ORDER BY created_at LIMIT 1;
  RETURN CASE WHEN j.id IS NULL THEN '{}'::jsonb ELSE jsonb_build_object('user',j.user_id,'id',j.id) END;
 END IF;
 PERFORM public.parser_lock_account(p_user_id);
 IF EXISTS(SELECT 1 FROM parser_deletions WHERE user_id=p_user_id) THEN RAISE EXCEPTION 'Account unavailable' USING ERRCODE='P0002'; END IF;
 SELECT * INTO c FROM advisor_github_connections WHERE user_id=p_user_id FOR UPDATE;
 IF p_action='oauth_start' THEN
  DELETE FROM advisor_github_oauth WHERE user_id=p_user_id OR expires_at<now();
  INSERT INTO advisor_github_oauth VALUES(p_args->>'hash',p_user_id,p_args->>'verifier',now()+interval '10 minutes');
  RETURN '{}';
 ELSIF p_action='oauth_consume' THEN
  DELETE FROM advisor_github_oauth WHERE state_hash=p_args->>'hash' AND user_id=p_user_id AND expires_at>now() RETURNING * INTO o;
  IF o.state_hash IS NULL THEN RAISE EXCEPTION 'OAuth state unavailable' USING ERRCODE='P0002'; END IF;
  RETURN jsonb_build_object('verifier',o.verifier);
 ELSIF p_action='connect' THEN
  UPDATE advisor_github_jobs SET state='STOPPED',token=NULL,lease_until=NULL WHERE user_id=p_user_id AND state IN ('QUEUED','RUNNING','GENERATING');
  INSERT INTO advisor_github_connections VALUES(p_user_id,(p_args->>'generation')::uuid,(p_args->>'githubId')::bigint,p_args->>'login',p_args->>'credential',(p_args->>'expiresAt')::timestamptz,true)
   ON CONFLICT(user_id) DO UPDATE SET generation=excluded.generation,github_id=excluded.github_id,login=excluded.login,credential=excluded.credential,expires_at=excluded.expires_at,connected=true;
  RETURN '{}';
 ELSIF p_action='status' THEN
  RETURN jsonb_build_object('connected',coalesce(c.connected AND c.expires_at>now(),false),'login',c.login,'expiresAt',c.expires_at,
   'chatCount',(SELECT count(*) FROM advisor_sessions WHERE user_id=p_user_id AND context->>'kind'='github'));
 ELSIF p_action='list' THEN
  SELECT coalesce(jsonb_agg(to_jsonb(x)),'[]') INTO items FROM (
   SELECT id,state,created_at,cv_revision_id FROM advisor_github_jobs WHERE user_id=p_user_id ORDER BY created_at DESC LIMIT 50) x;
  RETURN jsonb_build_object('items',items);
 ELSIF p_action='disconnect' THEN
  UPDATE advisor_github_connections SET connected=false,credential=NULL,generation=(p_args->>'generation')::uuid WHERE user_id=p_user_id;
  DELETE FROM advisor_github_oauth WHERE user_id=p_user_id;
  UPDATE advisor_github_jobs SET state='STOPPED',token=NULL,lease_until=NULL WHERE user_id=p_user_id AND state IN ('QUEUED','RUNNING','GENERATING');
  IF p_args->>'purge'='true' THEN DELETE FROM advisor_github_jobs WHERE user_id=p_user_id; END IF;
  RETURN '{"disconnected":true}';
 ELSIF p_action IN ('read','delete','stop') THEN
  SELECT * INTO j FROM advisor_github_jobs WHERE id=(p_args->>'id')::uuid AND user_id=p_user_id FOR UPDATE;
  IF j.id IS NULL THEN RAISE EXCEPTION 'Job unavailable' USING ERRCODE='P0002'; END IF;
  IF j.state='GENERATING' AND j.lease_until<=clock_timestamp() THEN
   UPDATE advisor_github_jobs SET state='REVIEW',token=NULL,lease_until=NULL WHERE id=j.id RETURNING * INTO j;
  END IF;
  IF p_action='delete' THEN DELETE FROM advisor_github_jobs WHERE id=j.id; RETURN '{"deleted":true}'; END IF;
  IF p_action='stop' THEN UPDATE advisor_github_jobs SET state='STOPPED',token=NULL,lease_until=NULL WHERE id=j.id; RETURN '{}'; END IF;
  RETURN (to_jsonb(j)-'token'-'lease_until'-'user_id') || jsonb_build_object('usable',coalesce(c.connected AND c.expires_at>now() AND c.generation=j.connection_generation,false),'chatCount',(
   SELECT count(*) FROM advisor_sessions WHERE user_id=p_user_id AND context->>'githubJobId'=j.id::text));
 END IF;
 IF NOT coalesce(c.connected AND c.expires_at>now(),false) THEN RAISE EXCEPTION 'Relink required' USING ERRCODE='P0002'; END IF;
 IF p_action='credentials' THEN RETURN to_jsonb(c); END IF;
 IF p_action='create' THEN
  IF c.generation::text IS DISTINCT FROM p_args->>'connectionGeneration' THEN RAISE EXCEPTION 'Connection changed' USING ERRCODE='22023'; END IF;
  cv=public.advisor_context(p_user_id,jsonb_build_object('kind','cv','cvRevisionId',p_args->>'cvRevisionId'))->'cv';
  IF jsonb_array_length(p_args->'repos') NOT BETWEEN 1 AND 3 THEN RAISE EXCEPTION 'Invalid repos' USING ERRCODE='22023'; END IF;
  SELECT * INTO j FROM advisor_github_jobs WHERE id=(p_args->>'id')::uuid;
  IF j.id IS NOT NULL THEN
   IF j.user_id<>p_user_id OR j.cv_revision_id<>p_args->>'cvRevisionId' OR j.repos<>p_args->'repos' THEN RAISE EXCEPTION 'Request conflict' USING ERRCODE='23505'; END IF;
   RETURN jsonb_build_object('id',j.id);
  END IF;
  IF (SELECT count(*) FROM advisor_github_jobs WHERE user_id=p_user_id AND state IN ('QUEUED','RUNNING','GENERATING'))>=2 THEN RAISE EXCEPTION 'Queue busy' USING ERRCODE='P0001'; END IF;
  INSERT INTO advisor_github_jobs(id,user_id,connection_generation,cv_revision_id,cv,repos,state,generation)
   VALUES((p_args->>'id')::uuid,p_user_id,c.generation,p_args->>'cvRevisionId',cv,p_args->'repos','QUEUED',(p_args->>'generation')::uuid) RETURNING * INTO j;
  RETURN jsonb_build_object('id',j.id);
 END IF;
 SELECT * INTO j FROM advisor_github_jobs WHERE id=(p_args->>'id')::uuid AND user_id=p_user_id FOR UPDATE;
 IF j.id IS NULL THEN RAISE EXCEPTION 'Job unavailable' USING ERRCODE='P0002'; END IF;
 IF j.connection_generation<>c.generation THEN RAISE EXCEPTION 'Connection changed' USING ERRCODE='22023'; END IF;
 PERFORM public.advisor_context(p_user_id,jsonb_build_object('kind','cv','cvRevisionId',j.cv_revision_id));
 IF p_action='claim' THEN
  IF j.state<>'QUEUED' AND NOT(j.state='RUNNING' AND j.lease_until<clock_timestamp()) THEN RAISE EXCEPTION 'Job busy' USING ERRCODE='P0001'; END IF;
  UPDATE advisor_github_jobs SET state='RUNNING',token=(p_args->>'token')::uuid,lease_until=clock_timestamp()+interval '150 seconds' WHERE id=j.id RETURNING * INTO j;
  RETURN to_jsonb(j);
 ELSIF p_action='retry' THEN
  IF j.state NOT IN ('REVIEW','STOPPED') THEN RAISE EXCEPTION 'Job busy' USING ERRCODE='P0001'; END IF;
  SELECT jsonb_agg(CASE WHEN r->>'repositoryId'=p_args->>'repositoryId' AND r->>'state'='FAILED' THEN r||'{"state":"QUEUED"}'::jsonb ELSE r END) INTO items FROM jsonb_array_elements(j.repos) r;
  UPDATE advisor_github_jobs SET repos=items,state='QUEUED',preview=NULL,preview_hash=NULL,approved_hash=NULL,result=NULL,generation=(p_args->>'generation')::uuid WHERE id=j.id;
 ELSIF p_action='progress' THEN
  IF j.state<>'RUNNING' OR j.token::text IS DISTINCT FROM p_args->>'token' OR j.lease_until<=clock_timestamp() THEN RAISE EXCEPTION 'Lease unavailable' USING ERRCODE='P0001'; END IF;
  UPDATE advisor_github_jobs SET repos=p_args->'repos',state=CASE WHEN p_args->>'done'='true' THEN 'REVIEW' ELSE 'RUNNING' END WHERE id=j.id;
 ELSIF p_action='preview' THEN
  IF j.state NOT IN ('REVIEW','COMPLETED') OR j.generation::text IS DISTINCT FROM p_args->>'generation' THEN RAISE EXCEPTION 'Preview changed' USING ERRCODE='22023'; END IF;
  UPDATE advisor_github_jobs SET preview=p_args->'payload',preview_hash=p_args->>'hash',approved_hash=NULL,result=NULL,state='REVIEW' WHERE id=j.id;
 ELSIF p_action='begin_send' THEN
  IF j.state='GENERATING' AND j.lease_until<clock_timestamp() THEN j.state='REVIEW'; END IF;
  IF j.state<>'REVIEW' OR j.preview_hash IS DISTINCT FROM p_args->>'hash' OR j.preview IS NULL THEN RAISE EXCEPTION 'Consent changed' USING ERRCODE='22023'; END IF;
  UPDATE advisor_github_jobs SET state='GENERATING',approved_hash=j.preview_hash,token=(p_args->>'token')::uuid,lease_until=clock_timestamp()+interval '30 seconds' WHERE id=j.id;
  RETURN jsonb_build_object('payload',j.preview,'generation',j.generation);
 ELSIF p_action IN ('finish','fail') THEN
  IF j.state<>'GENERATING' OR j.token::text IS DISTINCT FROM p_args->>'token' OR j.approved_hash IS DISTINCT FROM p_args->>'hash' OR j.lease_until<=clock_timestamp() THEN RAISE EXCEPTION 'Lease unavailable' USING ERRCODE='P0001'; END IF;
  UPDATE advisor_github_jobs SET state=CASE WHEN p_action='finish' THEN 'COMPLETED' ELSE 'REVIEW' END,result=p_args->'result',token=NULL,lease_until=NULL WHERE id=j.id;
 ELSE RAISE EXCEPTION 'Unknown action' USING ERRCODE='22023'; END IF;
 RETURN '{"ok":true}';
END $$;

ALTER FUNCTION public.advisor_context(text,jsonb) RENAME TO advisor_context_base;
CREATE FUNCTION public.advisor_context(p_user_id text,p_context jsonb) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path=public,pg_temp AS $$
DECLARE j advisor_github_jobs%ROWTYPE; binding jsonb;
BEGIN
 IF p_context->>'kind'<>'github' THEN RETURN public.advisor_context_base(p_user_id,p_context); END IF;
 SELECT * INTO j FROM advisor_github_jobs WHERE id=(p_context->>'githubJobId')::uuid AND user_id=p_user_id;
 IF j.id IS NULL OR j.state<>'COMPLETED' OR NOT EXISTS(SELECT 1 FROM advisor_github_connections c WHERE c.user_id=p_user_id AND c.connected AND c.expires_at>now() AND c.generation=j.connection_generation) THEN
  RAISE EXCEPTION 'GitHub source unavailable' USING ERRCODE='P0002'; END IF;
 PERFORM public.advisor_context_base(p_user_id,jsonb_build_object('kind','cv','cvRevisionId',j.cv_revision_id));
 binding=jsonb_build_object('kind','github','githubJobId',j.id,'consentHash',j.approved_hash);
 IF p_context ? 'consentHash' AND p_context<>binding THEN RAISE EXCEPTION 'Consent changed' USING ERRCODE='22023'; END IF;
 RETURN jsonb_build_object('binding',binding,'github',j.preview);
END $$;
REVOKE ALL ON FUNCTION public.advisor_context(text,jsonb),public.advisor_github(text,text,jsonb),public.advisor_github_purge_chat(),public.advisor_github_account_cleanup() FROM PUBLIC,anon,authenticated;
GRANT EXECUTE ON FUNCTION public.advisor_context(text,jsonb),public.advisor_github(text,text,jsonb) TO service_role;
NOTIFY pgrst,'reload schema';
COMMIT;
