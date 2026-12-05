BEGIN;
CREATE TABLE public.advisor_sessions (
 id uuid PRIMARY KEY, user_id text NOT NULL, title text NOT NULL CHECK(length(title) BETWEEN 1 AND 120),
 context jsonb NOT NULL, created_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX advisor_sessions_owner ON public.advisor_sessions(user_id,created_at DESC,id DESC);
CREATE TABLE public.advisor_turns (
 id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
 session_id uuid NOT NULL REFERENCES public.advisor_sessions(id) ON DELETE CASCADE,
 request_id uuid NOT NULL, question text NOT NULL CHECK(length(question) BETWEEN 1 AND 4000),
 language text NOT NULL CHECK(language IN ('vi','en')),
 state text NOT NULL CHECK(state IN ('RUNNING','COMPLETED','FAILED')),
 token uuid, lease_until timestamptz, reply jsonb, error_code text,
 created_at timestamptz NOT NULL DEFAULT now(), UNIQUE(session_id,request_id),
 CHECK(state<>'RUNNING' OR (token IS NOT NULL AND lease_until IS NOT NULL)),
 CHECK(state<>'COMPLETED' OR reply IS NOT NULL)
);
CREATE INDEX advisor_turns_session ON public.advisor_turns(session_id,id);
-- Parser read contract for the context picker; only metadata, no extraction dispatch.
CREATE FUNCTION public.parser_advisor_revisions(p_user_id text,p_before text DEFAULT NULL)
RETURNS jsonb LANGUAGE plpgsql SECURITY DEFINER SET search_path=public,pg_temp AS $$
BEGIN
 IF EXISTS(SELECT 1 FROM parser_deletions WHERE user_id=p_user_id) THEN
  RAISE EXCEPTION 'Account unavailable' USING ERRCODE='P0002'; END IF;
 RETURN jsonb_build_object('items',coalesce((SELECT jsonb_agg(to_jsonb(x)) FROM (
  SELECT r.id "revisionId",coalesce(c.original_filename,'CV') filename,r.created_at "createdAt",
   EXISTS(SELECT 1 FROM parser_revisions child WHERE child.parent_id=r.id) superseded
  FROM parser_revisions r JOIN cvs c ON c.id=r.cv_id AND c.user_id=p_user_id AND c.deleted_at IS NULL
  WHERE r.user_id=p_user_id AND r.confirmed AND c.document_type='cv'
   AND (p_before IS NULL OR (r.created_at,r.id)<(SELECT created_at,id FROM parser_revisions WHERE id=p_before AND user_id=p_user_id))
  ORDER BY r.created_at DESC,r.id DESC LIMIT 20
 ) x),'[]'::jsonb));
END $$;
REVOKE ALL ON FUNCTION public.parser_advisor_revisions(text,text) FROM PUBLIC,anon,authenticated;
GRANT EXECUTE ON FUNCTION public.parser_advisor_revisions(text,text) TO service_role;
ALTER TABLE public.advisor_sessions ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.advisor_turns ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON public.advisor_sessions,public.advisor_turns FROM PUBLIC,anon,authenticated;
GRANT ALL ON public.advisor_sessions,public.advisor_turns TO service_role;
GRANT USAGE,SELECT ON SEQUENCE public.advisor_turns_id_seq TO service_role;

-- Read adapter composes owner-owned read contracts, never writes their tables.
CREATE FUNCTION public.advisor_context(p_user_id text,p_context jsonb) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path=public,pg_temp AS $$
DECLARE cv jsonb; m jsonb; jd jsonb; binding jsonb; kind text:=p_context->>'kind';
BEGIN
 IF EXISTS(SELECT 1 FROM parser_deletions WHERE user_id=p_user_id) THEN
  RAISE EXCEPTION 'Account unavailable' USING ERRCODE='P0002'; END IF;
 IF kind='general' THEN RETURN jsonb_build_object('binding',jsonb_build_object('kind','general')); END IF;
 IF kind='matching' THEN
  m=public.matcher_history(p_user_id,jsonb_build_object('taskId',p_context->>'taskId'));
  IF m->>'state'<>'COMPLETED' OR m->'match'->'result' IS NULL OR m->'match'->'result'='null'::jsonb THEN
   RAISE EXCEPTION 'Match incomplete' USING ERRCODE='22023'; END IF;
  cv=public.parser_history(p_user_id,jsonb_build_object('operation','revision','revisionId',m->>'cvRevisionId'));
  IF m->>'jdRevisionId' IS NOT NULL THEN
   jd=public.parser_history(p_user_id,jsonb_build_object('operation','revision','revisionId',m->>'jdRevisionId'));
  END IF;
  binding=jsonb_build_object('kind','matching','taskId',m->>'taskId','cvRevisionId',m->>'cvRevisionId',
   'jdRevisionId',m->>'jdRevisionId','referenceId',m->>'referenceId',
   'resultHash',md5((m->'match'->'result')::text));
 ELSIF kind='cv' THEN
  cv=public.parser_history(p_user_id,jsonb_build_object('operation','revision','revisionId',p_context->>'cvRevisionId'));
  binding=jsonb_build_object('kind','cv','cvRevisionId',cv->>'revisionId');
 ELSE RAISE EXCEPTION 'Invalid context' USING ERRCODE='22023'; END IF;
 IF cv->>'confirmed' IS DISTINCT FROM 'true' OR cv->'data'->>'documentType' IS DISTINCT FROM 'cv' THEN
  RAISE EXCEPTION 'Confirmed CV required' USING ERRCODE='22023'; END IF;
 IF p_context ? 'resultHash' AND p_context<>binding THEN
  RAISE EXCEPTION 'Context changed' USING ERRCODE='22023'; END IF;
 RETURN jsonb_build_object('binding',binding,'cv',cv,'jd',jd,'matching',m);
END $$;

CREATE FUNCTION public.advisor_operation(p_user_id text,p_action text,p_args jsonb DEFAULT '{}')
RETURNS jsonb LANGUAGE plpgsql SECURITY DEFINER SET search_path=public,pg_temp AS $$
DECLARE s advisor_sessions%ROWTYPE; t advisor_turns%ROWTYPE; ctx jsonb; items jsonb;
 n integer:=coalesce((p_args->>'limit')::integer,20);
BEGIN
 IF p_action='health' THEN PERFORM 1 FROM advisor_turns LIMIT 0; RETURN '{"status":"ready"}'; END IF;
 PERFORM public.parser_lock_account(p_user_id);
 IF EXISTS(SELECT 1 FROM parser_deletions WHERE user_id=p_user_id) THEN
  RAISE EXCEPTION 'Account unavailable' USING ERRCODE='P0002'; END IF;
 IF n<1 OR n>50 THEN RAISE EXCEPTION 'Invalid limit' USING ERRCODE='22023'; END IF;
 IF p_action='create' THEN
  -- Serialize create/delete/retry by account or session row; no client userId accepted.
  PERFORM pg_advisory_xact_lock(hashtextextended(p_user_id,6));
  SELECT * INTO s FROM advisor_sessions WHERE id=(p_args->>'id')::uuid AND user_id=p_user_id;
  ctx=public.advisor_context(p_user_id,p_args->'context');
  IF s.id IS NOT NULL THEN
   IF s.context<>ctx->'binding' OR s.title<>p_args->>'title' THEN
    RAISE EXCEPTION 'Request conflict' USING ERRCODE='23505'; END IF;
   RETURN to_jsonb(s);
  END IF;
  INSERT INTO advisor_sessions(id,user_id,title,context) VALUES((p_args->>'id')::uuid,p_user_id,
   p_args->>'title',ctx->'binding') RETURNING * INTO s;
  RETURN to_jsonb(s);
 END IF;
 IF p_action='list' THEN
  SELECT coalesce(jsonb_agg(to_jsonb(x)),'[]') INTO items FROM (
   SELECT * FROM advisor_sessions WHERE user_id=p_user_id
    AND (p_args->>'before' IS NULL OR (created_at,id)<
     (SELECT created_at,id FROM advisor_sessions WHERE id=(p_args->>'before')::uuid AND user_id=p_user_id))
   ORDER BY created_at DESC,id DESC LIMIT n
  ) x;
  RETURN jsonb_build_object('items',items);
 END IF;
 SELECT * INTO s FROM advisor_sessions WHERE id=(p_args->>'sessionId')::uuid AND user_id=p_user_id FOR UPDATE;
 IF s.id IS NULL THEN RAISE EXCEPTION 'Session unavailable' USING ERRCODE='P0002'; END IF;
 IF p_action='delete' THEN
  DELETE FROM advisor_sessions WHERE id=s.id; RETURN '{"deleted":true}';
 END IF;
 -- Expired work is recoverable after worker/process crash.
 UPDATE advisor_turns SET state='FAILED',error_code='INTERRUPTED',token=NULL,lease_until=NULL
  WHERE session_id=s.id AND state='RUNNING' AND lease_until<=clock_timestamp();
 IF p_action='read' THEN
  SELECT coalesce(jsonb_agg(to_jsonb(x)-'token'-'lease_until' ORDER BY x.id),'[]') INTO items FROM (
   SELECT * FROM advisor_turns WHERE session_id=s.id
    AND (p_args->>'before' IS NULL OR id<(p_args->>'before')::bigint)
   ORDER BY id DESC LIMIT n
  ) x;
  RETURN jsonb_build_object('session',to_jsonb(s),'turns',items);
 END IF;
 IF p_action='context' THEN RETURN public.advisor_context(p_user_id,s.context); END IF;
 SELECT * INTO t FROM advisor_turns WHERE session_id=s.id AND request_id=(p_args->>'requestId')::uuid FOR UPDATE;
 IF p_action='claim' THEN
  IF t.id IS NOT NULL AND (t.question<>p_args->>'question' OR t.language<>p_args->>'language') THEN
   RAISE EXCEPTION 'Request conflict' USING ERRCODE='23505'; END IF;
  IF t.state='COMPLETED' THEN RETURN jsonb_build_object('cached',true,'turn',to_jsonb(t)-'token'-'lease_until'); END IF;
  IF EXISTS(SELECT 1 FROM advisor_turns WHERE session_id=s.id AND state='RUNNING') THEN
   RAISE EXCEPTION 'Turn busy' USING ERRCODE='P0001'; END IF;
  IF t.id IS NOT NULL AND EXISTS(SELECT 1 FROM advisor_turns WHERE session_id=s.id AND id>t.id) THEN
   RAISE EXCEPTION 'Only latest turn can retry' USING ERRCODE='22023'; END IF;
  IF t.id IS NULL AND (SELECT count(*) FROM advisor_turns WHERE session_id=s.id)>=250 THEN
   RAISE EXCEPTION 'Start a new session' USING ERRCODE='22023'; END IF;
  PERFORM public.advisor_context(p_user_id,s.context);
  INSERT INTO advisor_turns(session_id,request_id,question,language,state,token,lease_until)
   VALUES(s.id,(p_args->>'requestId')::uuid,p_args->>'question',p_args->>'language','RUNNING',
    (p_args->>'token')::uuid,clock_timestamp()+interval '40 seconds')
   ON CONFLICT(session_id,request_id) DO UPDATE SET state='RUNNING',token=excluded.token,
    lease_until=excluded.lease_until,error_code=NULL,reply=NULL RETURNING * INTO t;
  RETURN jsonb_build_object('cached',false,'turn',to_jsonb(t)-'token'-'lease_until');
 END IF;
 IF t.id IS NULL OR t.state<>'RUNNING' OR t.token IS DISTINCT FROM (p_args->>'token')::uuid THEN
  RAISE EXCEPTION 'Lease unavailable' USING ERRCODE='P0001'; END IF;
 IF p_action='finish' THEN
  PERFORM public.advisor_context(p_user_id,s.context);
  UPDATE advisor_turns SET state='COMPLETED',reply=p_args->'reply',token=NULL,lease_until=NULL WHERE id=t.id;
 ELSIF p_action='fail' THEN
  UPDATE advisor_turns SET state='FAILED',error_code=p_args->>'errorCode',token=NULL,lease_until=NULL WHERE id=t.id;
 ELSE RAISE EXCEPTION 'Unknown action' USING ERRCODE='22023'; END IF;
 SELECT * INTO t FROM advisor_turns WHERE id=t.id;
 RETURN to_jsonb(t)-'token'-'lease_until';
END $$;
REVOKE ALL ON FUNCTION public.advisor_context(text,jsonb),public.advisor_operation(text,text,jsonb) FROM PUBLIC,anon,authenticated;
GRANT EXECUTE ON FUNCTION public.advisor_context(text,jsonb),public.advisor_operation(text,text,jsonb) TO service_role;
-- Cleanup is part of the existing account-deletion transaction; late finish is fenced.
CREATE FUNCTION public.advisor_account_cleanup() RETURNS trigger LANGUAGE plpgsql SECURITY DEFINER
 SET search_path=public,pg_temp AS $$
BEGIN
 DELETE FROM advisor_sessions WHERE user_id=NEW.user_id;
 RETURN NEW;
END $$;
REVOKE ALL ON FUNCTION public.advisor_account_cleanup() FROM PUBLIC,anon,authenticated;
CREATE TRIGGER advisor_account_cleanup AFTER INSERT ON public.parser_deletions
 FOR EACH ROW EXECUTE FUNCTION public.advisor_account_cleanup();
NOTIFY pgrst,'reload schema';
COMMIT;
