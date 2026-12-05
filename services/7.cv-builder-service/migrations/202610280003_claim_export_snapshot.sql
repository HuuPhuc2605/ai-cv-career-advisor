BEGIN;

-- Export jobs render an already approved immutable revision. They must not be
-- blocked when the original GitHub/CV source is later unavailable.
CREATE OR REPLACE FUNCTION public.cv_builder_claim_export_snapshot(
  p_user text,
  p_job uuid,
  p_token uuid
) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path=public,pg_temp AS $$
DECLARE
  j cv_builder_jobs%ROWTYPE;
  d cv_builder_drafts%ROWTYPE;
BEGIN
  PERFORM public.parser_lock_account(p_user);
  SELECT * INTO j FROM cv_builder_jobs WHERE id=p_job AND user_id=p_user FOR UPDATE;
  IF j.id IS NULL THEN RAISE EXCEPTION 'Job missing' USING ERRCODE='P0002'; END IF;
  SELECT * INTO d FROM cv_builder_drafts WHERE id=j.draft_id AND user_id=p_user FOR UPDATE;
  IF d.id IS NULL OR d.deleted_at IS NOT NULL THEN RAISE EXCEPTION 'Draft missing' USING ERRCODE='P0002'; END IF;
  IF j.kind <> 'export' OR d.approved_revision IS NULL THEN
    RAISE EXCEPTION 'Export snapshot unavailable' USING ERRCODE='22023';
  END IF;
  IF j.state NOT IN ('QUEUED','RUNNING') OR (j.state='RUNNING' AND j.lease_until>clock_timestamp()) THEN
    RAISE EXCEPTION 'Busy' USING ERRCODE='P0001';
  END IF;
  IF j.input_version<>d.version OR j.attempts>=3 THEN
    UPDATE cv_builder_jobs SET state='FAILED',error_code='INPUT_CHANGED_OR_RETRY_LIMIT' WHERE id=j.id;
    RETURN '{}';
  END IF;
  IF j.object_key IS NOT NULL THEN
    INSERT INTO cv_builder_cleanup(object_key,draft_id,not_before)
      VALUES(j.object_key,j.draft_id,clock_timestamp())
      ON CONFLICT(object_key) DO UPDATE SET not_before=clock_timestamp(),cleaned_at=NULL;
  END IF;
  UPDATE cv_builder_jobs
  SET state='RUNNING',token=p_token,lease_until=clock_timestamp()+interval '120 seconds',
      attempts=attempts+1,object_key='cv-builder/'||p_user||'/'||j.draft_id||'/'||p_token||'.pdf'
  WHERE id=j.id RETURNING * INTO j;
  -- The worker must receive the immutable approved snapshot to verify its
  -- hash and render it. Keep the sensitive lease/auth fields private, but do
  -- not remove input: unlike the API job/status response, this is the worker's
  -- owner-bound render payload.
  RETURN to_jsonb(j)-'token'-'lease_until'-'user_id';
END $$;

REVOKE ALL ON FUNCTION public.cv_builder_claim_export_snapshot(text,uuid,uuid)
  FROM PUBLIC,anon,authenticated;
GRANT EXECUTE ON FUNCTION public.cv_builder_claim_export_snapshot(text,uuid,uuid)
  TO service_role;

NOTIFY pgrst,'reload schema';
COMMIT;
