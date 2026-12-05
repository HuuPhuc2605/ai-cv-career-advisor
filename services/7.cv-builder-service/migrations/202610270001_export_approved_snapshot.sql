BEGIN;

-- Export consumes the immutable approved revision stored in the job input.
-- It must not require the current GitHub/CV source to still exist or have the
-- same schema. Generate/preview/approve remain source-fenced in the API.
DO $$
DECLARE
  definition text;
BEGIN
  SELECT pg_get_functiondef('public.cv_builder_operation(text,text,jsonb)'::regprocedure)
    INTO definition;
  IF position('PERFORM public.cv_builder_check_source(p_user_id,d.id);' IN definition) = 0 THEN
    RAISE EXCEPTION 'cv_builder_operation source fence not found';
  END IF;
  definition := replace(
    definition,
    'PERFORM public.cv_builder_check_source(p_user_id,d.id);',
    'IF p_action <> ''export'' THEN
     PERFORM public.cv_builder_check_source(p_user_id,d.id);
   END IF;'
  );
  EXECUTE definition;
END $$;

NOTIFY pgrst, 'reload schema';
COMMIT;
