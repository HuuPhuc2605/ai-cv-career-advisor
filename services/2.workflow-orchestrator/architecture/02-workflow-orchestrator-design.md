# Workflow Orchestrator Service Design

Status: Approved for implementation by user on 2026-10-02.
Scope: fresh PostgreSQL schema, Workflow Orchestrator Java service, and integration contracts required by this service. No migration for existing data is required.

## Understanding Summary

- Build Service 2 as an asynchronous coordinator for CV parsing and matching/gap analysis.
- Use Java 17, Spring Boot 3.2, Spring StateMachine, Spring Data JPA, RabbitMQ, Redis, PostgreSQL, and WebSocket.
- Keep orchestration API internal; API Gateway remains the public boundary.
- Keep workflow state in `workflows.current_state`; `cv_analyses` contains parser-owned data but no status.
- Use one `task_id` vocabulary across API, events, and related PostgreSQL tables.
- Coordinate account deletion through User Service and acknowledge completion once per data-owning service.
- Preserve pseudonymized audit indefinitely; redact raw PII on deletion and never retain it beyond 90 days.

## Scope and Non-Goals

### In scope

- Internal workflow endpoints, state transitions, task dispatch, event consumption, retries, idempotency, notifications, DLQ alerts, startup recovery, and workflow-owned anonymization.
- Fresh-install schema changes in `data.sql` and the Service 2 Flyway migration.
- RabbitMQ contracts used by Service 2, including account-deletion request/ack and workflow email events.

### Out of scope

- Parsing CV/JD content, matching scores, recommendations, gap calculation, and embedding creation.
- Implementing the User Service deletion coordinator, Parser/Matcher/Advisor deletion consumers, or Email Adapter internals. Their contracts are specified here for integration.
- Applying DDL changes to an existing database or migrating existing rows.

## Components

| Component | Responsibility |
| --- | --- |
| `WorkflowController` | Internal user-scoped workflow APIs; obtains identity from verified JWT subject. |
| `AdminWorkflowController` | Internal admin list, force-retry, DLQ statistics/operations; requires `ROLE_ADMIN`. |
| `WorkflowApiService` | Creates workflows, checks ownership, returns state/history/retry views. |
| `StateMachineService` | Restores state, validates events, applies transitions, updates terminal status. |
| `TaskDispatcherService` | Publishes parser/matcher commands only after the state transaction commits. |
| `WorkflowStateService` | Persists workflow state and reads audit/retry data. No direct state writes outside state-machine actions. |
| `RetryHandlerService` | Persists bounded retry attempts, schedules backoff, restores pending retry after restart, compensates to FAILED. |
| `MessageProducer` / `MessageConsumer` | Serializes and routes RabbitMQ commands/results with `taskId` correlation. |
| `ParseEventListener` / `MatchingEventListener` | Adapts queue deliveries to orchestration events. |
| `NotificationService` | Saves user notifications and sends WebSocket messages after commit. |
| `DeadLetterListener` | Records sanitized DLQ alert metadata, broadcasts to configured admins, evaluates email/escalation thresholds. |
| `WorkflowDeletionListener` | Anonymizes only Workflow-owned records and emits one owner-level acknowledgement. |

## Internal API Contract

All Service 2 endpoints are under `/internal`; none are directly public.

| Endpoint | Authorization | Behavior |
| --- | --- | --- |
| `POST /internal/workflows` | Authenticated user | Creates a workflow; user identity comes from JWT `sub`, not request body; returns `202 Accepted` and `taskId`. |
| `GET /internal/workflows/{taskId}` | Owner | Returns current state and completion data. |
| `GET /internal/workflows` | Owner | Lists workflows for JWT subject. |
| `GET /internal/workflows/{taskId}/history` | Owner | Returns pseudonym-safe state history. |
| `GET /internal/workflows/{taskId}/retries` | Owner | Returns retry attempts and scheduled times. |
| `POST /internal/workflows/{taskId}/retry` | Owner | Allowed only when state is `RETRYING`; requests immediate retry. |
| `POST /internal/workflows/{taskId}/cancel` | Owner | Cancels any non-terminal workflow to `CANCELLED`. |
| `GET /internal/admin/workflows` | `ROLE_ADMIN` | Lists workflows. |
| `POST /internal/admin/workflows/{taskId}/force-retry` | `ROLE_ADMIN` | Allowed from `FAILED`; resets retry count and transitions to `PARSING`. |
| `GET /internal/admin/workflows/stats` | `ROLE_ADMIN` | Returns workflow counts by status and DLQ alert counts. |

Responses use `ApiResponse<T>` and stable error codes. Pagination uses Spring `Pageable` with a bounded maximum page size.

## Authentication and Authorization

- Gateway forwards the bearer access JWT. Service 2 verifies HS256 signature, expiration, and access-token type independently.
- User Service is the only issuer and normalizes roles into canonical claims (`ROLE_USER`, `ROLE_ADMIN`). Service 2 compares the admin claim exactly; it does not map aliases such as `admin`.
- The HS256 secret is injected through a secret store/environment at runtime; it is never committed. Because HS256 verifiers can also sign tokens, access to this shared secret is restricted and audited.
- Workflow ownership is always checked against JWT `sub`; caller-provided user IDs are not trusted.

## PostgreSQL Fresh-Install Schema

`data.sql` remains the source of truth for a new installation. No migration for existing data is included.

- Remove `roles`, `users`, and `user_profiles` from PostgreSQL. User Service owns those records in MySQL.
- Keep `user_id` columns in domain tables as opaque references with no FK to MySQL. Keep domain FKs such as `cv_id -> cvs.id` and `career_id -> careers.id`.
- `workflows.task_id VARCHAR(100)` is the primary key. Keep `workflows.user_id` as an opaque reference, `cv_id` as a CV FK, `current_state` as the sole state source, `status` as a derived summary, `retry_count`, `last_error_code`, timestamps, and `deleted_at`.
- Remove `cv_analyses.status`, its check constraint and index. `cv_analyses.task_id` is `UNIQUE NOT NULL` and an FK to `workflows.task_id`; retain `extracted_data` for Parser ownership. Create `workflows` before `cv_analyses`, or add the FK after both tables exist.
- Keep `workflow_histories` and `workflow_retries` table names; their FK column becomes `task_id` and references `workflows.task_id`.
- `notifications.task_id` references `workflows.task_id`; `notifications.user_id` is an opaque recipient ID without a users FK.
- Replace raw `error_message` / `last_error` persistence with a standardized `error_code`. Allowed codes are a closed application enum and SQL check constraint. Do not persist exception text or event payloads in audit.
- Add `SYSTEM_ALERT` to `notifications.type`. Permit title/content to be null for anonymized user notifications; system alerts contain sanitized technical metadata only.
- Workflow audit is written by the application in the same transaction as a transition. Remove the `log_workflow_state_change` trigger to avoid double writes and preserve the actual event code. Keep the `updated_at` trigger.

## RabbitMQ Event Contract

Use topic exchange `workflow-exchange`; all messages carry `taskId`, `eventId`, `occurredAt`, and schema version. Do not include raw CV content, email, names, or exception messages.

| Routing key | Publisher | Consumer |
| --- | --- | --- |
| `cv.parse.requested` | Orchestrator | Document Parser |
| `cv.parsed` | Document Parser | Orchestrator |
| `cv.parse.failed` | Document Parser | Orchestrator |
| `matching.requested` | Orchestrator | Matcher & Gap |
| `matching.completed` | Matcher & Gap | Orchestrator |
| `matching.failed` | Matcher & Gap | Orchestrator |
| `workflow.completed` | Orchestrator | Email Adapter |
| `workflow.failed` | Orchestrator | Email Adapter |
| `account.deletion.requested` | User Service | Each data-owning service |
| `account.deletion.acknowledged` | Each data-owning service | User Service coordinator |
| `workflow.dlq.alert` | Orchestrator | Email Adapter/escalation consumer |

`matching.completed` includes both `recommendations` and `gaps`. The Matcher performs both computations; Service 2 does not introduce a gap-analysis queue.

Deletion request contains `deletionRequestId`, opaque `userId`, and `requestedAt`. An acknowledgement contains `deletionRequestId`, service identifier, completion time, and sanitized error code if unsuccessful. Each owner emits exactly one final acknowledgement per request; retries are idempotent.

## State Machine and Workflow Flow

Transitions:

- `PENDING --START--> PARSING`
- `PARSING --PARSE_SUCCESS--> MATCHING`
- `PARSING --PARSE_FAILED--> RETRYING`
- `MATCHING --MATCH_SUCCESS--> ANALYZING_GAP`
- `MATCHING --MATCH_FAILED--> RETRYING`
- `ANALYZING_GAP --GAP_SUCCESS--> COMPLETED`
- `ANALYZING_GAP --GAP_FAILED--> RETRYING`
- `RETRYING --RETRY--> PARSING`
- `RETRYING --FAIL--> FAILED`
- Any non-terminal state `--CANCEL--> CANCELLED`
- Admin-only `FAILED --FORCE_RETRY--> PARSING`

On `matching.completed`, Service 2 validates the current state and, in one database transaction, applies `MATCH_SUCCESS` then `GAP_SUCCESS`. The first transition enters `ANALYZING_GAP`; the second completes the workflow. The commit also writes two history records. Only after commit does the service publish `workflow.completed` and deliver the in-app notification.

Retry policy: initial attempt plus at most three retries; delays are 1s, 2s, 4s; total retry budget is at most 5 minutes. On exhaustion, apply `FAIL`, set status `FAILED`, persist only an error code, and notify after commit.

## Idempotency, Reliability, and DLQ

- Redis key: `{taskId}:{step}` with 24-hour TTL. Use an atomic claim and do not mark complete until the database transition commits; release claim on transaction failure.
- Database state validation and unique constraints remain defense in depth. RabbitMQ uses durable queues, persistent messages, publisher confirms, bounded listener retry, and dead-letter routing.
- Recover active workflows at startup from PostgreSQL. Restore StateMachine state and retry due time before dispatching. A pending retry is not run early.
- DLQ: every dead-letter delivery creates a sanitized `SYSTEM_ALERT` and WebSocket broadcast to configured admin IDs. More than 5 messages in 5 minutes emits an email alert; more than 20 emits email plus Slack/PagerDuty when configured. Never email each individual DLQ payload.
- Alert thresholds use a shared Redis rolling window so multiple Orchestrator instances do not count independently.

## Account Deletion, PII, and Audit

- User Service stores the deletion request and acts as coordinator. It returns `202 Accepted` immediately, then publishes `account.deletion.requested`.
- User Service maintains request status and aggregates owner acknowledgements. It exposes status polling and WebSocket updates. `ACCEPTED` is not presented as `COMPLETED`.
- Each service modifies only its own data and acknowledges after DB and object-storage operations finish. Retries use `deletionRequestId` as idempotency key.
- Service 2 pseudonymizes `user_id`, soft-deletes affected workflows, redacts notification title/content, removes raw error strings, and retains task ID, state transitions, timestamps, retry count, and error codes.
- Parser nullifies `cvs.file_url`/`file_hash`, removes physical files, and clears PII-bearing `cv_analyses.extracted_data`. Matcher removes CV embeddings. Advisor redacts personal chat content. User Service nullifies identity/profile PII and revokes refresh tokens.
- No raw PII remains after the owning service processes deletion; any raw value retained for operational cleanup is purged within 90 days. Pseudonymized audit is retained indefinitely, subject to approved privacy policy.

## Observability, NFRs, and Tests

NFR: 10 concurrent demo users; p95 under 60 seconds from workflow POST through `workflow.completed` on the happy path; no 24/7 availability requirement. Logs include `taskId`, event ID, service, and error code only, never CV/JD content or raw exception data.

Tests cover every valid/invalid transition, one transaction for matching+gap completion, after-commit publishing, duplicate Rabbit delivery, retry count/backoff/budget, JWT expiry/type/role/ownership, admin force-retry, PII redaction, deletion replay and ack aggregation, DLQ thresholds, and schema constraints. Integration tests use PostgreSQL, RabbitMQ, and Redis test containers or the project’s Docker test environment.

## Assumptions and Risks

- User Service and data-owner services can publish/consume the new deletion and acknowledgement event contracts; those integrations are outside the Service 2 code boundary but required for end-to-end deletion.
- The Email Adapter and configured admin recipient IDs exist at deployment; if unavailable, alerts remain in the notifications table and are retried.
- HS256 key sharing lets every verifier mint tokens. Keep the shared secret narrowly distributed; migration to asymmetric signing is not in this scope.
- Pseudonymized audit is retained forever only if policy/legal review permits; this is a project decision, not a general GDPR guarantee.

## Decision Log

| Decision | Alternative | Rationale |
| --- | --- | --- |
| User Service coordinates deletion | Workflow Service or Gateway coordination | Account owner maintains request status and user identity lifecycle. |
| One final ack per service | Per-table/per-record acknowledgements | Bounded coordination and clearer ownership. |
| Poll + WebSocket; return 202 immediately | Hold request until all services finish | Deletion may take time and failures need observable progress. |
| Remove PostgreSQL user/profile/role tables | Mirror User Service records | Avoid cross-database FK and duplicated identity data. |
| Opaque `user_id` references without FK | FK to users | User Service owns accounts in MySQL. |
| `task_id` used for workflow PK and child references | Mixed `id`/`workflow_id` names | One identifier across API, message, and schema. |
| `workflows.current_state` is canonical | Duplicate status in `cv_analyses` | One state source; Parser owns extracted data only. |
| App-written audit in transition transaction | DB trigger | Preserve event code and avoid duplicate/opaque audit writes. |
| HS256 independently verified by Orchestrator | Trust Gateway headers or adopt RS256 now | Matches current issuer and scope; shared-key risk is explicitly accepted. |
| Matching event carries match and gap output | Add separate gap queue | Matcher already computes both; fewer queues and transitions are deterministic. |
| Three retries after initial attempt | Three total runs | User chose up to four executions with 1/2/4-second delays. |
| Immediate PII redaction; permanent pseudonymized audit | Retain raw PII for 90 days or purge all audit | Minimize PII while retaining operational audit. |
| Config-based admin IDs and thresholded alerting | Persist admin rows/alert every DLQ message | No PG user mirror and avoids alert spam. |

## Workflow Supabase PostgreSQL ? 2026-10-06

Ng??i d?ng y?u c?u Service 2 d?ng PostgreSQL tr?n Supabase qua JDBC/JPA. C?u h?nh d?ng SPRING_DATASOURCE_URL/USERNAME/PASSWORD; URL/API publishable key kh?ng thay th?ng tin database. Spring ??c .env nh? Java properties khi ch?y t? th? m?c service. Flyway m?c ??nh t?t, Hibernate validate ?? tr?nh t? s?a schema cloud khi th? k?t n?i. Auth health HTTP 200; REST root HTTP 401; ch?a th? ???c PostgreSQL do thi?u ba bi?n datasource. JWT/JWKS v? ownership kh?ng ??i trong nhi?m v? n?y. H??ng d?n: services/2.workflow-orchestrator/architecture/supabase-database-setup.md.

## Workflow Supabase Data API update - 2026-10-06

The user requires Supabase Data API with a backend secret key instead of JDBC and authorizes creating four tables mapped from the current JPA entities. Prepared migration: services/2.workflow-orchestrator/supabase/migrations/202610060001_create_workflow_tables.sql (atomic fresh install, timestamptz, RLS, service_role grants). NOT applied remotely: Data API returns 401 Invalid API key; no authenticated management connection is available. Java repositories still use JPA; REST/RPC conversion remains outstanding. This supersedes earlier JDBC deployment notes.

## Workflow HTTP persistence implemented - 2026-10-06

Service 2 now uses Supabase PostgREST repositories and a Java HttpClient with backend secret key (apikey header). JDBC/JPA runtime and datasource/Flyway configuration were removed. Entity classes are DTOs. workflow_create RPC persists workflow plus INIT history atomically; workflow_transition locks/validates state and writes transition history in one transaction, including matching+gap completion. RPC migration is prepared but not applied to cloud. Independent retry metadata/notification requests do not share a local DB transaction; no outbox is introduced. Java 17 build/tests pass. Live probes still return HTTP 401 Invalid API key. Incoming JWT remains HMAC; API controllers and matching consumer are still missing. This supersedes earlier notes saying REST/RPC persistence was outstanding. Setup: services/2.workflow-orchestrator/architecture/supabase-database-setup.md.

## Workflow primary key update - 2026-10-06

User requested workflows.id instead of workflows.task_id. PostgREST workflow filters/order/JSON mapping and fresh-install SQL/RPC now use id. API/event taskId remains the correlation identifier, mapped to workflows.id; child tables retain task_id referencing workflows.id. data.sql already defines workflows.id; its other legacy schema differences are not migrated here. No remote DDL was executed. This supersedes earlier workflow primary key task_id decisions.
