-- Matcher owner; requires User Admin002 and Matcher001-004.
BEGIN;
ALTER TABLE public.skills ADD COLUMN admin_version integer NOT NULL DEFAULT 0;
ALTER TABLE public.skills ADD COLUMN admin_disabled boolean NOT NULL DEFAULT false;
ALTER TABLE public.matcher_catalog_versions ADD COLUMN publication_status text NOT NULL DEFAULT 'published'
 CHECK(publication_status IN ('published','withdrawn'));
CREATE TABLE public.matcher_admin_drafts (
 id text PRIMARY KEY, career_id text NOT NULL, version integer NOT NULL CHECK(version>0),
 source_kind text NOT NULL CHECK(source_kind IN ('catalog','sample_jd')),
 payload jsonb NOT NULL, data jsonb NOT NULL, edit_version integer NOT NULL DEFAULT 1,
 status text NOT NULL DEFAULT 'draft' CHECK(status IN ('draft','approved','published','withdrawn')),
 reviewed_by uuid, reviewed_at timestamptz, created_at timestamptz NOT NULL DEFAULT now(),
 UNIQUE(career_id,version)
);
CREATE TABLE public.matcher_admin_audit (
 id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY, actor_id uuid NOT NULL,
 action text NOT NULL, target_id text NOT NULL, changes jsonb NOT NULL,
 created_at timestamptz NOT NULL DEFAULT now()
);
ALTER TABLE public.matcher_admin_drafts ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.matcher_admin_audit ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON public.matcher_admin_drafts,public.matcher_admin_audit FROM PUBLIC,anon,authenticated,service_role;
-- No runtime script may insert/delete snapshots outside the audited RPC.
REVOKE INSERT,UPDATE,DELETE,TRUNCATE ON public.matcher_catalog_versions FROM service_role;

CREATE FUNCTION public.matcher_admin(p_actor uuid,p_operation text,p_args jsonb DEFAULT '{}') RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path='' AS $$
DECLARE items jsonb; n bigint; lim integer; pg integer; q text; entity text; kind text;
 d public.matcher_admin_drafts%ROWTYPE; v integer; status_before text; old_skill public.skills%ROWTYPE;
 v_payload jsonb; snapshot jsonb; identifier text; next_status text; cursor_id bigint;
BEGIN
 -- Shared with User role changes; actor cannot lose privilege between check and commit.
 IF p_operation NOT IN ('catalog','skills','audit','stats') THEN PERFORM pg_advisory_xact_lock(190219,1); END IF;
 PERFORM public.user_require_admin(p_actor);
 lim=greatest(1,least(50,coalesce((p_args->>'limit')::integer,20)));
 pg=greatest(1,least(10000,coalesce((p_args->>'page')::integer,1)));
 q=left(coalesce(p_args->>'q',''),120);
 entity=p_args->>'id';
 IF p_operation='stats' THEN
  RETURN jsonb_build_object('references',(SELECT count(*) FROM public.matcher_catalog_versions WHERE publication_status='published' AND review_status='approved'),
   'drafts',(SELECT count(*) FROM public.matcher_admin_drafts WHERE status='draft'),
   'skills',(SELECT count(*) FROM public.skills WHERE NOT admin_disabled),
   'runs',(SELECT coalesce(jsonb_object_agg(state,c),'{}') FROM (SELECT state,count(*) c FROM public.matcher_jd_runs GROUP BY state) s));
 ELSIF p_operation='audit' THEN
  cursor_id=coalesce((p_args->>'before')::bigint,9223372036854775807);
  SELECT coalesce(jsonb_agg(to_jsonb(a)||jsonb_build_object('id',a.id::text) ORDER BY a.id DESC),'[]') INTO items
   FROM (SELECT * FROM public.matcher_admin_audit WHERE id<cursor_id ORDER BY id DESC LIMIT lim) a;
  RETURN jsonb_build_object('items',items,'nextCursor',CASE WHEN jsonb_array_length(items)=lim THEN items->-1->>'id' END);
 ELSIF p_operation='skills' THEN
  SELECT count(*) INTO n FROM public.skills WHERE strpos(lower(name),lower(q))>0;
  SELECT coalesce(jsonb_agg(to_jsonb(s) ORDER BY s.name,s.id),'[]') INTO items FROM (
   SELECT id,name,category,coalesce(description,'') description,admin_version AS version,admin_disabled AS disabled
   FROM public.skills WHERE strpos(lower(name),lower(q))>0 ORDER BY name,id LIMIT lim OFFSET (pg-1)*lim) s;
  RETURN jsonb_build_object('items',items,'total',n,'page',pg,'limit',lim);
 ELSIF p_operation='catalog' THEN
  kind=p_args->>'kind';
  WITH all_items AS (
   SELECT id,career_id,version,source_kind,payload,data,edit_version,status,created_at FROM public.matcher_admin_drafts
   UNION ALL SELECT c.id,c.career_id,c.version,c.source_kind,
    jsonb_build_object('careerId',c.career_id,'title',c.title,'sourceKind',c.source_kind,'language',c.language,
     'sourceUri',c.source_uri,'collectedAt',c.collected_at,'level','reference','requirements',c.data->'requirements'),
    c.data,0,CASE WHEN c.publication_status='withdrawn' OR c.review_status='withdrawn' THEN 'withdrawn' ELSE 'published' END,c.collected_at
   FROM public.matcher_catalog_versions c WHERE NOT EXISTS(SELECT 1 FROM public.matcher_admin_drafts existing_draft WHERE existing_draft.id=c.id)
  ), filtered AS (SELECT * FROM all_items filtered_source WHERE (kind IS NULL OR source_kind=kind)
    AND strpos(lower(filtered_source.payload->>'title'),lower(q))>0)
  SELECT (SELECT count(*) FROM filtered),coalesce((SELECT jsonb_agg(to_jsonb(s) ORDER BY s.created_at DESC,s.id)
   FROM (SELECT * FROM filtered ORDER BY created_at DESC,id LIMIT lim OFFSET (pg-1)*lim) s),'[]') INTO n,items;
  RETURN jsonb_build_object('items',items,'total',n,'page',pg,'limit',lim);
 END IF;
 IF length(trim(coalesce(p_args->>'reason','')))=0 OR length(p_args->>'reason')>300 THEN
  RAISE EXCEPTION 'Reason required' USING ERRCODE='22023'; END IF;
 IF p_operation IN ('skill.create','skill.update') THEN
  v_payload=p_args->'payload';
  IF nullif(trim(v_payload->>'name'),'') IS NULL OR length(v_payload->>'name')>200
    OR length(coalesce(v_payload->>'description',''))>3000 OR length(coalesce(v_payload->>'category',''))>100
    OR jsonb_typeof(v_payload->'disabled') IS DISTINCT FROM 'boolean' THEN
   RAISE EXCEPTION 'Invalid skill' USING ERRCODE='22023'; END IF;
  IF EXISTS(SELECT 1 FROM public.skills WHERE lower(trim(name))=lower(trim(v_payload->>'name'))
    AND (p_operation='skill.create' OR id IS DISTINCT FROM entity)) THEN
   RAISE EXCEPTION 'Skill name already exists' USING ERRCODE='23505'; END IF;
  IF p_operation='skill.create' THEN
   identifier='skill_'||gen_random_uuid()::text;
   INSERT INTO public.skills(id,name,category,description,admin_version,admin_disabled)
    VALUES(identifier,trim(v_payload->>'name'),v_payload->>'category',v_payload->>'description',1,(v_payload->>'disabled')::boolean);
   v=1;
  ELSE
   SELECT * INTO old_skill FROM public.skills WHERE id=entity FOR UPDATE;
   IF old_skill.id IS NULL THEN RAISE EXCEPTION 'Not found' USING ERRCODE='P0002'; END IF;
   IF (p_args->>'expectedVersion')::integer IS DISTINCT FROM old_skill.admin_version THEN
    RAISE EXCEPTION 'Conflict' USING ERRCODE='23505'; END IF;
   v=old_skill.admin_version+1; identifier=entity;
   UPDATE public.skills SET name=trim(v_payload->>'name'),category=v_payload->>'category',description=v_payload->>'description',
    admin_disabled=(v_payload->>'disabled')::boolean,admin_version=v WHERE id=entity;
  END IF;
  INSERT INTO public.matcher_admin_audit(actor_id,action,target_id,changes) VALUES(p_actor,p_operation,identifier,
   jsonb_build_object('version',v,'disabled',(v_payload->>'disabled')::boolean));
  RETURN jsonb_build_object('id',identifier,'version',v);
 END IF;
 IF p_operation='create' THEN
  v_payload=p_args->'payload'; snapshot=p_args->'data'; identifier='ref_'||gen_random_uuid()::text;
  -- Versions are reserved across drafts and imported immutable snapshots.
  SELECT coalesce(max(version),0)+1 INTO v FROM (
   SELECT version FROM public.matcher_admin_drafts WHERE career_id=v_payload->>'careerId'
   UNION ALL SELECT version FROM public.matcher_catalog_versions WHERE career_id=v_payload->>'careerId') z;
  INSERT INTO public.matcher_admin_drafts(id,career_id,version,source_kind,payload,data)
   VALUES(identifier,v_payload->>'careerId',v,v_payload->>'sourceKind',v_payload,snapshot) RETURNING * INTO d;
 ELSE
  SELECT * INTO d FROM public.matcher_admin_drafts WHERE id=entity FOR UPDATE;
  IF d.id IS NULL AND p_operation='withdraw' THEN
   IF (p_args->>'expectedVersion')::integer IS DISTINCT FROM 0 THEN RAISE EXCEPTION 'Conflict' USING ERRCODE='23505'; END IF;
   SELECT career_id,source_kind INTO identifier,kind FROM public.matcher_catalog_versions WHERE id=entity;
   IF identifier IS NULL THEN RAISE EXCEPTION 'Not found' USING ERRCODE='P0002'; END IF;
   UPDATE public.matcher_catalog_versions SET publication_status='withdrawn' WHERE career_id=identifier AND source_kind=kind;
   UPDATE public.matcher_admin_drafts SET status='withdrawn',edit_version=edit_version+1 WHERE career_id=identifier AND source_kind=kind;
   INSERT INTO public.matcher_admin_audit(actor_id,action,target_id,changes) VALUES(p_actor,'withdraw',entity,'{"status":"withdrawn"}');
   RETURN jsonb_build_object('id',entity,'status','withdrawn','edit_version',0);
  END IF;
  IF d.id IS NULL THEN RAISE EXCEPTION 'Not found' USING ERRCODE='P0002'; END IF;
  IF (p_args->>'expectedVersion')::integer IS DISTINCT FROM d.edit_version THEN RAISE EXCEPTION 'Conflict' USING ERRCODE='23505'; END IF;
  status_before=d.status;
  IF p_operation='save' AND d.status='draft' THEN
   v_payload=p_args->'payload'; snapshot=p_args->'data';
   IF v_payload->>'careerId' IS DISTINCT FROM d.career_id OR v_payload->>'sourceKind' IS DISTINCT FROM d.source_kind THEN
    RAISE EXCEPTION 'Cannot change identity' USING ERRCODE='22023'; END IF;
   UPDATE public.matcher_admin_drafts SET payload=v_payload,data=snapshot,edit_version=edit_version+1 WHERE id=d.id RETURNING * INTO d;
  ELSIF p_operation='approve' AND d.status='draft' THEN
   UPDATE public.matcher_admin_drafts SET status='approved',reviewed_by=p_actor,reviewed_at=now(),edit_version=edit_version+1
    WHERE id=d.id RETURNING * INTO d;
  ELSIF p_operation='publish' AND d.status='approved' THEN
   IF EXISTS(SELECT 1 FROM jsonb_array_elements(d.payload->'requirements') r
      LEFT JOIN public.skills s ON s.id=r->>'skillId'
      WHERE r->>'skillId' IS NOT NULL AND (s.id IS NULL OR s.admin_disabled)) THEN
    RAISE EXCEPTION 'Skill no longer active' USING ERRCODE='23505'; END IF;
   IF EXISTS(SELECT 1 FROM public.matcher_catalog_versions WHERE career_id=d.career_id AND source_kind=d.source_kind AND version>d.version) THEN
    RAISE EXCEPTION 'Newer version already published' USING ERRCODE='23505'; END IF;
   INSERT INTO public.matcher_catalog_versions(id,career_id,title,version,language,source_kind,source_uri,collected_at,
    review_status,reviewed_by,reviewed_at,data,publication_status)
   VALUES(d.id,d.career_id,d.payload->>'title',d.version,d.payload->>'language',d.source_kind,d.payload->>'sourceUri',
    (d.payload->>'collectedAt')::timestamptz,'approved',d.reviewed_by::text,d.reviewed_at,d.data,'published');
   -- Older snapshots remain readable but cannot be selected for new workflows.
   UPDATE public.matcher_catalog_versions SET publication_status='withdrawn'
    WHERE career_id=d.career_id AND source_kind=d.source_kind AND id<>d.id;
   UPDATE public.matcher_admin_drafts SET status='published',edit_version=edit_version+1 WHERE id=d.id RETURNING * INTO d;
  ELSIF p_operation='withdraw' AND d.status IN ('approved','published') THEN
   UPDATE public.matcher_catalog_versions SET publication_status='withdrawn' WHERE career_id=d.career_id AND source_kind=d.source_kind;
   UPDATE public.matcher_admin_drafts SET status='withdrawn',edit_version=edit_version+1
    WHERE career_id=d.career_id AND source_kind=d.source_kind;
   SELECT * INTO d FROM public.matcher_admin_drafts WHERE id=entity;
  ELSE RAISE EXCEPTION 'Invalid transition' USING ERRCODE='23505'; END IF;
 END IF;
 INSERT INTO public.matcher_admin_audit(actor_id,action,target_id,changes) VALUES(p_actor,p_operation,d.id,
  jsonb_build_object('sourceVersion',d.version,'editVersion',d.edit_version,'before',status_before,'status',d.status));
 RETURN to_jsonb(d);
END $$;
REVOKE ALL ON FUNCTION public.matcher_admin(uuid,text,jsonb) FROM PUBLIC,anon,authenticated;
GRANT EXECUTE ON FUNCTION public.matcher_admin(uuid,text,jsonb) TO service_role;

CREATE OR REPLACE FUNCTION public.matcher_catalog_list() RETURNS jsonb LANGUAGE sql SECURITY DEFINER
 SET search_path='' AS $$
 SELECT coalesce(jsonb_agg(jsonb_build_object('referenceId',id,'careerId',career_id,'title',title,'version',version,
 'language',language,'sourceKind',source_kind,'sourceUri',source_uri,'collectedAt',collected_at)),'[]'::jsonb)
 FROM (SELECT DISTINCT ON(career_id,source_kind) * FROM public.matcher_catalog_versions
 WHERE review_status='approved' AND publication_status='published' ORDER BY career_id,source_kind,version DESC) c;
$$;
CREATE FUNCTION public.matcher_snapshot_no_delete() RETURNS trigger LANGUAGE plpgsql SET search_path='' AS $$
BEGIN RAISE EXCEPTION 'Snapshots cannot be deleted' USING ERRCODE='23505'; END $$;
CREATE TRIGGER matcher_snapshot_no_delete BEFORE DELETE ON public.matcher_catalog_versions
 FOR EACH ROW EXECUTE FUNCTION public.matcher_snapshot_no_delete();
NOTIFY pgrst,'reload schema';
COMMIT;

