-- Minimal upstream contract fixture, only for a new isolated matcher_test DB.
CREATE ROLE anon NOLOGIN;
CREATE ROLE authenticated NOLOGIN;
CREATE ROLE service_role NOLOGIN BYPASSRLS;
GRANT service_role TO matcher_test;
CREATE TABLE public.cvs(id text PRIMARY KEY,user_id text NOT NULL,deleted_at timestamptz,document_type text DEFAULT 'cv');
CREATE TABLE public.workflows(id text PRIMARY KEY,user_id text NOT NULL,cv_id text REFERENCES cvs,
 current_state text NOT NULL,status text NOT NULL,retry_count integer NOT NULL DEFAULT 0,
 deleted_at timestamptz,started_at timestamptz DEFAULT now());
CREATE TABLE public.workflow_histories(id bigint GENERATED ALWAYS AS IDENTITY,task_id text,
 from_state text,to_state text,event text,triggered_by text);
CREATE TABLE public.workflow_outbox(id bigint GENERATED ALWAYS AS IDENTITY,event_key text UNIQUE,
 routing_key text NOT NULL,task_id text,payload jsonb,published_at timestamptz);
CREATE TABLE public.parser_revisions(id text PRIMARY KEY,cv_id text REFERENCES cvs,user_id text NOT NULL,
 parent_id text REFERENCES parser_revisions,confirmed boolean NOT NULL,data jsonb NOT NULL);
CREATE TABLE public.parser_deletions(user_id text PRIMARY KEY);
CREATE FUNCTION public.parser_lock_account(p_user_id text) RETURNS void LANGUAGE sql AS $$
 SELECT pg_advisory_xact_lock(hashtextextended(p_user_id,0));
$$;
GRANT USAGE ON SCHEMA public TO service_role;
