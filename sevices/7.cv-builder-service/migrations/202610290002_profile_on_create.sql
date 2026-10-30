BEGIN;

-- The Builder API already extracts the editable profile before calling create.
-- Older SQL stored only sections, so name/targetRole disappeared on the first
-- open and generation/PDF validation failed. Patch the existing operation
-- without duplicating its later export/source-fence changes.
DO $$
DECLARE
  definition text;
  old_insert text := 'INSERT INTO cv_builder_drafts(id,user_id,github_job_id,cv_revision_id,source,cv,sections)';
  new_insert text := 'INSERT INTO cv_builder_drafts(id,user_id,github_job_id,cv_revision_id,source,cv,profile,sections)';
  old_values text := 'VALUES((p_args->>''draftId'')::uuid,p_user_id,(p_args->>''githubJobId'')::uuid,p_args->>''cvRevisionId'',source,cv,coalesce(p_args->''sections'',''[]''))';
  new_values text := 'VALUES((p_args->>''draftId'')::uuid,p_user_id,(p_args->>''githubJobId'')::uuid,p_args->>''cvRevisionId'',source,cv,coalesce(p_args->''profile'',''{}''),coalesce(p_args->''sections'',''[]''))';
BEGIN
  SELECT pg_get_functiondef('public.cv_builder_operation(text,text,jsonb)'::regprocedure)
    INTO definition;
  IF position(old_insert IN definition) = 0 OR position(old_values IN definition) = 0 THEN
    RAISE EXCEPTION 'cv_builder_operation create insert already patched or has an unexpected shape';
  END IF;
  definition := replace(definition, old_insert, new_insert);
  definition := replace(definition, old_values, new_values);
  EXECUTE definition;
END $$;

NOTIFY pgrst, 'reload schema';
COMMIT;
