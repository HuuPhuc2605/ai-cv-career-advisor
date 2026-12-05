BEGIN;
CREATE FUNCTION public.advisor_admin_stats(p_actor uuid) RETURNS jsonb LANGUAGE plpgsql
 SECURITY DEFINER SET search_path='' AS $$
BEGIN
 PERFORM public.user_require_admin(p_actor);
 RETURN jsonb_build_object('sessions',(SELECT count(*) FROM public.advisor_sessions),
  'turns',(SELECT coalesce(jsonb_object_agg(state,c),'{}') FROM (SELECT state,count(*) c FROM public.advisor_turns GROUP BY state) s));
END $$;
REVOKE ALL ON FUNCTION public.advisor_admin_stats(uuid) FROM PUBLIC,anon,authenticated;
GRANT EXECUTE ON FUNCTION public.advisor_admin_stats(uuid) TO service_role;
NOTIFY pgrst,'reload schema';
COMMIT;
