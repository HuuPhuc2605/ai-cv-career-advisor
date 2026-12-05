BEGIN;
CREATE FUNCTION public.parser_admin_stats(p_actor uuid) RETURNS jsonb LANGUAGE plpgsql
 SECURITY DEFINER SET search_path='' AS $$
BEGIN
 PERFORM public.user_require_admin(p_actor);
 RETURN jsonb_build_object('jobs',(SELECT coalesce(jsonb_object_agg(state,c),'{}')
  FROM (SELECT state,count(*) c FROM public.parser_jobs GROUP BY state) s));
END $$;
REVOKE ALL ON FUNCTION public.parser_admin_stats(uuid) FROM PUBLIC,anon,authenticated;
GRANT EXECUTE ON FUNCTION public.parser_admin_stats(uuid) TO service_role;
NOTIFY pgrst,'reload schema';
COMMIT;
