# Document Parser Service

## Real upload/JSON flow (2026-10-07)

See [complete local runbook](../../LOCAL_DEMO_README.md). Authenticated UI now uses real Gateway/User/Workflow/Parser APIs; public samples remain labeled. Apply Parser migrations 003/004, restart API/worker, and verify readiness before demo. Historical test/dependency notes below are not the latest deployment status.


## Runtime update ? 2026-10-07

Latest verification supersedes historical dependency/test results below: Parser **70 PASS**, Workflow **27 PASS / 3 SKIPPED**. Cloud lacks workflow_outbox; Parser requires migration 003 (health contractVersion 2) and a restarted worker on document-parser.jobs. Workflow requires migrations 003/004. Cloud migrations and E2E are not completed. See [fix report and rollout steps](../../workflow-parser-fix-report.md).


Python 3.11 FastAPI/Celery pipeline for CV parsing.

**Component integration cloud:** PDF do người dùng chỉ định và DOCX giả lập đã đạt S3→Gemini→schema/evidence/normalization sau sửa structured output. [Báo cáo mới](docs/document-cloud-test-results.md). Workflow outbox chưa có (404/PGRST205); E2E dispatch/result persistence/Workflow chưa chạy. Worker đang chạy cần khởi động lại để nạp code mới.

**Kiểm chứng sau khi tạo bảng:** 52 tests local PASS; năm bảng parser_* đã truy cập được. RPC còn thiếu (404/PGRST202), worker chưa chạy, S3 HeadBucket 403 và internal token chưa cấu hình. Đã sửa đọc SPRING_RABBITMQ_* và queue điều khiển Celery. Chạy `python scripts/verify_runtime.py`; xem [báo cáo mới nhất](docs/runtime-verification.md). Chưa xác nhận E2E hoặc hoàn chỉnh CV/JD.

**Persistence hiện tại: Supabase Data API/PostgREST + RPC**, cùng project và bảng nghiệp vụ với Service 2/3. Runtime dùng `SUPABASE_URL`, `SUPABASE_SECRET_KEY`, `SUPABASE_TIMEOUT_MS`, không cần `DATABASE_URL`. Xem [setup Supabase, schema đã xác minh và hai migration](docs/supabase-setup.md). 48 tests local đạt; migration cloud chưa áp dụng. Các đoạn SQLAlchemy/database mapping cũ dưới đây là snapshot đã được thay thế bởi hướng dẫn này.

**Cập nhật runtime:** [Hướng dẫn triển khai và trạng thái mới nhất](docs/runtime-implementation.md). Đã bổ sung durable jobs/outbox, retry/lease, file security, rich extraction, API auth/revision, deletion và readiness; đã sửa listener attempt phía Workflow. Các mục snapshot kế hoạch ngày 2026-10-07 bên dưới được giữ làm lịch sử, không thay thế hướng dẫn runtime mới. Cloud migration/E2E và các phần phối hợp CV/JD đầy đủ chưa hoàn tất.

## Trạng thái ngày 2026-10-07

Đã có pipeline CV và wiring dependency trong `app/runtime.py`; 10 kiểm thử mock đạt ở lượt audit. Service **chưa hoàn chỉnh** theo scope CV/JD: thiếu JD/revision/dẫn chứng, reliability/idempotency/outbox, bảo vệ API và xóa dữ liệu. Tài liệu bản đích đã được chuẩn bị, code runtime chưa được sửa trong nhiệm vụ kế hoạch này.

- [Kế hoạch chỉnh sửa ở root](../../document-parser-completion-plan.md).
- [Audit kiến trúc](architecture/04-document-parser-audit.md).
- [Thiết kế C3 và decision log](architecture/04-document-parser-design.md).
- [Contract CV v1 và đề xuất v2](architecture/04-document-parser-contract.md).
- [Bộ testcase và điều kiện runtime/E2E](docs/runtime-verification.md).
- [Quy tắc agent](AGENTS.md) và [rules chi tiết](../../.agents/rules/document-parser.md).

Các mục Flow/Configuration/Run dưới đây mô tả code hiện có. Không xem thiết kế hoặc tên endpoint là bằng chứng triển khai thành công.

## Flow

`cv.parse.requested` -> RabbitMQ consumer -> Celery `process_cv` -> validate/download -> S3/MinIO -> PDF/DOCX extraction -> normalization -> LLM structured extraction -> skill normalization -> PostgreSQL result write -> `cv.parsed` or `cv.parse.failed`.

The service does not perform matching, gap analysis, recommendations, BERT, embeddings, vector search, or workflow status ownership.

## Configuration

Configure these values through environment variables; secrets are not committed:

- `DATABASE_URL`
- `RABBITMQ_URL`
- `RABBITMQ_EXCHANGE`, `RABBITMQ_REQUEST_QUEUE`, `RABBITMQ_REQUEST_ROUTING_KEY`
- `REDIS_URL`
- `S3_ENDPOINT`
- `S3_ACCESS_KEY`
- `S3_SECRET_KEY`
- `S3_BUCKET`
- `GOOGLE_AI_API_KEY`
- `GOOGLE_AI_MODEL` (default `gemini-2.5-flash`)
- `GOOGLE_AI_ENDPOINT` (default `https://generativelanguage.googleapis.com/v1beta`)
- `LLM_TIMEOUT_SECONDS` (default `30`)
- `MAX_FILE_SIZE_MB` (default `10`)

Để khớp topology Workflow hiện tại, đặt `RABBITMQ_EXCHANGE=document_parsing`, `RABBITMQ_REQUEST_QUEUE=document-parser.requests`, `RABBITMQ_REQUEST_ROUTING_KEY=cv.parse.requested`. Parser mặc định `workflow-exchange` kiểu DIRECT trong code, trong khi Workflow khai báo tên đó kiểu TOPIC; không chạy cấu hình mặc định này trên broker dùng chung. Sửa default và `.env.example` nằm trong bước 1 của kế hoạch.

Model mặc định trong code và `.env.example` đang khác nhau; đối chiếu env có hiệu lực và quota khi đo kết quả. `CELERY_TASK_MAX_RETRIES` có trong Settings nhưng worker hiện hard-code ba lần; không coi thay biến này là đã thay retry policy.

## Run

```text
pip install -r requirements.txt
uvicorn app.main:app --host 0.0.0.0 --port 8001
celery -A app.workers.parse_worker.celery_app worker --loglevel=INFO
```

Health check: `GET /health`.

Internal routes are under `/internal/parse`. GET `/internal/parse/{cv_id}` đọc kết quả mới nhất; POST `/internal/parse/{cv_id}/retry` hiện trả 501. Chưa có auth/ownership trong router; chưa dùng như API public. FastAPI starts the RabbitMQ parse consumer during application lifespan; Celery workers build the pipeline from the configured runtime dependencies. `/health` hiện chỉ trả trạng thái process, chưa chứng minh consumer/worker/dependency sẵn sàng.

Worker nên được kiểm chứng trong Linux/container khi triển khai; lệnh trên là entrypoint hiện có, chưa phải bằng chứng Celery hoạt động trên Windows. Dockerfile hiện chỉ chạy API; worker và relay/dispatcher bản đích cần cấu hình tiến trình riêng theo kế hoạch.

## Verified database mapping

README trước đây ghi nhận PostgreSQL đã được đối chiếu khi triển khai persistence. Lượt rà soát 2026-10-07 chỉ kiểm tra code/model, chưa xác minh lại schema cloud. Mapping hiện có:

- `cvs`: `id`, `file_url`, `file_type`, `version`, `file_hash`, `uploaded_at`
- `cv_analyses`: `id`, `task_id`, `cv_id`, `extracted_data`, `created_at`
- `skills`: `id`, `name`, `normalized_name`
- Foreign key: `cv_analyses.cv_id -> cvs.id`

Model/repository hiện không có `cv_analyses.status`, embedding/vector hoặc alias column riêng. Parser ghi `extracted_data`, Workflow sở hữu trạng thái toàn phiên. `skills.normalized_name` dùng cho catalog lookup; không insert skill mới. Schema thực tế, owner UUID, unique constraint, trigger và RLS cần kiểm tra trước migration.

No migration was created. The conceptual `data.sql` still contains vector fields and should be reconciled by the schema owner separately; it was not used to override the live database.

## Runtime configuration still required

Configure the documented environment variables before starting the API and workers. The runtime calls Google AI Studio Gemini using `GOOGLE_AI_MODEL` and `GOOGLE_AI_ENDPOINT`. The API key must remain in the environment; it is never hard-coded or logged. The runtime also builds the object-storage client, PostgreSQL repositories, and result publisher from configuration.

## Tests

```text
python -m pytest -q
```

10 tests hiện tại dùng mock, chưa có bằng chứng E2E Workflow/Parser/Matcher. Xem bộ testcase V01–V22 và ghi PASS/FAIL/BLOCKED/NOT_RUN riêng cho từng lớp; mục tiêu demo 10 phiên đồng thời dưới 60 giây cần đo thực tế. Không sử dụng CV thật hoặc log secret khi kiểm chứng.
