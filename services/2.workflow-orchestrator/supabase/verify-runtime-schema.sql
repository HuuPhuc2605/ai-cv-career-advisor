-- Read-only checks after workflow-runtime-approved.sql succeeds.
SELECT public.workflow_runtime_health();
-- Expected: {"status":"ready","contractVersion":2}
SELECT to_regclass('public.workflow_outbox') AS outbox_table;
SELECT tgname, tgenabled
FROM pg_catalog.pg_trigger
WHERE tgrelid = 'public.workflows'::regclass
  AND tgname IN ('workflow_runtime_before','workflow_runtime_after');
-- Expected: two enabled triggers (normally tgenabled = O).
SELECT count(*) AS invalid_retry_attempts
FROM public.workflow_retries WHERE attempt_number < 1;
-- Expected: 0.
