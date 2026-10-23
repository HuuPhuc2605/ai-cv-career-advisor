-- User owner. Apply after profiles/consents; bootstrap is a separate DBA operation.
BEGIN;
CREATE TABLE public.user_access_controls (
 user_id uuid PRIMARY KEY REFERENCES auth.users(id) ON DELETE CASCADE,
 role text NOT NULL DEFAULT 'user' CHECK(role IN ('user','admin')),
 blocked boolean NOT NULL DEFAULT false,
 version integer NOT NULL DEFAULT 1 CHECK(version>0), updated_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE public.user_admin_audit (
 id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY, actor_id uuid NOT NULL,
 action text NOT NULL, target_id text NOT NULL, changes jsonb NOT NULL,
 created_at timestamptz NOT NULL DEFAULT now()
);
ALTER TABLE public.user_access_controls ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.user_admin_audit ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON public.user_access_controls,public.user_admin_audit FROM PUBLIC,anon,authenticated,service_role;

CREATE FUNCTION public.user_access(p_user_id uuid DEFAULT NULL) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path='' AS $$
DECLARE owner uuid; row public.user_access_controls%ROWTYPE;
BEGIN
 IF auth.role()='service_role' THEN owner=p_user_id;
 ELSE owner=auth.uid();
  IF p_user_id IS NOT NULL AND p_user_id IS DISTINCT FROM owner THEN
   RAISE EXCEPTION 'Access denied' USING ERRCODE='42501'; END IF;
 END IF;
 IF owner IS NULL OR NOT EXISTS(SELECT 1 FROM auth.users WHERE id=owner AND email_confirmed_at IS NOT NULL
   AND NOT coalesce(is_anonymous,false)) THEN RAISE EXCEPTION 'Access denied' USING ERRCODE='42501'; END IF;
 SELECT * INTO row FROM public.user_access_controls WHERE user_id=owner;
 RETURN jsonb_build_object('userId',owner,'role',coalesce(row.role,'user'),'blocked',coalesce(row.blocked,false),
  'version',coalesce(row.version,0));
END $$;
REVOKE ALL ON FUNCTION public.user_access(uuid) FROM PUBLIC,anon;
GRANT EXECUTE ON FUNCTION public.user_access(uuid) TO authenticated,service_role;

-- Owner contract used by other privileged RPCs; actor must be a verified JWT subject.
CREATE FUNCTION public.user_require_admin(p_actor uuid) RETURNS void
LANGUAGE plpgsql SECURITY DEFINER SET search_path='' AS $$
DECLARE access jsonb;
BEGIN
 IF auth.role()<>'service_role' AND auth.uid() IS DISTINCT FROM p_actor THEN
  RAISE EXCEPTION 'Access denied' USING ERRCODE='42501'; END IF;
 access=public.user_access(p_actor);
 IF access->>'role'<>'admin' OR (access->>'blocked')::boolean THEN
  RAISE EXCEPTION 'Admin access required' USING ERRCODE='42501'; END IF;
END $$;
REVOKE ALL ON FUNCTION public.user_require_admin(uuid) FROM PUBLIC,anon,authenticated;
GRANT EXECUTE ON FUNCTION public.user_require_admin(uuid) TO service_role;

CREATE FUNCTION public.user_admin(p_operation text,p_args jsonb DEFAULT '{}') RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path='' AS $$
DECLARE actor uuid=auth.uid(); target uuid; old_row public.user_access_controls%ROWTYPE;
 new_row public.user_access_controls%ROWTYPE; items jsonb; n bigint; lim integer; pg integer;
 q text; cursor_id bigint; new_role text; new_blocked boolean;
BEGIN
 -- Also serialize reads of actor during mutation with concurrent privilege changes.
 IF p_operation='update' THEN PERFORM pg_advisory_xact_lock(190219,1); END IF;
 PERFORM public.user_require_admin(actor);
 IF p_operation='stats' THEN
  RETURN jsonb_build_object('accounts',(SELECT count(*) FROM auth.users WHERE NOT coalesce(is_anonymous,false)),
   'blocked',(SELECT count(*) FROM public.user_access_controls WHERE blocked),
   'admins',(SELECT count(*) FROM public.user_access_controls WHERE role='admin' AND NOT blocked));
 ELSIF p_operation='audit' THEN
  lim=greatest(1,least(50,coalesce((p_args->>'limit')::integer,20)));
  cursor_id=coalesce((p_args->>'before')::bigint,9223372036854775807);
  SELECT coalesce(jsonb_agg(to_jsonb(a)||jsonb_build_object('id',a.id::text) ORDER BY a.id DESC),'[]') INTO items
  FROM (SELECT * FROM public.user_admin_audit WHERE id<cursor_id ORDER BY id DESC LIMIT lim) a;
  RETURN jsonb_build_object('items',items,'nextCursor',CASE WHEN jsonb_array_length(items)=lim THEN items->-1->>'id' END);
 ELSIF p_operation='list' THEN
  lim=greatest(1,least(50,coalesce((p_args->>'limit')::integer,20)));
  pg=greatest(1,least(10000,coalesce((p_args->>'page')::integer,1)));
  q=left(coalesce(p_args->>'q',''),120);
  SELECT count(*) INTO n FROM auth.users u LEFT JOIN public.profiles p ON p.id=u.id
   WHERE NOT coalesce(u.is_anonymous,false) AND (strpos(lower(coalesce(u.email,'')||' '||coalesce(p.full_name,'')),lower(q))>0);
  SELECT coalesce(jsonb_agg(to_jsonb(a) ORDER BY a.id),'[]') INTO items FROM (
   SELECT u.id,u.email,coalesce(p.full_name,'') AS "fullName",u.created_at AS "createdAt",
    coalesce(c.role,'user') AS role,coalesce(c.blocked,false) AS blocked,coalesce(c.version,0) AS version
   FROM auth.users u LEFT JOIN public.profiles p ON p.id=u.id LEFT JOIN public.user_access_controls c ON c.user_id=u.id
   WHERE NOT coalesce(u.is_anonymous,false) AND strpos(lower(coalesce(u.email,'')||' '||coalesce(p.full_name,'')),lower(q))>0
   ORDER BY u.id LIMIT lim OFFSET (pg-1)*lim) a;
  RETURN jsonb_build_object('items',items,'total',n,'page',pg,'limit',lim);
 ELSIF p_operation='update' THEN
  target=(p_args->>'userId')::uuid; new_role=p_args->>'role'; new_blocked=(p_args->>'blocked')::boolean;
  IF new_role IS NULL OR new_role NOT IN ('user','admin') OR new_blocked IS NULL
   OR length(trim(coalesce(p_args->>'reason','')))=0 OR length(p_args->>'reason')>300
   OR NOT (p_args ? 'expectedVersion') THEN RAISE EXCEPTION 'Invalid update' USING ERRCODE='22023'; END IF;
  IF NOT EXISTS(SELECT 1 FROM auth.users WHERE id=target) THEN RAISE EXCEPTION 'User not found' USING ERRCODE='P0002'; END IF;
  IF new_role='admin' AND NOT EXISTS(SELECT 1 FROM auth.users WHERE id=target AND email_confirmed_at IS NOT NULL AND NOT coalesce(is_anonymous,false)) THEN
   RAISE EXCEPTION 'Verified account required for admin' USING ERRCODE='23505'; END IF;
  SELECT * INTO old_row FROM public.user_access_controls WHERE user_id=target;
  IF coalesce(old_row.version,0)<>(p_args->>'expectedVersion')::integer THEN
   RAISE EXCEPTION 'Version conflict' USING ERRCODE='23505'; END IF;
  IF actor=target AND new_blocked THEN RAISE EXCEPTION 'Cannot block yourself' USING ERRCODE='23505'; END IF;
  IF old_row.role='admin' AND NOT old_row.blocked AND (new_role<>'admin' OR new_blocked)
   AND (SELECT count(*) FROM public.user_access_controls c JOIN auth.users u ON u.id=c.user_id
     WHERE c.role='admin' AND NOT c.blocked AND u.email_confirmed_at IS NOT NULL AND NOT coalesce(u.is_anonymous,false))<=1 THEN
   RAISE EXCEPTION 'Last active admin' USING ERRCODE='23505'; END IF;
  INSERT INTO public.user_access_controls(user_id,role,blocked) VALUES(target,new_role,new_blocked)
   ON CONFLICT(user_id) DO UPDATE SET role=excluded.role,blocked=excluded.blocked,
    version=public.user_access_controls.version+1,updated_at=now() RETURNING * INTO new_row;
  INSERT INTO public.user_admin_audit(actor_id,action,target_id,changes) VALUES(actor,'account.update',target::text,
   jsonb_build_object('before',jsonb_build_object('role',coalesce(old_row.role,'user'),'blocked',coalesce(old_row.blocked,false),
   'version',coalesce(old_row.version,0)),'after',jsonb_build_object('role',new_row.role,'blocked',new_row.blocked,'version',new_row.version)));
  RETURN jsonb_build_object('userId',target,'role',new_row.role,'blocked',new_row.blocked,'version',new_row.version);
 END IF;
 RAISE EXCEPTION 'Unknown operation' USING ERRCODE='22023';
END $$;
REVOKE ALL ON FUNCTION public.user_admin(text,jsonb) FROM PUBLIC,anon,service_role;
GRANT EXECUTE ON FUNCTION public.user_admin(text,jsonb) TO authenticated;

CREATE FUNCTION public.user_account_active() RETURNS boolean LANGUAGE sql STABLE SECURITY DEFINER SET search_path='' AS $$
 SELECT auth.uid() IS NOT NULL AND NOT coalesce((SELECT blocked FROM public.user_access_controls WHERE user_id=auth.uid()),false);
$$;
REVOKE ALL ON FUNCTION public.user_account_active() FROM PUBLIC,anon;
GRANT EXECUTE ON FUNCTION public.user_account_active() TO authenticated;
CREATE POLICY profiles_active ON public.profiles AS RESTRICTIVE FOR ALL TO authenticated
 USING (public.user_account_active()) WITH CHECK (public.user_account_active());
CREATE POLICY consents_active ON public.training_consents AS RESTRICTIVE FOR ALL TO authenticated
 USING (public.user_account_active()) WITH CHECK (public.user_account_active());
NOTIFY pgrst,'reload schema';
COMMIT;
