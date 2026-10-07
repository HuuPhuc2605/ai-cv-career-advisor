# Supabase Data API — Document Parser

## Real upload/JSON flow (2026-10-07)

See [complete local runbook](../../../LOCAL_DEMO_README.md). Authenticated UI now uses real Gateway/User/Workflow/Parser APIs; public samples remain labeled. Apply Parser migrations 003/004, restart API/worker, and verify readiness before demo. Historical test/dependency notes below are not the latest deployment status.


## Runtime update ? 2026-10-07

Latest verification supersedes historical dependency/test results below: Parser **70 PASS**, Workflow **27 PASS / 3 SKIPPED**. Cloud lacks workflow_outbox; Parser requires migration 003 (health contractVersion 2) and a restarted worker on document-parser.jobs. Workflow requires migrations 003/004. Cloud migrations and E2E are not completed. See [fix report and rollout steps](../../../workflow-parser-fix-report.md).


Ngày 2026-10-07, người dùng xác nhận Service 4 dùng cùng project Supabase với Service 2/3: PostgREST + RPC, các bảng nghiệp vụ hiện có và bảng parser_* bổ sung. Quyết định này thay thế persistence runtime SQLAlchemy/DSN. Không cần DATABASE_URL hoặc mật khẩu PostgreSQL cho runtime.

## Cấu hình

```dotenv
SUPABASE_URL=https://your-project.supabase.co
SUPABASE_SECRET_KEY=
SUPABASE_TIMEOUT_MS=10000
```

Dùng backend secret/service_role key, không dùng publishable key để ghi dữ liệu Parser. Client gửi sb_secret_* bằng apikey, không dùng làm Bearer JWT. Legacy service_role JWT có apikey và Authorization: Bearer. SUPABASE_PUBLISHABLE_KEY nếu có trong env không được adapter backend sử dụng. SUPABASE_URL cũng là nguồn issuer/JWKS cho API người dùng; access token người dùng vẫn phải được xác thực và kiểm owner riêng.

Parser dùng cùng các bảng cvs, cv_analyses, skills và đọc workflows. Không ghi trạng thái workflows, profiles hoặc training_consents; không tạo bản sao những bảng này. Job/retry/result/outbox/revisions/tombstones của Parser nằm trong các bảng parser_* đã thiết kế.

## Schema đã kiểm chứng chỉ đọc

Đã đọc OpenAPI metadata Data API thật, không đọc CV/bản ghi cá nhân:

- cvs: id, user_id, file_url, file_type, version, file_hash, uploaded_at, updated_at, deleted_at.
- cv_analyses: id bigint, cv_id, task_id, status mặc định PENDING, extracted_data, created_at, updated_at.
- skills: id, name, category, skill_type, reuse_level, definition, description, esco_skill_uri, created_at, updated_at; **không có normalized_name**.
- workflows: id, user_id, cv_id, current_state, status, retry_count, last_error, started_at, completed_at, updated_at, last_error_code, deleted_at.

Các id/user_id/cv_id nghiệp vụ hiện là varchar, không ép đổi schema sang UUID. Giá trị identity vẫn là Supabase user UUID dạng chuỗi; ownership so metadata phía backend. cv_analyses.status là cột legacy, RPC insert để nguyên default và không dùng làm trạng thái toàn workflow; parse state thuộc parser_jobs. Hòa giải cột legacy trong nhiệm vụ schema riêng, không suy ra đã hoàn tất workflow từ cột này.

Probe mới sau khi người dùng tạo bảng: cả năm bảng parser_* truy cập thành công qua Data API với limit=0. RPC health vẫn trả **HTTP 404, PGRST202**. Cần chạy toàn bộ migration 002 và reload cache trước khi runtime xử lý job; không cần tạo lại bảng hoặc sửa DATABASE_URL.

Skill lookup đi RPC so tên bằng lower/trim/chuẩn hóa khoảng trắng, không query cột normalized_name không tồn tại. HTTP/metadata thành công không chứng minh transaction hoặc pipeline E2E.

## Migration cần review và áp dụng

1. `migrations/202610070001_parser_runtime.sql`: năm bảng Parser, RLS và index; không sửa hoặc tạo lại bảng nghiệp vụ.
2. `migrations/202610070002_supabase_rpc.sql`: RPC parser_operation và helper account lock, lease outbox, unique revision parent; chỉ service_role được execute. Không cấp quyền anon/authenticated.

Chạy theo thứ tự trong SQL Editor của **đúng project đã xác nhận**, sau khi review schema/trigger/FK và sao lưu môi trường có dữ liệu. Agent chưa áp dụng migration cloud trong lượt chuyển adapter. IF NOT EXISTS không tự sửa bảng đã có khác cấu trúc; cần đối chiếu columns/constraints nếu đã chạy phiên bản trước.

RPC SECURITY DEFINER đặt search_path public,pg_temp; caller backend key và kiểm owner/document/workflow trong RPC. HTTP riêng lẻ không giả lập transaction: finish ghi cv_analyses + terminal job + outbox trong cùng RPC, rollback cùng nhau khi lỗi. accept validate owner/source/version/retry/state và lưu inbox/job trong cùng transaction. claim/retry/revise/confirm/deletion có khóa chống race.

Outbox có lease 30 giây; publish confirm trước outbox_sent. Lỗi hoặc crash giữ stable eventId và chờ lease hết để phát lại. delete_start ghi tombstone, delete_finish đợi delivery lease đang chạy trước dọn DB; storage xóa idempotent giữa hai RPC. Không hứa transaction bao phủ object storage và broker. FK từ Matcher/Advisor có thể chặn cleanup: chưa success ACK cho tới khi điều phối xóa xử lý đúng.

## Kiểm tra sau áp dụng

RPC read-only health qua Data API:

```http
POST /rest/v1/rpc/parser_operation
apikey: <backend-secret>
Content-Type: application/json

{"p_operation":"health","p_args":{}}
```

Kỳ vọng status=ready, adapter=supabase-rpc. Không lưu header thật vào collection/Git. 404/PGRST202 thường nghĩa RPC chưa có trong schema cache; NOTIFY reload schema nằm trong migration. 401 cần kiểm tra key/project/biến trùng, 403 cần kiểm quyền execute. Không dùng password PostgreSQL hoặc publishable key để thay backend secret.

Sau đó chạy API/worker theo compose và thực thi V01–V22. `/ready` còn kiểm broker/worker, nên RPC health thành công chưa đủ làm API ready. Kiểm chứng PostgreSQL locking/result+outbox/deletion thật vẫn còn NOT_RUN cho tới khi migration được áp dụng và runtime dev hoạt động.

## Kiểm chứng local

48 kiểm thử Parser đạt: 34 ca reference/logic trước đây và 14 ca HTTP/mock adapter Supabase. Hai migration qua pglast parse_sql/parse_plpgsql. Đây là kiểm tra cú pháp, chưa kiểm constraint/trigger/runtime PostgreSQL. SQLAlchemy store/schema còn giữ làm local reference cho tests SQLite; runtime API/consumer/worker/pipeline không gọi engine/session_factory hoặc DATABASE_URL.
