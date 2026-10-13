-- Additive. Apply after Parser004. Review before executing on the shared project.
BEGIN;
ALTER TABLE public.cvs ADD COLUMN IF NOT EXISTS document_type text NOT NULL DEFAULT 'cv'
 CHECK(document_type IN ('cv','jd'));
CREATE OR REPLACE FUNCTION public.parser_register_document(
 p_cv_id text,p_user_id text,p_file_url text,p_file_type text,p_file_hash text,p_document_type text)
RETURNS jsonb LANGUAGE plpgsql SECURITY DEFINER SET search_path=public,pg_temp AS $$
DECLARE result jsonb; existing_kind text;
BEGIN
 IF p_document_type NOT IN ('cv','jd') OR p_document_type IS NULL THEN
  RAISE EXCEPTION 'Invalid role' USING ERRCODE='22023'; END IF;
 PERFORM parser_lock_account(p_user_id);
 SELECT document_type INTO existing_kind FROM cvs WHERE user_id=p_user_id
  AND (id=p_cv_id OR file_hash=p_file_hash) AND deleted_at IS NULL LIMIT 1;
 IF existing_kind IS NOT NULL AND existing_kind<>p_document_type THEN
  RAISE EXCEPTION 'Document role conflict' USING ERRCODE='23505'; END IF;
 result=parser_register_upload(p_cv_id,p_user_id,p_file_url,p_file_type,p_file_hash);
 UPDATE cvs SET document_type=p_document_type WHERE id=result->>'id';
 RETURN result||jsonb_build_object('document_type',p_document_type);
END $$;
REVOKE ALL ON FUNCTION public.parser_register_document(text,text,text,text,text,text) FROM PUBLIC,anon,authenticated;
GRANT EXECUTE ON FUNCTION public.parser_register_document(text,text,text,text,text,text) TO service_role;
NOTIFY pgrst,'reload schema';
COMMIT;
