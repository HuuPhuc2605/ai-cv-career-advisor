BEGIN;

-- A saved draft may outlive its GitHub/CV source. Presentation-only edits are
-- safe against that stale source because they do not change evidence, content,
-- selections, or generated sections. The API proves that restriction before
-- calling this owner/version-bound function.
CREATE OR REPLACE FUNCTION public.cv_builder_save_appearance(
  p_user_id text,
  p_draft uuid,
  p_expected_version integer,
  p_request_id uuid,
  p_profile jsonb
) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path=public,pg_temp AS $$
DECLARE
  d cv_builder_drafts%ROWTYPE;
  saved cv_builder_requests%ROWTYPE;
  body jsonb := jsonb_build_object(
    '_action', 'appearance_save',
    'expectedVersion', p_expected_version,
    'profile', p_profile
  );
  result jsonb;
BEGIN
  PERFORM public.parser_lock_account(p_user_id);
  IF EXISTS(SELECT 1 FROM parser_deletions WHERE user_id=p_user_id) THEN
    RAISE EXCEPTION 'Account deleted' USING ERRCODE='P0002';
  END IF;

  SELECT * INTO d FROM cv_builder_drafts
    WHERE id=p_draft AND user_id=p_user_id AND deleted_at IS NULL FOR UPDATE;
  IF d.id IS NULL THEN RAISE EXCEPTION 'Draft missing' USING ERRCODE='P0002'; END IF;

  SELECT * INTO saved FROM cv_builder_requests
    WHERE user_id=p_user_id AND request_id=p_request_id;
  IF saved.request_id IS NOT NULL THEN
    IF saved.draft_id<>p_draft OR saved.body IS DISTINCT FROM body THEN
      RAISE EXCEPTION 'Request conflict' USING ERRCODE='23505';
    END IF;
    RETURN saved.result;
  END IF;

  IF d.version IS DISTINCT FROM p_expected_version THEN
    RAISE EXCEPTION 'Version changed' USING ERRCODE='22023';
  END IF;

  UPDATE cv_builder_drafts
  SET profile=d.profile || jsonb_build_object(
      'accentColor', p_profile->'accentColor',
      'photoData', p_profile->'photoData',
      'headlineDetails', p_profile->'headlineDetails'
    ),
    version=version+1,
    preview=NULL,
    preview_hash=NULL,
    approved_revision=NULL
  WHERE id=p_draft
  RETURNING to_jsonb(cv_builder_drafts.*) INTO result;

  INSERT INTO cv_builder_requests(user_id,request_id,draft_id,body,result)
    VALUES(p_user_id,p_request_id,p_draft,body,result);
  RETURN result;
END $$;

REVOKE ALL ON FUNCTION public.cv_builder_save_appearance(text,uuid,integer,uuid,jsonb)
  FROM PUBLIC,anon,authenticated;
GRANT EXECUTE ON FUNCTION public.cv_builder_save_appearance(text,uuid,integer,uuid,jsonb)
  TO service_role;

NOTIFY pgrst,'reload schema';
COMMIT;
