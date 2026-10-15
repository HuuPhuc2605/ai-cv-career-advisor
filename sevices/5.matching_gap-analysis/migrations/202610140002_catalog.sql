-- Matcher owns approved immutable career criteria. No production data is seeded.
BEGIN;
CREATE TABLE public.matcher_catalog_versions (
 id text PRIMARY KEY, career_id text NOT NULL, title text NOT NULL,
 version integer NOT NULL CHECK(version>0), language text NOT NULL CHECK(language IN ('vi','en')),
 source_kind text NOT NULL CHECK(source_kind IN ('catalog','sample_jd')),
 source_uri text NOT NULL, collected_at timestamptz NOT NULL,
 review_status text NOT NULL CHECK(review_status IN ('draft','approved','withdrawn')),
 reviewed_by text, reviewed_at timestamptz, data jsonb NOT NULL,
 UNIQUE(career_id,version),
 CHECK(data->>'documentType'='jd'),
 CHECK(review_status<>'approved' OR (reviewed_by IS NOT NULL AND reviewed_at IS NOT NULL))
);
ALTER TABLE public.matcher_catalog_versions ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON public.matcher_catalog_versions FROM PUBLIC,anon,authenticated;
GRANT ALL ON public.matcher_catalog_versions TO service_role;
CREATE FUNCTION public.matcher_catalog_immutable() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
 IF OLD.review_status IN ('approved','withdrawn') AND
 (NEW.data IS DISTINCT FROM OLD.data OR NEW.version<>OLD.version OR NEW.career_id<>OLD.career_id
  OR NEW.title<>OLD.title OR NEW.source_kind<>OLD.source_kind OR NEW.source_uri<>OLD.source_uri
  OR NEW.language<>OLD.language OR NEW.collected_at<>OLD.collected_at) THEN
  RAISE EXCEPTION 'Create a new catalog version' USING ERRCODE='23505';
 END IF;
 RETURN NEW;
END $$;
CREATE TRIGGER matcher_catalog_immutable BEFORE UPDATE ON public.matcher_catalog_versions
 FOR EACH ROW EXECUTE FUNCTION public.matcher_catalog_immutable();
CREATE FUNCTION public.matcher_catalog_list() RETURNS jsonb LANGUAGE sql SECURITY DEFINER
 SET search_path=public,pg_temp AS $$
 SELECT coalesce(jsonb_agg(jsonb_build_object('referenceId',id,'careerId',career_id,
 'title',title,'version',version,'language',language,'sourceKind',source_kind,
 'sourceUri',source_uri,'collectedAt',collected_at)),'[]'::jsonb)
 FROM (SELECT DISTINCT ON(career_id) * FROM matcher_catalog_versions
 WHERE review_status='approved' ORDER BY career_id,version DESC) c;
$$;
REVOKE ALL ON FUNCTION public.matcher_catalog_list() FROM PUBLIC,anon,authenticated;
GRANT EXECUTE ON FUNCTION public.matcher_catalog_list() TO service_role;
NOTIFY pgrst,'reload schema';
COMMIT;
