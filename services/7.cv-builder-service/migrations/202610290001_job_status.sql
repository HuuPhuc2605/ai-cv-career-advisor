BEGIN;

-- Compact, owner-scoped status endpoint used by the PDF/generation poller.
CREATE OR REPLACE FUNCTION public.cv_builder_job_status(
  p_user text, p_job uuid
) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path=public,pg_temp AS $$
DECLARE j cv_builder_jobs%ROWTYPE;
BEGIN
  PERFORM public.parser_lock_account(p_user);
  SELECT * INTO j FROM cv_builder_jobs WHERE id=p_job AND user_id=p_user;
  IF j.id IS NULL THEN
    RAISE EXCEPTION 'Job missing' USING ERRCODE='P0002';
  END IF;
  RETURN jsonb_build_object(
    'id', j.id, 'state', j.state, 'kind', j.kind,
    'input_version', j.input_version, 'error_code', j.error_code
  );
END $$;

REVOKE ALL ON FUNCTION public.cv_builder_job_status(text,uuid) FROM PUBLIC,anon,authenticated;
GRANT EXECUTE ON FUNCTION public.cv_builder_job_status(text,uuid) TO service_role;
NOTIFY pgrst,'reload schema';
COMMIT;
