# Workflow Orchestrator — Architecture Contract

## Matching v2 — 2026-10-14

POST `/internal/workflows/matches` nhận requestId UUID/cvRevisionId và đúng một
jdRevisionId/referenceId. Mode suy ra từ input; RPC workflow_jd_create hoặc
workflow_reference_create kiểm owner/confirmed/latest/reference approved và tạo
workflow MATCHING+input+history+outbox atomic. Idempotency owner/requestId, khác
input cùng ID bị chặn. DIRECT career_matching dispatch matching.jd.requested hoặc
matching.reference.requested; Matcher result/failure echo attempt. Permanent failure
không reparse, ghi MATCHING→RETRYING→FAILED atomic. Migration005/006 và Matcher001–003
phải triển khai đồng bộ; metadata/exact input không lấy từ event tùy ý.

> **Service:** Workflow Orchestrator  
> **Pattern:** Event-Driven Orchestration Saga  
> **Stack:** Java 17 + Spring Boot 3.2 + Spring StateMachine + Spring AMQP

---

## 1. Responsibility

Workflow Orchestrator chịu trách nhiệm:

- ✅ Nhận yêu cầu start workflow từ API Gateway, tạo `taskId` (UUID) và khởi tạo state = `PENDING`.
- ✅ Quản lý vòng đời workflow qua State Machine với 8 states: `PENDING → PARSING → MATCHING → ANALYZING_GAP → COMPLETED/FAILED`.
- ✅ Publish event `cv.parse.requested` cho Document Parser Service, chờ kết quả `cv.parsed` / `cv.parse.failed`.
- ✅ Publish event `match.requested` cho Matcher Service, chờ kết quả `career.matched` / `career.match.failed`.
- ✅ Retry với exponential backoff khi lỗi tạm thời; đẩy DLQ khi vượt quá 3 lần retry.
- ✅ Đảm bảo **idempotency** — không xử lý trùng event cho cùng `taskId + step`.
- ✅ Ghi audit log mọi transition vào bảng `workflow_histories`.
- ✅ Gửi thông báo qua Notification Adapter khi workflow hoàn thành/thất bại.
- ✅ Cung cấp API để client poll trạng thái theo `taskId`.

---

## 2. Out of Scope

Workflow Orchestrator **KHÔNG** chịu trách nhiệm:

- ❌ Trích xuất/chuẩn hoá nội dung CV → Document Parser Service
- ❌ Tính matching score, skill gap, xếp hạng career → Matcher Service
- ❌ Gọi trực tiếp AI/LLM Provider hay BERT model
- ❌ Xử lý chat/tư vấn → Advisor Chatbot Service
- ❌ HTTP call đồng bộ tới Document Parser hoặc Matcher — mọi điều phối phải qua event bus
- ❌ Chứa business logic (parse/match) — chỉ điều phối + theo dõi trạng thái

---

## 3. Input Contract

### 3.1. Từ API Gateway (Sync HTTP)

**Endpoint:** `POST /internal/workflows`

**Request:**

```json
{
  "userId": "usr_123",
  "cvId": "cv_5567",
  "requestedAt": "2026-10-02T10:00:00Z"
}
```

{
"success": true,
"data": {
"taskId": "task_9f21",
"status": "QUEUED",
"createdAt": "2026-10-02T10:00:00Z"
},
"meta": {
"timestamp": "2026-10-02T10:00:00Z",
"requestId": "req_01K..."
}
}
{
"taskId": "task_9f21",
"cvId": "cv_5567",
"event": "cv.parsed",
"success": true,
"extractedData": {
"skills": [
{ "name": "Java", "level": "ADVANCED" }
],
"experiences": [
{ "company": "ABC", "role": "Backend Dev", "years": 3 }
],
"education": [
{ "degree": "Bachelor", "major": "IT" }
]
},
"timestamp": "2026-10-02T10:01:30Z"
}
{
"taskId": "task_9f21",
"cvId": "cv_5567",
"event": "cv.parse.failed",
"success": false,
"reason": "LLM_TIMEOUT",
"message": "Gemini API timeout after 30s",
"timestamp": "2026-10-02T10:01:30Z"
}
{
"taskId": "task_9f21",
"event": "career.matched",
"success": true,
"recommendations": [
{ "careerId": "cr_001", "score": 0.87, "rank": 1 }
],
"gaps": [
{ "skillId": "sk_042", "currentLevel": "BEGINNER", "requiredLevel": "ADVANCED" }
],
"timestamp": "2026-10-02T10:03:00Z"
}
{
"taskId": "task_9f21",
"event": "career.match.failed",
"success": false,
"reason": "BERT_ENCODING_ERROR",
"message": "Failed to load BERT model",
"timestamp": "2026-10-02T10:03:00Z"
}
POST /api/admin/workflows/{taskId}/cancel
POST /api/admin/workflows/{taskId}/force-retry
GET /internal/workflows/{taskId}
{
"success": true,
"data": {
"taskId": "task_9f21",
"status": "PROCESSING",
"currentState": "MATCHING",
"progress": 60,
"startedAt": "2026-10-02T10:00:00Z",
"updatedAt": "2026-10-02T10:01:30Z"
}
}
{
"success": true,
"data": {
"taskId": "task_9f21",
"status": "DONE",
"currentState": "COMPLETED",
"progress": 100,
"startedAt": "2026-10-02T10:00:00Z",
"completedAt": "2026-10-02T10:05:00Z"
}
}
{
"success": true,
"data": {
"taskId": "task_9f21",
"status": "FAILED",
"currentState": "FAILED",
"retryCount": 3,
"lastError": "LLM_TIMEOUT",
"startedAt": "2026-10-02T10:00:00Z",
"completedAt": "2026-10-02T10:15:00Z"
}
}

## Workflow HTTP persistence implemented - 2026-10-06

Service 2 now uses Supabase PostgREST repositories and a Java HttpClient with backend secret key (apikey header). JDBC/JPA runtime and datasource/Flyway configuration were removed. Entity classes are DTOs. workflow_create RPC persists workflow plus INIT history atomically; workflow_transition locks/validates state and writes transition history in one transaction, including matching+gap completion. RPC migration is prepared but not applied to cloud. Independent retry metadata/notification requests do not share a local DB transaction; no outbox is introduced. Java 17 build/tests pass. Live probes still return HTTP 401 Invalid API key. Incoming JWT remains HMAC; API controllers and matching consumer are still missing. This supersedes earlier notes saying REST/RPC persistence was outstanding. Setup: services/2.workflow-orchestrator/architecture/supabase-database-setup.md.

## Workflow primary key update - 2026-10-06

User requested workflows.id instead of workflows.task_id. PostgREST workflow filters/order/JSON mapping and fresh-install SQL/RPC now use id. API/event taskId remains the correlation identifier, mapped to workflows.id; child tables retain task_id referencing workflows.id. data.sql already defines workflows.id; its other legacy schema differences are not migrated here. No remote DDL was executed. This supersedes earlier workflow primary key task_id decisions.


## Runtime Service2 — 2026-10-07

Đã triển khai controller workflow/admin, Supabase JWT JWKS ES256/RS256 và ownership CV; Redis IAM/TLS dùng AWS profile local hoặc EC2 role, RabbitMQ AMQPS, npm start port8002. Parser dùng DIRECT document_parsing (cấu hình RABBITMQ_EXCHANGE); Matcher DIRECT career_matching với match.requested/career.matched/match.failed. Giữ workflow-exchange TOPIC hiện có.

Migration202610070003 thêm outbox, retry/notification atomic qua trigger và deletion RPC. Chưa áp dụng cloud; health DOWN khi thiếu outbox. Publisher confirm và giao nhận at least once; worker chưa echo attempt nên event muộn cùng state giữa retry còn giới hạn. README và docs/runtime-verification.md là hướng dẫn runtime hiện tại; ghi chú cũ thiếu controller/HMAC đã superseded. E2E sau migration cần CV thử, Parser/Matcher thực sự chạy.

## CV consistency update ? 2026-10-07

Workflow owns business attempt. Result attempt, when present, must be an integer equal to retryCount; a legacy missing attempt is accepted only at attempt 0. Parser normalizes requests from server-side CV/Workflow metadata, records workflowGeneration (started_at) and includes it in results. Workflow ignores results from a different generation. Parser RPC checks owner/version/source/state/attempt/generation under locks before claim, retry and finish (migration 003). Workflow requires migrations 003/004 before accepting or transitioning work.

RabbitMQ request queue remains document-parser.requests; Celery task queue is document-parser.jobs. Readiness requires a worker consuming that exact task queue. HTTPS S3 references are mapped to SDK only for exact allowed AWS bucket hostnames; arbitrary HTTP fetching is forbidden. Matcher must echo attempt on retry results. See root workflow-parser-fix-report.md for verification limits.

## Local upload/JSON contract - 2026-10-07

POST /api/documents?filename=cv.pdf forwards raw binary to Parser POST /documents (not multipart); JWT Bearer and Idempotency-Key UUID required. Backend enforces <=10 MB and PDF/DOCX signatures. Returns cvId/documentVersion/fileType after S3+metadata registration; it does not start Workflow. Frontend subsequently POSTs /api/workflows with cvId and optional UUID requestId; Workflow deduplicates requestId per owner and rejects reuse for a different CV. GET /api/documents/{cvId}?taskId=... returns owner/task-scoped job state and result envelope (JSON in result.extractedData). Gateway preserves distinct existing response shapes; it does not invent a unified envelope. JWT validation is repeated at backend. Internal/admin routes are not exposed. See root LOCAL_DEMO_README.md.
## Permanent Parser quota failure — 2026-10-12

Parser reason LLM_QUOTA_EXHAUSTED (quota provider theo ngày) được consumer xử lý thành FAILED trong một workflow_transition RPC: history PARSING→RETRYING (PARSE_FAILED)→FAILED (FAIL). Trạng thái RETRYING không được commit riêng nên scheduler không chạy retry cho quota ngày. DB error code vẫn PARSER_ERROR để tương thích các constraint hiện có; UI đọc reason từ Parser. Giữ kiểm attempt/workflowGeneration/CV trước xử lý event. Lỗi transient vẫn dùng retry handler cũ. Không yêu cầu migration mới cho đường này.


## Admin — 2026-10-19

GET /internal/admin/workflow/stats kiểm live User Admin và RPC workflow_admin_stats.
Migration008 thêm publication_status check khi tạo reference workflow; replay giữ
reference. HTTP filter kiểm user_access trực tuyến, lấy role từ owner thay env;
blocked token403, status unavailable503. Không hủy worker đã nhận.
Xem root architecture/admin-api-contract.md.
