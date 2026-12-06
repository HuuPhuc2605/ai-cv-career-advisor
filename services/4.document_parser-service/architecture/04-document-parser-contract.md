# Document Parser Service — Architecture Contract

## Raw upload cache — 2026-10-19

Optional UPLOAD_CACHE_DIRECTORY shares private ephemeral raw bytes between API and
worker. TTL120s/quota64MB; identity is owner/uploadId/SHA256 within a trusted object
reference. Worker reads only after valid durable claim; misses download as before.
Delete-start tombstone precedes cache owner fencing/cleanup and cloud object cleanup.
No API/event/JSON schema change. Schema capability checks cache successes30s only;
authorization, owner, job state and commit remain live. See ../../../doc/parser-five-second-implementation.md.

## PDF NUL — 2026-10-17

TextExtractor thay U+0000 bằng U+FFFD trước khi tạo sourceSegments/citation bank
và gọi LLM để tương thích PostgreSQL JSONB. Giữ nguyên tệp gốc, sourceId/location
và số ký tự; exact quote được kiểm trên cùng nguồn đã làm sạch. Không đổi API,
event hoặc schema. Xem [báo cáo](../../../doc/parser-pdf-nul-fix.md).

## Nối Matcher — 2026-10-14

### Lịch sử — 2026-10-15

Migration007 thêm `cvs.original_filename`, index và RPC `parser_history`, chỉ service_role execute. Tên tệp hiển thị lấy từ header `X-Document-Name` percent-encoded UTF-8 (fallback query filename cho client cũ), bỏ đường dẫn/control characters, tối đa255, chỉ ghi lần đầu; không dùng làm object key. Frontend giữ filename query chung cv.pdf/jd.pdf để không đưa tên gốc vào access-log URL. Upload kiểm capability history trước ghi S3; cần migration007 trước deploy Parser mới.

GET `/documents?type=cv|jd&status=&q=&cursor=&limit=` trả `{items,nextCursor}`, mặc định20/tối đa50, chỉ metadata/trạng thái job mới nhất. GET `/documents/{id}/extractions` liệt kê job/attempt; GET `/documents/{id}/extractions/{jobId}` trả đúng result đã lưu và latestRevisionId riêng; GET `/documents/revisions/{revisionId}` trả revision/confirmed/superseded. Không dùng latest thay lịch sử. JWT owner, tombstone và deleted input được kiểm tra trong RPC; không dispatch AI khi đọc. Cursor timestamp/id được encode và validate server.

POST `/documents?filename=...&documentType=jd` đăng ký JD qua `parser_register_document`
(migration006); mặc định `cv` giữ luồng cũ. Sau extraction, dùng `jobId` làm `parentId`
cho POST `/documents/{cvId}/revisions`, giữ `documentType` và `sourceSegments` trong
data, rồi POST `/documents/revisions/{revisionId}/confirm`. Matcher chỉ nhận revision
đã xác nhận qua Workflow; không lấy dữ liệu mới nhất của user thay revision.

LLM extraction gửi JSON Schema của ExtractedCvData qua generationConfig.responseJsonSchema và yêu cầu application/json; output token cap8192, temperature0. skills vẫn string[] tương thích CV v1. Prompt có citation bank nguyên văn; validator tiếp tục kiểm sourceId/quote với source gốc. Không đổi event/API trong lần sửa provider.

Cấu hình broker nhận RABBITMQ_URL hoặc các biến SPRING_RABBITMQ_HOST/PORT/USERNAME/PASSWORD/SSL_ENABLED/VIRTUAL_HOST tương thích Workflow. URL explicit được ưu tiên; credentials và vhost được percent-encode. Celery control queues dùng exclusive để tương thích broker không cho transient non-exclusive queues. Không đổi event schema trong lần sửa cấu hình này.

> Quyết định persistence mới đã xác nhận: Supabase Data API/PostgREST + RPC cùng project Service 2/3, không cần DATABASE_URL runtime. Dùng cvs/cv_analyses/skills/workflows hiện có và năm bảng parser_*; atomic result+outbox qua parser_operation finish. Metadata thật xác minh cv_analyses có status default PENDING, skills không có normalized_name; RPC lookup skill theo name và không sử dụng status legacy như workflow state. [Setup/migration](../docs/supabase-setup.md) là tham chiếu hiện tại, thay ghi chú SQLAlchemy trước đây.

> Cập nhật rà soát 2026-10-07: mục 3–4 mô tả payload CV v1 hiện có. Scope CV/JD đã được xác nhận; [thiết kế hoàn thiện](04-document-parser-design.md) mô tả bản đích, chưa phải bằng chứng runtime triển khai. Đề xuất v2 ở mục 8 phải đồng bộ Workflow/Matcher trước rollout.

> Runtime mới trong [implementation](../docs/runtime-implementation.md): CV v1 vẫn tương thích; request nhận thêm eventId/userId/attempt/documentVersion/schemaVersion/documentType tùy chọn, mặc định attempt=0/documentVersion=1/documentType=cv. DB metadata là nguồn kiểm tra owner/source/version; result echo attempt/version và stable eventId, schemaVersion envelope 1.0. extractedData có field mở rộng/sourceSegments nhưng skills vẫn string[]. LLM evidence bắt buộc khớp source trong runtime mới. JD schema chưa chứng minh luồng JD Workflow.

Failure enum bổ sung trong code: FILE_INVALID, FILE_SOURCE_FORBIDDEN, FILE_DOWNLOAD_FAILED, FILE_STORAGE_FAILED, TEXT_EXTRACTION_FAILED, DOCUMENT_TEXT_EMPTY, LLM_UNAVAILABLE, DOCUMENT_NOT_FOUND, DOCUMENT_VERSION_CONFLICT, PROCESSING_ERROR. Message runtime không chứa chi tiết provider/secret. Transient retry hữu hạn, result/failure và outbox atomic; migration chưa áp dụng cloud.

## 1. Responsibility

Document Parser Service chịu trách nhiệm:

- Nhận yêu cầu parse CV (qua event từ Workflow Orchestrator).
- Validate file (định dạng PDF/DOCX, kích thước, checksum).
- Lưu raw file lên Object Storage.
- Trích xuất văn bản thô (Text Extraction) từ CV.
- Chuẩn hoá nội dung văn bản (Document Normalization).
- Gọi AI/LLM Provider để trích xuất Structured CV Data (education / experience / skills).
- Chuẩn hoá tên skills (Skill Normalization — alias, loại trùng, map về skill chuẩn).
- Lưu kết quả phân tích vào PostgreSQL.
- Publish kết quả (thành công hoặc lỗi) cho Workflow Orchestrator.

## 2. Out of Scope

Document Parser Service **không** chịu trách nhiệm:

- Matching CV với Career.
- Tính Matching Score.
- Phân tích Skill Gap.
- Career Recommendation.
- BERT Semantic Matching.
- Embedding / Vector Database.
- Advisor Chatbot / trả lời tư vấn.
- Quản lý trạng thái tổng thể của Workflow (đó là trách nhiệm của Workflow Orchestrator — service này chỉ xử lý 1 bước và báo kết quả).

## 3. Input Contract

Nhận event:

**`cv.parse.requested`**

```json
{
  "taskId": "task_001",
  "cvId": "cv_001",
  "fileUrl": "...",
  "fileType": "pdf"
}
```

| Field      | Type   | Bắt buộc | Ghi chú                                                   |
| ---------- | ------ | -------- | --------------------------------------------------------- |
| `taskId`   | string | ✅       | Dùng để trace xuyên suốt workflow                         |
| `cvId`     | string | ✅       | Tham chiếu bảng `cvs`                                     |
| `fileUrl`  | string | ✅       | Vị trí file gốc (chưa qua Object Storage của service này) |
| `fileType` | string | ✅       | `pdf` \| `docx`                                           |

## 4. Output Contract

### Success — Event `cv.parsed`

```json
{
  "taskId": "task_001",
  "cvId": "cv_001",
  "extractedData": {
    "education": [],
    "experience": [],
    "skills": []
  }
}
```

`extractedData.skills` **phải** là danh sách đã qua Skill Normalization (không trả skill thô chưa chuẩn hoá).

### Failure — Event `cv.parse.failed`

```json
{
  "taskId": "task_001",
  "cvId": "cv_001",
  "reason": "LLM_TIMEOUT",
  "message": "..."
}
```

`reason` dùng mã cố định (enum), không dùng câu tự do — hiện có: `CV_FILE_TYPE_NOT_SUPPORTED`, `CV_FILE_TOO_LARGE`, `LLM_TIMEOUT`, `LLM_RESPONSE_INVALID`. Thêm mã mới phải cập nhật lại contract này.

## 5. Data Contract

**Read**

- `skills` — tra cứu skill chuẩn/alias cho Skill Normalizer.

**Write**

- `cvs` — cập nhật metadata file (file_url, file_hash…) sau khi lưu Object Storage.
- `cv_analyses` — lưu `task_id`, `cv_id`, `extracted_data` (json), `created_at` theo model/repository hiện tại. Code hiện không có `status`; trạng thái toàn workflow thuộc Workflow, không thêm cột chỉ để khớp tài liệu cũ.

**Ràng buộc:**

- `cv_analyses.extracted_data` lưu Structured CV Data đã chuẩn hoá.
- **Không** có cột/field `embedding` — service này không sinh vector.
- Không được ghi vào bất kỳ bảng nào thuộc phạm vi Matcher & Gap (`career_recommendations`, `skill_gaps`, `career_skills`…).

## 6. Communication Contract

| Từ                    | Đến                       | Cách thức                                          |
| --------------------- | ------------------------- | -------------------------------------------------- |
| Workflow Orchestrator | Document Parser           | RabbitMQ event (`cv.parse.requested`)              |
| Document Parser       | Workflow Orchestrator     | RabbitMQ event (`cv.parsed` / `cv.parse.failed`)   |
| Document Parser       | AI/LLM Provider           | Synchronous HTTP API call (timeout 30s)            |
| Document Parser       | Object Storage (S3/MinIO) | SDK client (boto3)                                 |
| Document Parser       | Supabase PostgreSQL        | PostgREST + RPC (đọc catalog/metadata; atomic jobs, cv_analyses và outbox) |

Document Parser **không** gọi trực tiếp Matcher & Gap Analysis Service hay Advisor Chatbot Service — mọi điều phối đi qua Workflow Orchestrator.

## 7. Architecture Constraints

- Architecture style: **Pipeline**.
- Stack bắt buộc: Python 3.11 + FastAPI + Celery.
- RabbitMQ dùng cho giao tiếp bất đồng bộ (không gọi REST đồng bộ tới Workflow Orchestrator).
- **Không** sử dụng Vector DB / pgvector.
- **Không** sử dụng BERT trong Document Parser Service (BERT Semantic Matching thuộc Matcher & Gap Analysis Service).
- **Không** đưa logic Matching / Gap Analysis / Career Recommendation vào service này.
- Mọi thay đổi input/output event (thêm field, đổi tên event, đổi `reason` enum) phải cập nhật lại file contract này trước khi merge code.

## 8. Bản đích cần triển khai và hòa giải

### Topology

Khớp code Workflow ngày 2026-10-07: DIRECT exchange `document_parsing`, request queue `document-parser.requests`, routing keys `cv.parse.requested`, `cv.parsed`, `cv.parse.failed`. TOPIC `workflow-exchange` vẫn thuộc Workflow. Parser hiện mặc định DIRECT `workflow-exchange`: đó là lỗi wiring cần sửa, không phải topology đã triển khai đúng. Hai phía cần cấu hình cùng exchange và kiểm chứng binding/confirm.

### Event envelope/revision — đề xuất v2

Giữ payload CV v1 trong rollout có adapter. Bản v2 bổ sung `eventId`, `occurredAt`, `schemaVersion`, `userId`, `attempt` và tham chiếu document/CV version; thành công/thất bại phải echo đúng request identity/attempt/revision. Stable eventId cho replay cùng kết quả; event mới có ID riêng. `attempt` do Workflow cấp; retry nội bộ Celery không đổi field này. Consumer Workflow hiện chưa có đủ kiểm tra attempt/version nên cần thay đổi phối hợp, không chỉ thêm field phía Parser.

CV/JD v2 cần documentType, language, sourceSegments với sourceId/location, model/prompt/catalog version, projects/mô tả/thành tích CV, requirements/responsibilities JD và cảnh báo. Skills giữ rawName/sourceIds, canonicalName/skillId tùy chọn và mappingStatus; chưa ánh xạ vẫn giữ nguyên. V1 tiếp tục `skills: string[]` đã normalize theo schema cũ. Tên event JD và exact schema/API sẽ được chốt trong công việc 1/6 của kế hoạch; không tự coi `jd.*` hoặc endpoint public là đã tồn tại.

### Failure taxonomy — đề xuất, chưa thêm vào enum runtime

Phải bao phủ nguồn bị cấm/owner sai, file rỗng/hỏng/quá lớn, không có text/chưa OCR, download/storage/extraction, LLM timeout/unavailable/invalid và lỗi persistence. Dùng mã cố định trong schema/contract sau khi thống nhất; message không chứa secret, signed URL hoặc PII. Đầu vào lỗi không retry; transient hữu hạn; hết retry ghi một terminal failure+outbox. Lỗi DB chưa ghi được phải giữ job phục hồi, không báo ACK hoàn thành.

### Data ownership và giao nhận

Parser sở hữu CV/JD người dùng, revision, extraction/hiệu chỉnh, metadata raw file và parse jobs/inbox/outbox/tombstone thuộc service. Giữ SQLAlchemy/PostgreSQL hiện tại; migration cần kiểm tra cloud schema, owner UUID, unique key, trigger/RLS. Không lấy data.sql làm schema runtime hoặc suy ra FK xuyên database.

Result/failure+outbox atomic trong DB; publish confirm rồi mark sent, delivery at least once. Cache owner/type/hash/schema/model/prompt/catalog vẫn lưu result của task/revision hiện tại. Request durable trước ACK, worker claim/lease và recovery; malformed event có DLQ. Xóa theo Workflow: chặn job muộn và dọn dữ liệu/object trước ACK. Workflow chờ người dùng xác nhận revision trước matching; bản hiện tại chưa thực hiện đầy đủ.

API internal cần service identity/ownership phù hợp. GET hiện có repository lookup; POST retry hiện trả 501, chưa dispatch. Retry nghiệp vụ phải qua Workflow có task/attempt tương ứng. Không coi endpoint thiết kế là code hoàn chỉnh.

## CV consistency update ? 2026-10-07

Workflow owns business attempt. Result attempt, when present, must be an integer equal to retryCount; a legacy missing attempt is accepted only at attempt 0. Parser normalizes requests from server-side CV/Workflow metadata, records workflowGeneration (started_at) and includes it in results. Workflow ignores results from a different generation. Parser RPC checks owner/version/source/state/attempt/generation under locks before claim, retry and finish (migration 003). Workflow requires migrations 003/004 before accepting or transitioning work.

RabbitMQ request queue remains document-parser.requests; Celery task queue is document-parser.jobs. Readiness requires a worker consuming that exact task queue. HTTPS S3 references are mapped to SDK only for exact allowed AWS bucket hostnames; arbitrary HTTP fetching is forbidden. Matcher must echo attempt on retry results. See root workflow-parser-fix-report.md for verification limits.

## Local upload/JSON contract - 2026-10-07

POST /api/documents?filename=cv.pdf forwards raw binary to Parser POST /documents (not multipart); JWT Bearer and Idempotency-Key UUID required. Backend enforces <=10 MB and PDF/DOCX signatures. Returns cvId/documentVersion/fileType after S3+metadata registration; it does not start Workflow. Frontend subsequently POSTs /api/workflows with cvId and optional UUID requestId; Workflow deduplicates requestId per owner and rejects reuse for a different CV. GET /api/documents/{cvId}?taskId=... returns owner/task-scoped job state and result envelope (JSON in result.extractedData). Gateway preserves distinct existing response shapes; it does not invent a unified envelope. JWT validation is repeated at backend. Internal/admin routes are not exposed. See root LOCAL_DEMO_README.md.
# Cập nhật tối ưu độ trễ — 2026-10-12

Provider mặc định dùng schema nội bộ citationId; backend dựng evidence sourceId/quote nguyên văn và validate rồi trả ExtractedCvData hiện tại. Không đổi event/API/schemaVersion, skills vẫn string[]. Batch catalog qua parser_skills_lookup(text[]) chỉ service_role execute, không ghi catalog; thiếu RPC mới 404/PGRST202 thì fallback lookup cũ. Optional LLM_THINKING_BUDGET, flags LLM_COMPACT_CITATIONS/SKILL_BATCH_LOOKUP, usage/finishReason và stage timing được mô tả trong docs/latency-optimization.md. Giữ timeout, revision/ownership, finite retry và atomic finish/outbox. Migration 005 chưa áp dụng cloud; benchmark có 429, chưa đạt/kiểm chứng SLO E2E.
## Sửa dispatch/recovery và quota — 2026-10-12

Intake persist job rồi dispatch ngay, ACK sau publish; recovery lọc Workflow PARSING còn hiệu lực và dùng thời gian server cho lease. Debounce dispatch chỉ trong một API process; atomic claim vẫn là cơ chế chống xử lý trùng. Retry nội bộ persist trước khi gửi countdown task. GET kết quả có thể reconcile job cũ PENDING/RUNNING sang CANCELLED khi Workflow terminal, với điều kiện state và created_at không vượt updated_at terminal; đọc lại để giữ kết quả finish thắng race.

Failure reason bổ sung `LLM_QUOTA_EXHAUSTED` cho HTTP429 có quotaId theo ngày. Parser không retry loại này. Workflow consumer commit PARSING→RETRYING→FAILED qua một RPC/history transaction, không lập lịch retry; last_error_code giữ PARSER_ERROR tương thích constraint hiện có. UI hiển thị quota từ reason của Parser, không chờ timeout Workflow. 429 theo phút hoặc không xác định vẫn transient và retry hữu hạn. Không thay provider/model/secret hoặc tạo JSON giả khi quota hết. Fallback skill khi RPC005 thiếu đọc catalog theo trang thay cho N lookup mạng. Hướng dẫn và số đo: ../../../doc/parser-reliability-fix-report.md.

## Compact schema theo vai trò — 2026-10-15

Runtime dùng generate_document để chọn schema nội bộ: CV không sinh requirements/responsibilities; JD không sinh education/experience/projects ứng viên, điều kiện tương ứng nằm trong requirements có citations. Adapter bổ sung arrays public bắt buộc cho JD; giữ sourceSegments, exact quote/source validation và schema/event public. Legacy schema không đổi. Mục tiêu mới5s chưa đạt upload→persisted JSON: synthetic CV21,156s/JD8,625s; component text+LLM1,609–2,609s không phải E2E. Xem doc/parser-five-seconds-and-compact-matching.md ở root.

## Advisor integration — 2026-10-17

Gói services/6.advisor_chatbot-service/migrations/202610170001_advisor.sql bổ sung
hợp đồng đọc metadata parser_advisor_revisions(user,before) cho CV confirmed;
không parse hoặc ghi revision. Advisor vẫn đọc chi tiết qua parser_history.
Gói này dùng parser_lock_account và trigger dọn dữ liệu Advisor khi tombstone
parser_deletions được tạo; Parser tiếp tục sở hữu xóa tệp/CV/revision.
Không coi gói đã được áp cloud; xem doc/advisor-implementation.md từ root.


## Supabase Storage - 2026-10-19

New uploads default to private Supabase Storage REST, using `supabase://bucket/cv/owner/uploadId/hash.ext` metadata. Legacy S3 reads/deletes remain supported. Apply migration009 before rollout; upload health declares `storageSchemes`. Public API/event shapes are unchanged. [Configuration, rollout and verification](../docs/supabase-storage.md).
