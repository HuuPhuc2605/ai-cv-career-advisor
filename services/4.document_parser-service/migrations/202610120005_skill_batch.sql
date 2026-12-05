-- Additive, read-only catalog RPC. Review/apply to the Parser Supabase project.
BEGIN;
CREATE OR REPLACE FUNCTION public.parser_skills_lookup(p_names text[])
RETURNS jsonb LANGUAGE plpgsql SECURITY DEFINER SET search_path=public,pg_temp AS $$
DECLARE result jsonb;
BEGIN
 IF p_names IS NULL OR cardinality(p_names)>1000 THEN
  RAISE EXCEPTION 'Invalid skill batch' USING ERRCODE='22023';
 END IF;
 SELECT coalesce(jsonb_object_agg(q.key,q.name),'{}'::jsonb) INTO result
 FROM (
  SELECT DISTINCT ON (n.key) n.key,s.name
  FROM (SELECT DISTINCT lower(regexp_replace(trim(v),'\s+',' ','g')) AS key
        FROM unnest(p_names) AS names(v)) n
  JOIN public.skills s ON lower(regexp_replace(trim(s.name),'\s+',' ','g'))=n.key
  WHERE n.key<>'' ORDER BY n.key,s.id
 ) q;
 RETURN result;
END $$;
REVOKE ALL ON FUNCTION public.parser_skills_lookup(text[]) FROM PUBLIC,anon,authenticated;
GRANT EXECUTE ON FUNCTION public.parser_skills_lookup(text[]) TO service_role;
NOTIFY pgrst,'reload schema';
COMMIT;
