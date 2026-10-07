-- Apply after Parser001/002/003. Upload metadata only; no workflow orchestration.
BEGIN;
-- Supabase Auth UUIDs need not exist in legacy public.users.
DO $$ DECLARE r record; BEGIN
 FOR r IN SELECT c.conname FROM pg_constraint c
 JOIN pg_attribute a ON a.attrelid=c.conrelid AND a.attnum=ANY(c.conkey)
 WHERE c.contype='f' AND c.conrelid='public.cvs'::regclass
 AND a.attname='user_id' AND c.confrelid=to_regclass('public.users') LOOP
 EXECUTE format('ALTER TABLE public.cvs DROP CONSTRAINT %I',r.conname);
 END LOOP;
END $$;
CREATE OR REPLACE FUNCTION public.parser_register_upload(
 p_cv_id text,p_user_id text,p_file_url text,p_file_type text,p_file_hash text)
RETURNS jsonb LANGUAGE plpgsql SECURITY DEFINER SET search_path=public,pg_temp AS $$
DECLARE c cvs%ROWTYPE; health jsonb;
BEGIN
 health=public.parser_operation('health','{}');
 IF (health->>'contractVersion')::integer IS DISTINCT FROM 2 THEN
  RAISE EXCEPTION 'Parser consistency migration required' USING ERRCODE='55000';
 END IF;
 IF p_cv_id !~ '^cv_[0-9a-f]{32}$' OR p_file_hash !~ '^[0-9a-f]{64}$'
  OR p_file_type NOT IN ('PDF','DOCX') OR p_file_url NOT LIKE 's3://%'
  OR p_cv_id IS NULL OR p_user_id IS NULL OR p_file_hash IS NULL
  OR p_file_url IS NULL OR p_file_type IS NULL THEN
  RAISE EXCEPTION 'Invalid upload metadata' USING ERRCODE='23514';
 END IF;
 IF NOT EXISTS(SELECT 1 FROM auth.users WHERE id=p_user_id::uuid) THEN
  RAISE EXCEPTION 'Account unavailable' USING ERRCODE='42501';
 END IF;
 PERFORM public.parser_lock_account(p_user_id);
 IF EXISTS(SELECT 1 FROM parser_deletions WHERE user_id=p_user_id) THEN
  RAISE EXCEPTION 'Account deletion in progress' USING ERRCODE='42501';
 END IF;
 SELECT * INTO c FROM cvs WHERE id=p_cv_id FOR UPDATE;
 IF FOUND THEN
  IF c.user_id<>p_user_id OR c.file_hash IS DISTINCT FROM p_file_hash OR c.deleted_at IS NOT NULL THEN
   RAISE EXCEPTION 'Upload identity conflict' USING ERRCODE='23505';
  END IF;
  RETURN to_jsonb(c);
 END IF;
 SELECT * INTO c FROM cvs WHERE user_id=p_user_id AND file_hash=p_file_hash AND deleted_at IS NULL FOR UPDATE;
 IF FOUND THEN RETURN to_jsonb(c); END IF;
 INSERT INTO cvs(id,user_id,file_url,file_type,file_hash,version,uploaded_at,updated_at)
 VALUES(p_cv_id,p_user_id,p_file_url,p_file_type,p_file_hash,1,now(),now()) RETURNING * INTO c;
 RETURN to_jsonb(c);
END $$;
REVOKE ALL ON FUNCTION public.parser_register_upload(text,text,text,text,text) FROM PUBLIC,anon,authenticated;
GRANT EXECUTE ON FUNCTION public.parser_register_upload(text,text,text,text,text) TO service_role;
CREATE OR REPLACE FUNCTION public.parser_upload_health()
RETURNS jsonb LANGUAGE plpgsql SECURITY DEFINER SET search_path=public,pg_temp AS $$
DECLARE health jsonb;
BEGIN
 health=public.parser_operation('health','{}');
 IF (health->>'contractVersion')::integer IS DISTINCT FROM 2 THEN
  RAISE EXCEPTION 'Parser consistency migration required' USING ERRCODE='55000';
 END IF;
 PERFORM id,user_id,file_url,file_hash,file_type,version FROM public.cvs LIMIT 0;
 RETURN '{"status":"ready","contractVersion":1}'::jsonb;
END $$;
REVOKE ALL ON FUNCTION public.parser_upload_health() FROM PUBLIC,anon,authenticated;
GRANT EXECUTE ON FUNCTION public.parser_upload_health() TO service_role;
NOTIFY pgrst,'reload schema';
COMMIT;
