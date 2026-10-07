-- Prepared only: inspect legacy cvs/cv_analyses schema and permissions before applying.

BEGIN;
SET LOCAL search_path = public, pg_catalog;


CREATE TABLE IF NOT EXISTS parser_account_locks (
	user_id VARCHAR(100) NOT NULL,
	PRIMARY KEY (user_id)
)

;

ALTER TABLE public.parser_account_locks ENABLE ROW LEVEL SECURITY;

REVOKE ALL ON public.parser_account_locks FROM PUBLIC;


CREATE TABLE IF NOT EXISTS parser_deletions (
	user_id VARCHAR(100) NOT NULL,
	request_id VARCHAR(200) NOT NULL,
	created_at TIMESTAMP WITH TIME ZONE NOT NULL,
	PRIMARY KEY (user_id)
)

;

ALTER TABLE public.parser_deletions ENABLE ROW LEVEL SECURITY;

REVOKE ALL ON public.parser_deletions FROM PUBLIC;


CREATE TABLE IF NOT EXISTS parser_jobs (
	id VARCHAR(64) NOT NULL,
	event_id VARCHAR(200) NOT NULL,
	task_id VARCHAR(200) NOT NULL,
	cv_id VARCHAR(200) NOT NULL,
	user_id VARCHAR(100) NOT NULL,
	version INTEGER NOT NULL,
	attempt INTEGER NOT NULL,
	failures INTEGER NOT NULL,
	request JSON NOT NULL,
	state VARCHAR(20) NOT NULL,
	lease_token VARCHAR(64),
	lease_until TIMESTAMP WITH TIME ZONE,
	result JSON,
	created_at TIMESTAMP WITH TIME ZONE NOT NULL,
	PRIMARY KEY (id),
	UNIQUE (event_id)
)

;

ALTER TABLE public.parser_jobs ENABLE ROW LEVEL SECURITY;

REVOKE ALL ON public.parser_jobs FROM PUBLIC;


CREATE TABLE IF NOT EXISTS parser_outbox (
	id VARCHAR(64) NOT NULL,
	job_id VARCHAR(64) NOT NULL,
	routing_key VARCHAR(100) NOT NULL,
	payload JSON NOT NULL,
	sent_at TIMESTAMP WITH TIME ZONE,
	PRIMARY KEY (id),
	UNIQUE (job_id)
)

;

ALTER TABLE public.parser_outbox ENABLE ROW LEVEL SECURITY;

REVOKE ALL ON public.parser_outbox FROM PUBLIC;


CREATE TABLE IF NOT EXISTS parser_revisions (
	id VARCHAR(64) NOT NULL,
	cv_id VARCHAR(200) NOT NULL,
	user_id VARCHAR(100) NOT NULL,
	parent_id VARCHAR(64) NOT NULL,
	data JSON NOT NULL,
	confirmed BOOLEAN NOT NULL,
	created_at TIMESTAMP WITH TIME ZONE NOT NULL,
	PRIMARY KEY (id)
)

;

ALTER TABLE public.parser_revisions ENABLE ROW LEVEL SECURITY;

REVOKE ALL ON public.parser_revisions FROM PUBLIC;

CREATE INDEX IF NOT EXISTS parser_jobs_recovery ON public.parser_jobs(state,lease_until);

CREATE INDEX IF NOT EXISTS parser_jobs_document ON public.parser_jobs(cv_id,created_at);

COMMIT;
