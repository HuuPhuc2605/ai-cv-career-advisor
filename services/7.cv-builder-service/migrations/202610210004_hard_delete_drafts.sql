BEGIN;

-- A draft stays as a tombstone while its private PDF cleanup is pending. Once
-- all associated objects are removed, the row can be physically deleted.
CREATE OR REPLACE FUNCTION public.cv_builder_purge(p_id uuid) RETURNS void
LANGUAGE plpgsql SECURITY DEFINER SET search_path=public,pg_temp AS $$
BEGIN
 INSERT INTO cv_builder_cleanup(object_key,draft_id,not_before)
  SELECT object_key,draft_id,clock_timestamp()+interval '180 seconds'
  FROM cv_builder_jobs WHERE draft_id=p_id AND object_key IS NOT NULL
  ON CONFLICT(object_key) DO UPDATE SET
   not_before=greatest(cv_builder_cleanup.not_before,excluded.not_before),cleaned_at=NULL;

 UPDATE cv_builder_drafts SET deleted_at=coalesce(deleted_at,now()),version=version+1,
  source='{}',cv=NULL,profile='{}',selections='[]',sections='[]',preview=NULL,
  preview_hash=NULL,approved_revision=NULL
 WHERE id=p_id AND deleted_at IS NULL;
 DELETE FROM cv_builder_jobs WHERE draft_id=p_id;
 DELETE FROM cv_builder_revisions WHERE draft_id=p_id;
 DELETE FROM cv_builder_requests WHERE draft_id=p_id;

 DELETE FROM cv_builder_drafts d WHERE d.id=p_id AND d.deleted_at IS NOT NULL
  AND NOT EXISTS(SELECT 1 FROM cv_builder_cleanup c WHERE c.draft_id=d.id AND c.cleaned_at IS NULL);
END $$;

CREATE FUNCTION public.cv_builder_cleanup_hard_delete() RETURNS trigger
LANGUAGE plpgsql SECURITY DEFINER SET search_path=public,pg_temp AS $$
BEGIN
 IF NEW.cleaned_at IS NOT NULL AND OLD.cleaned_at IS DISTINCT FROM NEW.cleaned_at THEN
  DELETE FROM cv_builder_drafts d WHERE d.id=NEW.draft_id AND d.deleted_at IS NOT NULL
   AND NOT EXISTS(SELECT 1 FROM cv_builder_cleanup c WHERE c.draft_id=d.id AND c.cleaned_at IS NULL)
   AND NOT EXISTS(SELECT 1 FROM cv_builder_jobs j WHERE j.draft_id=d.id)
   AND NOT EXISTS(SELECT 1 FROM cv_builder_revisions r WHERE r.draft_id=d.id)
   AND NOT EXISTS(SELECT 1 FROM cv_builder_requests q WHERE q.draft_id=d.id);
 END IF;
 RETURN NEW;
END $$;
CREATE TRIGGER cv_builder_cleanup_hard_delete
 AFTER UPDATE OF cleaned_at ON public.cv_builder_cleanup
 FOR EACH ROW EXECUTE FUNCTION public.cv_builder_cleanup_hard_delete();

REVOKE ALL ON FUNCTION public.cv_builder_cleanup_hard_delete() FROM PUBLIC,anon,authenticated;
NOTIFY pgrst,'reload schema';
COMMIT;
