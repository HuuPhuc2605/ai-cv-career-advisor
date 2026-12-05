# Workflow Orchestrator - Supabase HTTP API

Service 2 uses Java HttpClient and PostgREST, following the HTTP approach of User Service. JDBC, Hibernate/JPA runtime and automatic Flyway migrations are removed. Entity classes are now plain DTOs mapped to snake_case JSON.

```dotenv
SUPABASE_URL=https://your-project.supabase.co
SUPABASE_SECRET_KEY=sb_secret_...
SUPABASE_TIMEOUT_MS=10000
```

SUPABASE_SERVICE_ROLE_KEY (legacy JWT) is supported as a fallback. Modern secret keys are sent only in the apikey header. Workflow uses a backend key because RabbitMQ consumers and retry jobs have no user JWT; API ownership checks remain in the service.

Run from the service directory so Spring can import .env as Java properties. Values must be unquoted; literal backslashes must be escaped. Process environment takes precedence. SPRING_DATASOURCE_* and SPRING_FLYWAY_ENABLED are no longer used.

Apply these migrations in order via Supabase SQL Editor:

1. ../supabase/migrations/202610060001_create_workflow_tables.sql
2. ../supabase/migrations/202610060002_workflow_rpc.sql

The first creates four tables with backend-only RLS/grants. The second creates workflow_create and workflow_transition. Creation plus INIT history is atomic. A state transition locks the workflow row, validates the expected state/transition chain, writes history and updates state in one remote transaction. Matching/gap submits two history entries in one RPC. Dispatcher runs after the successful RPC response; no local JDBC transaction is claimed around independent HTTP requests.

Retry metadata and notifications are separate HTTP operations and do not automatically roll back with a state transition. Startup recovery uses persisted state. There is no transactional outbox; a process crash between remote commit and RabbitMQ publication remains a reliability limitation.

Build/test with Java 17: mvn test. Tests use mocked HTTP transport, never real cloud writes. They cover API key headers, JSON mapping, Instant/boolean fields, provider errors, timeout, conflicts and one RPC for matching/gap.

Live check on 2026-10-06: all four Data API table probes returned HTTP 401 Invalid API key. The migrations have NOT been applied remotely by this session. The HTTP implementation is complete but live data access/E2E remains unverified until credentials and schema/RPC are available.

Incoming JWT authentication still uses the existing HMAC implementation; Supabase JWKS migration is not part of this persistence change. Source still lacks API controllers and a matching-result consumer, so this change alone does not make the full workflow operational.

References: https://supabase.com/docs/guides/api and https://supabase.com/docs/guides/getting-started/api-keys

## Workflow primary key update - 2026-10-06

User requested workflows.id instead of workflows.task_id. PostgREST workflow filters/order/JSON mapping and fresh-install SQL/RPC now use id. API/event taskId remains the correlation identifier, mapped to workflows.id; child tables retain task_id referencing workflows.id. data.sql already defines workflows.id; its other legacy schema differences are not migrated here. No remote DDL was executed. This supersedes earlier workflow primary key task_id decisions.
