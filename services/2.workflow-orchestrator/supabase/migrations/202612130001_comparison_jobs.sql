-- Multi-target CV matching: one owner-bound comparison with durable child workflows.
-- Apply after Workflow006 and Matcher catalog/runtime migrations.
BEGIN;

CREATE TABLE public.workflow_comparisons(
    id text PRIMARY KEY,
    user_id text NOT NULL,
    cv_revision_id text NOT NULL REFERENCES public.parser_revisions(id),
    mode text NOT NULL CHECK (mode IN ('specific_jd','career_reference','all_careers')),
    candidate_total integer NOT NULL DEFAULT 0 CHECK (candidate_total >= 0),
    selected_total integer NOT NULL CHECK (selected_total BETWEEN 1 AND 20),
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),
    deleted_at timestamptz
);

CREATE TABLE public.workflow_comparison_items(
    comparison_id text NOT NULL REFERENCES public.workflow_comparisons(id) ON DELETE CASCADE,
    item_id text PRIMARY KEY,
    task_id text NOT NULL UNIQUE REFERENCES public.workflows(id) ON DELETE CASCADE,
    selection_order integer NOT NULL CHECK (selection_order BETWEEN 1 AND 20),
    target_type text NOT NULL CHECK (target_type IN ('jd','career')),
    jd_revision_id text REFERENCES public.parser_revisions(id),
    reference_id text REFERENCES public.matcher_catalog_versions(id),
    created_at timestamptz NOT NULL DEFAULT now(),
    CHECK ((target_type='jd' AND jd_revision_id IS NOT NULL AND reference_id IS NULL)
        OR (target_type='career' AND jd_revision_id IS NULL AND reference_id IS NOT NULL))
);

CREATE UNIQUE INDEX workflow_comparison_jd_target
    ON public.workflow_comparison_items(comparison_id,jd_revision_id)
    WHERE jd_revision_id IS NOT NULL;
CREATE UNIQUE INDEX workflow_comparison_reference_target
    ON public.workflow_comparison_items(comparison_id,reference_id)
    WHERE reference_id IS NOT NULL;
CREATE INDEX workflow_comparison_owner_time
    ON public.workflow_comparisons(user_id,created_at DESC,id DESC)
    WHERE deleted_at IS NULL;
CREATE INDEX workflow_comparison_items_parent
    ON public.workflow_comparison_items(comparison_id,selection_order);

ALTER TABLE public.workflow_comparisons ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.workflow_comparison_items ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON public.workflow_comparisons,public.workflow_comparison_items FROM PUBLIC,anon,authenticated;
GRANT ALL ON public.workflow_comparisons,public.workflow_comparison_items TO service_role;

CREATE OR REPLACE FUNCTION public.workflow_comparison_create(
    p_comparison_id text,
    p_user_id text,
    p_cv_revision_id text,
    p_jd_revision_ids jsonb DEFAULT '[]'::jsonb,
    p_reference_id text DEFAULT NULL,
    p_all_careers boolean DEFAULT false
)
RETURNS jsonb LANGUAGE plpgsql SECURITY DEFINER SET search_path=public,pg_temp AS $$
DECLARE
    cv parser_revisions%ROWTYPE;
    existing workflow_comparisons%ROWTYPE;
    target text;
    target_ref text;
    targets jsonb := coalesce(p_jd_revision_ids,'[]'::jsonb);
    selected integer;
    total integer;
    ordinal integer := 0;
    child_id text;
    mode_name text;
    catalog_count integer;
BEGIN
    IF p_comparison_id IS NULL OR p_comparison_id !~ '^[A-Za-z0-9_-]{1,100}$'
        OR p_user_id IS NULL OR p_cv_revision_id IS NULL THEN
        RAISE EXCEPTION 'Invalid comparison input' USING ERRCODE='22023';
    END IF;
    IF jsonb_typeof(targets) IS DISTINCT FROM 'array' THEN
        RAISE EXCEPTION 'JD targets must be an array' USING ERRCODE='22023';
    END IF;
    selected := jsonb_array_length(targets);
    IF p_all_careers AND (selected<>0 OR p_reference_id IS NOT NULL) THEN
        RAISE EXCEPTION 'Career-all mode cannot include explicit targets' USING ERRCODE='22023';
    END IF;
    IF NOT p_all_careers AND p_reference_id IS NOT NULL AND selected<>0 THEN
        RAISE EXCEPTION 'Explicit career mode cannot include JD targets' USING ERRCODE='22023';
    END IF;
    IF NOT p_all_careers AND p_reference_id IS NULL AND selected NOT BETWEEN 1 AND 5 THEN
        RAISE EXCEPTION 'Select one to five JDs' USING ERRCODE='22023';
    END IF;
    IF NOT p_all_careers AND p_reference_id IS NOT NULL AND selected<>0 THEN
        RAISE EXCEPTION 'Select exactly one comparison mode' USING ERRCODE='22023';
    END IF;
    IF selected > 0 AND (SELECT count(*) FROM jsonb_array_elements_text(targets))
        <> (SELECT count(DISTINCT value) FROM jsonb_array_elements_text(targets)) THEN
        RAISE EXCEPTION 'Duplicate JD target' USING ERRCODE='22023';
    END IF;

    PERFORM parser_lock_account(p_user_id);
    IF EXISTS(SELECT 1 FROM parser_deletions WHERE user_id=p_user_id) THEN
        RAISE EXCEPTION 'Account unavailable' USING ERRCODE='42501';
    END IF;
    SELECT * INTO cv FROM parser_revisions
    WHERE id=p_cv_revision_id AND user_id=p_user_id AND confirmed;
    IF cv.id IS NULL OR cv.data->>'documentType' IS DISTINCT FROM 'cv'
        OR NOT EXISTS(SELECT 1 FROM cvs WHERE id=cv.cv_id AND user_id=p_user_id AND deleted_at IS NULL)
        OR EXISTS(SELECT 1 FROM parser_revisions WHERE parent_id=cv.id) THEN
        RAISE EXCEPTION 'Confirmed owned CV required' USING ERRCODE='42501';
    END IF;

    SELECT * INTO existing FROM workflow_comparisons
    WHERE id=p_comparison_id AND user_id=p_user_id AND deleted_at IS NULL;
    IF existing.id IS NOT NULL THEN
        IF existing.cv_revision_id<>p_cv_revision_id
            OR (existing.mode='specific_jd' AND (
                existing.selected_total<>selected
                OR EXISTS(SELECT 1 FROM workflow_comparison_items old
                    WHERE old.comparison_id=existing.id AND old.jd_revision_id IS NOT NULL
                    AND NOT EXISTS(SELECT 1 FROM jsonb_array_elements_text(targets) incoming(value)
                        WHERE incoming.value=old.jd_revision_id))))
            OR (existing.mode='career_reference' AND (p_reference_id IS NULL OR NOT EXISTS(
                SELECT 1 FROM workflow_comparison_items old
                WHERE old.comparison_id=existing.id AND old.reference_id=p_reference_id)))
            OR (existing.mode='all_careers' AND NOT p_all_careers) THEN
            RAISE EXCEPTION 'Comparison request identity conflict' USING ERRCODE='23505';
        END IF;
        RETURN jsonb_build_object('comparisonId',existing.id,'state','RUNNING');
    END IF;

    IF p_all_careers THEN
        -- High-recall first pass. The official score is still produced by the
        -- child matcher; this query only limits work for the initial release.
        SELECT count(*) INTO total
        FROM (
            SELECT DISTINCT ON (career_id) id
            FROM matcher_catalog_versions
            WHERE review_status='approved'
            ORDER BY career_id,version DESC
        ) approved_catalog;
        IF total=0 THEN RAISE EXCEPTION 'Career catalog is empty' USING ERRCODE='P0002'; END IF;
        SELECT coalesce(jsonb_agg(id ORDER BY overlap DESC,title), '[]'::jsonb)
        INTO targets
        FROM (
            SELECT c.id,c.title,
                (SELECT count(*) FROM jsonb_array_elements_text(
                    CASE WHEN jsonb_typeof(c.data->'skills')='array' THEN c.data->'skills' ELSE '[]'::jsonb END
                ) required
                 WHERE EXISTS(
                     SELECT 1 FROM jsonb_array_elements_text(
                         CASE WHEN jsonb_typeof(cv.data->'skills')='array' THEN cv.data->'skills' ELSE '[]'::jsonb END
                     ) candidate
                     WHERE lower(candidate)=lower(required))) AS overlap
            FROM (
                SELECT DISTINCT ON (career_id) id,title,data
                FROM matcher_catalog_versions
                WHERE review_status='approved'
                ORDER BY career_id,version DESC
            ) c
            ORDER BY overlap DESC,c.title,c.id
            LIMIT 15
        ) shortlist;
        selected := jsonb_array_length(targets);
        mode_name := 'all_careers';
    ELSIF p_reference_id IS NOT NULL THEN
        SELECT count(*) INTO catalog_count FROM matcher_catalog_versions
        WHERE id=p_reference_id AND review_status='approved';
        IF catalog_count<>1 THEN RAISE EXCEPTION 'Approved career reference required' USING ERRCODE='42501'; END IF;
        total := 1; selected := 1; mode_name := 'career_reference';
        targets := jsonb_build_array(p_reference_id);
    ELSE
        total := selected; mode_name := 'specific_jd';
    END IF;

    IF selected<1 OR selected>20 THEN
        RAISE EXCEPTION 'Comparison target count is out of range' USING ERRCODE='22023';
    END IF;
    INSERT INTO workflow_comparisons(id,user_id,cv_revision_id,mode,candidate_total,selected_total)
    VALUES(p_comparison_id,p_user_id,p_cv_revision_id,mode_name,total,selected);

    FOR target IN SELECT value FROM jsonb_array_elements_text(targets) LOOP
        ordinal := ordinal+1;
        child_id := p_comparison_id||'_'||lpad(ordinal::text,2,'0');
        IF mode_name='specific_jd' THEN
            SELECT pr.id INTO target_ref FROM parser_revisions pr
            WHERE pr.id=target AND pr.user_id=p_user_id AND pr.confirmed AND pr.data->>'documentType'='jd'
                AND NOT EXISTS(SELECT 1 FROM parser_revisions newer WHERE newer.parent_id=pr.id);
            IF target_ref IS NULL OR NOT EXISTS(SELECT 1 FROM cvs WHERE id=(SELECT cv_id FROM parser_revisions WHERE id=target_ref)
                AND user_id=p_user_id AND deleted_at IS NULL) THEN
                RAISE EXCEPTION 'Confirmed owned JD required' USING ERRCODE='42501';
            END IF;
            INSERT INTO workflows(id,user_id,cv_id,current_state,status)
            VALUES(child_id,p_user_id,cv.cv_id,'MATCHING','PROCESSING');
            INSERT INTO workflow_comparison_items(comparison_id,item_id,task_id,selection_order,target_type,jd_revision_id)
            VALUES(p_comparison_id,child_id,child_id,ordinal,'jd',target);
            INSERT INTO workflow_jd_inputs(task_id,cv_revision_id,jd_revision_id)
            VALUES(child_id,cv.id,target);
            INSERT INTO workflow_histories(task_id,from_state,to_state,event,triggered_by)
            VALUES(child_id,'PENDING','MATCHING','START','COMPARISON');
        ELSE
            INSERT INTO workflows(id,user_id,cv_id,current_state,status)
            VALUES(child_id,p_user_id,cv.cv_id,'MATCHING','PROCESSING');
            INSERT INTO workflow_comparison_items(comparison_id,item_id,task_id,selection_order,target_type,reference_id)
            VALUES(p_comparison_id,child_id,child_id,ordinal,'career',target);
            INSERT INTO workflow_jd_inputs(task_id,cv_revision_id,reference_id)
            VALUES(child_id,cv.id,target);
            INSERT INTO workflow_histories(task_id,from_state,to_state,event,triggered_by)
            VALUES(child_id,'PENDING','MATCHING','START','COMPARISON');
        END IF;
        INSERT INTO workflow_outbox(event_key,routing_key,task_id,payload)
        VALUES(child_id||':comparison:0','match.requested',child_id,
            jsonb_build_object('taskId',child_id,'userId',p_user_id,'attempt',0,
                'comparisonId',p_comparison_id,'occurredAt',now()));
    END LOOP;
    RETURN jsonb_build_object('comparisonId',p_comparison_id,'state','RUNNING',
        'mode',mode_name,'candidateTotal',total,'selectedTotal',selected);
END $$;

CREATE OR REPLACE FUNCTION public.workflow_comparison_read(p_comparison_id text,p_user_id text)
RETURNS jsonb LANGUAGE plpgsql SECURITY DEFINER SET search_path=public,pg_temp AS $$
DECLARE result jsonb; parent workflow_comparisons%ROWTYPE; completed integer; failed integer; terminal integer;
BEGIN
    SELECT * INTO parent FROM workflow_comparisons
    WHERE id=p_comparison_id AND user_id=p_user_id AND deleted_at IS NULL;
    IF parent.id IS NULL OR EXISTS(SELECT 1 FROM parser_deletions WHERE user_id=p_user_id) THEN
        RAISE EXCEPTION 'Comparison not found' USING ERRCODE='P0002';
    END IF;
    SELECT count(*) FILTER(WHERE coalesce(r.state,'PENDING')='COMPLETED'),
           count(*) FILTER(WHERE coalesce(r.state,'PENDING') IN ('FAILED')
               OR w.current_state IN ('FAILED','CANCELLED')),
           count(*) FILTER(WHERE coalesce(r.state,'PENDING') IN ('COMPLETED','FAILED')
               OR w.current_state IN ('FAILED','CANCELLED'))
    INTO completed,failed,terminal
    FROM workflow_comparison_items i
    JOIN workflows w ON w.id=i.task_id
    LEFT JOIN matcher_jd_runs r ON r.task_id=i.task_id
    WHERE i.comparison_id=parent.id;
    SELECT coalesce(jsonb_agg(jsonb_build_object(
        'itemId',i.item_id,'taskId',i.task_id,'selectionOrder',i.selection_order,
        'targetType',i.target_type,'jdRevisionId',i.jd_revision_id,'referenceId',i.reference_id,
        'target',coalesce(jd.original_filename,cat.title,'Mục tiêu '||i.selection_order),
        'state',CASE WHEN w.current_state IN ('FAILED','CANCELLED') THEN w.current_state ELSE coalesce(r.state,'PENDING') END,
        'score',CASE WHEN r.state='COMPLETED' THEN r.result->'score' ELSE NULL END,
        'result',CASE WHEN r.state='COMPLETED' THEN r.result ELSE NULL END,
        'errorCode',r.error_code
    ) ORDER BY CASE WHEN r.state='COMPLETED' THEN 0 ELSE 1 END,
        CASE WHEN r.state='COMPLETED' THEN -(r.result->>'score')::numeric ELSE 0 END,
        i.selection_order), '[]'::jsonb) INTO result
    FROM workflow_comparison_items i
    JOIN workflows w ON w.id=i.task_id
    JOIN workflow_jd_inputs wi ON wi.task_id=i.task_id
    LEFT JOIN parser_revisions jr ON jr.id=wi.jd_revision_id
    LEFT JOIN cvs jd ON jd.id=jr.cv_id AND jd.deleted_at IS NULL
    LEFT JOIN matcher_catalog_versions cat ON cat.id=wi.reference_id
    LEFT JOIN matcher_jd_runs r ON r.task_id=i.task_id
    WHERE i.comparison_id=parent.id;
    RETURN jsonb_build_object(
        'comparisonId',parent.id,'cvRevisionId',parent.cv_revision_id,'mode',parent.mode,
        'state',CASE WHEN terminal=parent.selected_total AND completed>0 THEN 'COMPLETED'
            WHEN terminal=parent.selected_total THEN 'FAILED' ELSE 'RUNNING' END,
        'partial',failed>0 AND completed>0,'candidateTotal',parent.candidate_total,
        'selectedTotal',parent.selected_total,'completedCount',completed,'failedCount',failed,
        'items',result
    );
END $$;

REVOKE ALL ON FUNCTION public.workflow_comparison_create(text,text,text,jsonb,text,boolean) FROM PUBLIC,anon,authenticated;
REVOKE ALL ON FUNCTION public.workflow_comparison_read(text,text) FROM PUBLIC,anon,authenticated;
GRANT EXECUTE ON FUNCTION public.workflow_comparison_create(text,text,text,jsonb,text,boolean) TO service_role;
GRANT EXECUTE ON FUNCTION public.workflow_comparison_read(text,text) TO service_role;
NOTIFY pgrst,'reload schema';
COMMIT;
