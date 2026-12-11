-- "Luyện tập phỏng vấn" is its own screen: list advisor sessions by mode.
-- interview = sessions whose frozen binding has an interview block; chat = every other session.
-- advisor_operation 'list' is unchanged, so older clients keep working.
BEGIN;
CREATE OR REPLACE FUNCTION public.advisor_list_sessions(p_user_id text,p_mode text,p_before uuid DEFAULT NULL,p_limit integer DEFAULT 20)
RETURNS jsonb LANGUAGE plpgsql SECURITY DEFINER SET search_path=public,pg_temp AS $$
DECLARE items jsonb;
BEGIN
 IF p_mode NOT IN ('chat','interview') OR p_limit<1 OR p_limit>50 THEN
  RAISE EXCEPTION 'Invalid input' USING ERRCODE='22023'; END IF;
 PERFORM public.parser_lock_account(p_user_id);
 IF EXISTS(SELECT 1 FROM parser_deletions WHERE user_id=p_user_id) THEN
  RAISE EXCEPTION 'Account unavailable' USING ERRCODE='P0002'; END IF;
 SELECT coalesce(jsonb_agg(to_jsonb(x)),'[]') INTO items FROM (
  SELECT * FROM advisor_sessions WHERE user_id=p_user_id
   AND (context ? 'interview')=(p_mode='interview')
   AND (p_before IS NULL OR (created_at,id)<
    (SELECT created_at,id FROM advisor_sessions WHERE id=p_before AND user_id=p_user_id))
  ORDER BY created_at DESC,id DESC LIMIT p_limit
 ) x;
 RETURN jsonb_build_object('items',items);
END $$;
REVOKE ALL ON FUNCTION public.advisor_list_sessions(text,text,uuid,integer) FROM PUBLIC,anon,authenticated;
GRANT EXECUTE ON FUNCTION public.advisor_list_sessions(text,text,uuid,integer) TO service_role;
COMMIT;
