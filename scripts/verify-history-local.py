"""Isolated PostgreSQL verification. Only touches cvision-history-db/history_test."""
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]
COMMAND = ['docker', 'exec', '-i', 'cvision-history-db', 'psql', '-U', 'history_test', '-d', 'history_test', '-v', 'ON_ERROR_STOP=1']


def sql(value):
    result = subprocess.run(COMMAND, input=value, text=True, encoding='utf-8', capture_output=True)
    if result.returncode:
        raise RuntimeError(result.stderr)
    return result.stdout


sql('''DO $$ BEGIN
 IF current_database()<>'history_test' OR current_user<>'history_test' THEN RAISE EXCEPTION 'Isolated fixture database required'; END IF;
END $$;
DROP SCHEMA public CASCADE; CREATE SCHEMA public;
DO $$ BEGIN
 IF NOT EXISTS(SELECT 1 FROM pg_roles WHERE rolname='anon') THEN CREATE ROLE anon; END IF;
 IF NOT EXISTS(SELECT 1 FROM pg_roles WHERE rolname='authenticated') THEN CREATE ROLE authenticated; END IF;
 IF NOT EXISTS(SELECT 1 FROM pg_roles WHERE rolname='service_role') THEN CREATE ROLE service_role; END IF;
END $$;
CREATE TABLE cvs(id text PRIMARY KEY,user_id text,document_type text,file_type text,version int,uploaded_at timestamptz,deleted_at timestamptz);
CREATE TABLE parser_deletions(user_id text);
CREATE TABLE parser_jobs(id text PRIMARY KEY,cv_id text,user_id text,task_id text,attempt int,state text,created_at timestamptz,result jsonb);
CREATE TABLE parser_revisions(id text PRIMARY KEY,cv_id text,user_id text,parent_id text,confirmed bool,created_at timestamptz,data jsonb);
CREATE TABLE workflows(id text PRIMARY KEY,user_id text,cv_id text,started_at timestamptz,deleted_at timestamptz,current_state text,retry_count int);
CREATE TABLE workflow_jd_inputs(task_id text,cv_revision_id text,jd_revision_id text,reference_id text);
CREATE TABLE matcher_jd_runs(task_id text,user_id text,attempt int,state text,result jsonb,error_code text);
CREATE TABLE matcher_catalog_versions(id text,title text);
''')
runtime = (ROOT/'services/5.matching_gap-analysis/migrations/202610140003_runtime.sql').read_text(encoding='utf-8')
sql(runtime[runtime.index('CREATE OR REPLACE FUNCTION public.matcher_jd_read'):runtime.index('CREATE OR REPLACE FUNCTION public.matcher_jd_health')])
for migration in ['services/4.document_parser-service/migrations/202610150007_history.sql',
                  'services/5.matching_gap-analysis/migrations/202610150004_history.sql']:
    sql((ROOT/migration).read_text(encoding='utf-8'))
    print('Migration PASS:', migration)
sql('''
BEGIN;
INSERT INTO cvs(id,user_id,document_type,file_type,version,uploaded_at) VALUES
 ('cv_1','owner','cv','PDF',1,'2026-10-15T10:00Z'),('cv_2','owner','cv','PDF',1,'2026-10-15T10:00Z'),
 ('jd_1','owner','jd','PDF',1,'2026-10-15T10:00Z'),('other','other','cv','PDF',1,now());
INSERT INTO parser_jobs VALUES('job_old','cv_1','owner','task_extract',0,'COMPLETED',now()-interval '1 day','{"extractedData":{"skills":["Python"]}}'),
 ('job_new','cv_1','owner','task_extract_new',0,'FAILED',now(),'{}');
INSERT INTO parser_revisions VALUES('rev_cv','cv_1','owner','job_old',true,now(),'{}'),('rev_jd','jd_1','owner','job_jd',true,now(),'{}');
INSERT INTO workflows VALUES('match_1','owner','cv_1',now(),NULL,'COMPLETED',0);
INSERT INTO workflow_jd_inputs VALUES('match_1','rev_cv','rev_jd',NULL);
INSERT INTO matcher_jd_runs VALUES('match_1','owner',0,'COMPLETED','{"score":75,"scoreVersion":"frozen"}',NULL);
DO $$ DECLARE r jsonb; page1 jsonb; page2 jsonb; BEGIN
 r=parser_history('owner','{"operation":"filename","cvId":"cv_1","filename":"CV Example.pdf"}');
 r=parser_history('owner','{"operation":"filename","cvId":"cv_1","filename":"changed.pdf"}');
 IF (SELECT original_filename FROM cvs WHERE id='cv_1')<>'CV Example.pdf' THEN RAISE EXCEPTION 'Filename replay overwrote history'; END IF;
 page1=parser_history('owner','{"type":"cv","limit":1}');
 page2=parser_history('owner',jsonb_build_object('type','cv','limit',1,'cursorTime',page1->'next'->>'time','cursorId',page1->'next'->>'id'));
 IF page1->'items'->0->>'cvId'=page2->'items'->0->>'cvId' OR page2->'next'<>'null'::jsonb THEN RAISE EXCEPTION 'Cursor skipped/repeated equal timestamp'; END IF;
 IF jsonb_array_length(parser_history('other','{}')->'items')<>1 THEN RAISE EXCEPTION 'Owner filter failed'; END IF;
 IF jsonb_array_length(parser_history('owner','{"q":"Example"}')->'items')<>1 THEN RAISE EXCEPTION 'Filename filter failed'; END IF;
 r=parser_history('owner','{"operation":"extraction","cvId":"cv_1","jobId":"job_old"}');
 IF r->>'jobId'<>'job_old' OR r->'result'->'extractedData'->'skills'->>0<>'Python' OR r->>'latestRevisionId'<>'rev_cv' THEN RAISE EXCEPTION 'Exact historical extraction failed'; END IF;
 BEGIN PERFORM parser_history('other','{"operation":"revision","revisionId":"rev_cv"}'); RAISE EXCEPTION 'Cross owner revision leaked'; EXCEPTION WHEN no_data_found THEN NULL; END;
 r=matcher_history('owner','{"taskId":"match_1"}');
 IF r->'match'->'result'->>'scoreVersion'<>'frozen' OR r->>'target' NOT LIKE 'JD%' THEN RAISE EXCEPTION 'Frozen match lost'; END IF;
 INSERT INTO matcher_catalog_versions VALUES('ref_1','software developer');
 INSERT INTO workflows VALUES('match_2','owner','cv_1',(SELECT started_at FROM workflows WHERE id='match_1'),NULL,'COMPLETED',0);
 INSERT INTO workflow_jd_inputs VALUES('match_2','rev_cv',NULL,'ref_1');
 INSERT INTO matcher_jd_runs VALUES('match_2','owner',0,'COMPLETED','{"score":100,"scoreVersion":"catalog_frozen"}',NULL);
 r=matcher_history('owner','{"taskId":"match_2"}');
 IF r->>'target'<>'software developer' OR r->'match'->>'mode'<>'career_reference' THEN RAISE EXCEPTION 'Career history failed'; END IF;
 page1=matcher_history('owner','{"limit":1}');
 page2=matcher_history('owner',jsonb_build_object('limit',1,'cursorTime',page1->'next'->>'time','cursorId',page1->'next'->>'id'));
 IF page1->'items'->0->>'taskId'=page2->'items'->0->>'taskId' OR page2->'next'<>'null'::jsonb THEN RAISE EXCEPTION 'Matching cursor failed'; END IF;
 BEGIN PERFORM matcher_history('other','{"taskId":"match_1"}'); RAISE EXCEPTION 'Cross owner match leaked'; EXCEPTION WHEN no_data_found THEN NULL; END;
 INSERT INTO parser_revisions VALUES('rev_new','cv_1','owner','rev_cv',false,now(),'{}');
 r=matcher_history('owner','{"taskId":"match_1"}');
 IF (r->'match'->>'superseded')::boolean IS NOT TRUE OR r->'match'->'result'->>'scoreVersion'<>'frozen' THEN RAISE EXCEPTION 'Superseded result changed'; END IF;
 UPDATE cvs SET deleted_at=now() WHERE id='cv_1';
 IF jsonb_array_length(matcher_history('owner','{}')->'items')<>0 THEN RAISE EXCEPTION 'Deleted input listed'; END IF;
 BEGIN PERFORM parser_history('owner','{"operation":"extraction","cvId":"cv_1","jobId":"job_old"}'); RAISE EXCEPTION 'Deleted input readable'; EXCEPTION WHEN no_data_found THEN NULL; END;
 INSERT INTO parser_deletions VALUES('owner');
 BEGIN PERFORM matcher_history('owner','{}'); RAISE EXCEPTION 'Tombstone ignored'; EXCEPTION WHEN no_data_found THEN NULL; END;
 IF has_function_privilege('authenticated','parser_history(text,jsonb)','execute') OR has_function_privilege('anon','matcher_history(text,jsonb)','execute') THEN RAISE EXCEPTION 'Public RPC access'; END IF;
END $$;
ROLLBACK;
''')
print('PASS: owner, cursor ties, search, exact extraction, revision chain, frozen/superseded result, deletion, tombstone, RPC grants')
