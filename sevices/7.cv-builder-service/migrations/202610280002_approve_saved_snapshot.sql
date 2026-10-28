BEGIN;

-- Permit approval of a legacy draft whose source is no longer available only
-- when its editable content still equals the last approved snapshot. This is
-- deliberately separate from cv_builder_operation, whose normal approval
-- path must continue to fence against live source changes.
CREATE OR REPLACE FUNCTION public.cv_builder_approve_snapshot(
  p_user_id text,
  p_draft uuid,
  p_expected_version integer,
  p_revision_id uuid,
  p_content_hash text
) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path=public,pg_temp AS $$
DECLARE
  d cv_builder_drafts%ROWTYPE;
  previous cv_builder_revisions%ROWTYPE;
BEGIN
  PERFORM public.parser_lock_account(p_user_id);
  IF EXISTS(SELECT 1 FROM parser_deletions WHERE user_id=p_user_id) THEN
    RAISE EXCEPTION 'Account deleted' USING ERRCODE='P0002';
  END IF;

  SELECT * INTO d FROM cv_builder_drafts
    WHERE id=p_draft AND user_id=p_user_id AND deleted_at IS NULL FOR UPDATE;
  IF d.id IS NULL THEN RAISE EXCEPTION 'Draft missing' USING ERRCODE='P0002'; END IF;
  IF d.version IS DISTINCT FROM p_expected_version THEN
    RAISE EXCEPTION 'Version changed' USING ERRCODE='22023';
  END IF;
  IF d.approved_revision IS NOT NULL THEN
    RAISE EXCEPTION 'Already approved' USING ERRCODE='22023';
  END IF;

  SELECT * INTO previous FROM cv_builder_revisions
    WHERE draft_id=d.id ORDER BY version DESC LIMIT 1;
  IF previous.id IS NULL
     OR (previous.document->'sections') IS DISTINCT FROM d.sections
     OR ((previous.document->'profile') - ARRAY['accentColor','photoData','headlineDetails'])
          IS DISTINCT FROM (d.profile - ARRAY['accentColor','photoData','headlineDetails']) THEN
    RAISE EXCEPTION 'Source changed and draft content is not an appearance-only update'
      USING ERRCODE='22023';
  END IF;

  INSERT INTO cv_builder_revisions(id,draft_id,version,document,content_hash)
    VALUES(p_revision_id,d.id,d.version,jsonb_build_object('profile',d.profile,'sections',d.sections),p_content_hash);
  UPDATE cv_builder_drafts SET approved_revision=p_revision_id WHERE id=d.id RETURNING * INTO d;
  RETURN to_jsonb(d);
END $$;

REVOKE ALL ON FUNCTION public.cv_builder_approve_snapshot(text,uuid,integer,uuid,text)
  FROM PUBLIC,anon,authenticated;
GRANT EXECUTE ON FUNCTION public.cv_builder_approve_snapshot(text,uuid,integer,uuid,text)
  TO service_role;

NOTIFY pgrst,'reload schema';
COMMIT;
