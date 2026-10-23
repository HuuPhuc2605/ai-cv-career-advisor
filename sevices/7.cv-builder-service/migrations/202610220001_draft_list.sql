BEGIN;

CREATE FUNCTION public.cv_builder_draft_list(p_user text) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path=public,pg_temp AS $$
DECLARE items jsonb;
BEGIN
 PERFORM public.parser_lock_account(p_user);
 IF EXISTS(SELECT 1 FROM parser_deletions WHERE user_id=p_user) THEN
  RAISE EXCEPTION 'Account unavailable' USING ERRCODE='P0002';
 END IF;
 SELECT coalesce(jsonb_agg(to_jsonb(x)),'[]'::jsonb) INTO items
 FROM (
  SELECT id,version,profile->>'name' AS name,profile->>'targetRole' AS targetRole,created_at
  FROM cv_builder_drafts
  WHERE user_id=p_user AND deleted_at IS NULL
  ORDER BY created_at DESC LIMIT 50
 ) x;
 RETURN jsonb_build_object('items',items);
END $$;

REVOKE ALL ON FUNCTION public.cv_builder_draft_list(text) FROM PUBLIC,anon,authenticated;
GRANT EXECUTE ON FUNCTION public.cv_builder_draft_list(text) TO service_role;
NOTIFY pgrst,'reload schema';
COMMIT;
