-- Voice answers in mock interviews (voice wave 3): transcript + delivery analysis of one recorded answer.
-- Audio is never stored. A row is keyed by the requestId of the answer turn it belongs to; recording the
-- same answer again replaces it. Rows go with their session (ON DELETE CASCADE), and the account
-- deletion trigger already removes every advisor session of the user.
BEGIN;
CREATE TABLE public.advisor_voice_answers (
 session_id uuid NOT NULL REFERENCES public.advisor_sessions(id) ON DELETE CASCADE,
 request_id uuid NOT NULL,
 transcript text NOT NULL CHECK(length(transcript) BETWEEN 1 AND 4000),
 metrics jsonb NOT NULL CHECK(jsonb_typeof(metrics)='object'),
 delivery jsonb CHECK(delivery IS NULL OR jsonb_typeof(delivery)='object'),
 created_at timestamptz NOT NULL DEFAULT now(),
 PRIMARY KEY(session_id,request_id)
);
ALTER TABLE public.advisor_voice_answers ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON public.advisor_voice_answers FROM PUBLIC,anon,authenticated;
GRANT ALL ON public.advisor_voice_answers TO service_role;

CREATE OR REPLACE FUNCTION public.advisor_voice_save(p_user_id text,p_session_id uuid,p_request_id uuid,
 p_transcript text,p_metrics jsonb,p_delivery jsonb DEFAULT NULL)
RETURNS jsonb LANGUAGE plpgsql SECURITY DEFINER SET search_path=public,pg_temp AS $$
DECLARE s advisor_sessions%ROWTYPE;
BEGIN
 IF p_request_id IS NULL OR p_transcript IS NULL OR length(p_transcript) NOT BETWEEN 1 AND 4000
  OR jsonb_typeof(p_metrics) IS DISTINCT FROM 'object' OR octet_length(p_metrics::text)>4000
  OR (p_delivery IS NOT NULL AND (jsonb_typeof(p_delivery)<>'object' OR octet_length(p_delivery::text)>12000)) THEN
  RAISE EXCEPTION 'Invalid input' USING ERRCODE='22023'; END IF;
 PERFORM public.parser_lock_account(p_user_id);
 IF EXISTS(SELECT 1 FROM parser_deletions WHERE user_id=p_user_id) THEN
  RAISE EXCEPTION 'Account unavailable' USING ERRCODE='P0002'; END IF;
 SELECT * INTO s FROM advisor_sessions WHERE id=p_session_id AND user_id=p_user_id FOR UPDATE;
 IF s.id IS NULL THEN RAISE EXCEPTION 'Session unavailable' USING ERRCODE='P0002'; END IF;
 IF NOT s.context ? 'interview' THEN RAISE EXCEPTION 'Not an interview' USING ERRCODE='22023'; END IF;
 -- Bounded per session (an interview has at most 10 questions plus follow-ups).
 IF (SELECT count(*) FROM advisor_voice_answers WHERE session_id=s.id AND request_id<>p_request_id)>=40 THEN
  RAISE EXCEPTION 'Too many voice answers' USING ERRCODE='P0001'; END IF;
 INSERT INTO advisor_voice_answers(session_id,request_id,transcript,metrics,delivery)
  VALUES(s.id,p_request_id,p_transcript,p_metrics,p_delivery)
  ON CONFLICT(session_id,request_id) DO UPDATE
  SET transcript=EXCLUDED.transcript,metrics=EXCLUDED.metrics,delivery=EXCLUDED.delivery,created_at=now();
 RETURN jsonb_build_object('saved',true);
END $$;

CREATE OR REPLACE FUNCTION public.advisor_voice_list(p_user_id text,p_session_id uuid)
RETURNS jsonb LANGUAGE plpgsql SECURITY DEFINER SET search_path=public,pg_temp AS $$
BEGIN
 IF EXISTS(SELECT 1 FROM parser_deletions WHERE user_id=p_user_id) THEN
  RAISE EXCEPTION 'Account unavailable' USING ERRCODE='P0002'; END IF;
 IF NOT EXISTS(SELECT 1 FROM advisor_sessions WHERE id=p_session_id AND user_id=p_user_id) THEN
  RAISE EXCEPTION 'Session unavailable' USING ERRCODE='P0002'; END IF;
 RETURN jsonb_build_object('items',coalesce((SELECT jsonb_agg(jsonb_build_object('requestId',request_id,
   'transcript',transcript,'metrics',metrics,'delivery',delivery,'createdAt',created_at) ORDER BY created_at)
  FROM advisor_voice_answers WHERE session_id=p_session_id),'[]'::jsonb));
END $$;
REVOKE ALL ON FUNCTION public.advisor_voice_save(text,uuid,uuid,text,jsonb,jsonb),public.advisor_voice_list(text,uuid)
 FROM PUBLIC,anon,authenticated;
GRANT EXECUTE ON FUNCTION public.advisor_voice_save(text,uuid,uuid,text,jsonb,jsonb),public.advisor_voice_list(text,uuid)
 TO service_role;
COMMIT;
