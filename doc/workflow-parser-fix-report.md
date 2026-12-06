# Workflow–Parser: báo cáo sửa lỗi 2026-10-07

Service 2 giữ nhiệm vụ điều phối trạng thái/retry và phát command. Service 4 tải, trích xuất, chuẩn hóa CV, lưu analysis và phát kết quả.

## Kiểm chứng

- Parser: **70 PASS**, `python -m pytest -q -p no:cacheprovider`.
- Workflow: **27 PASS, 3 SKIPPED**, `npm.cmd test`, JDK 17, BUILD SUCCESS. Hai test AWS và test Workflow–Parser live chưa chạy.
- Cloud thiếu `workflow_outbox` (404/PGRST205). Parser health cũ chưa có `contractVersion: 2`; worker hiện tại chưa tiêu thụ queue mới. **Chưa nghiệm thu E2E sau sửa.**
- PDF thật và DOCX giả lập đã PASS component integration ở lượt trước; không thay thế E2E state/persistence/broker. Xem [báo cáo cloud](services/4.document_parser-service/docs/document-cloud-test-results.md).

## Thay đổi

| Lỗi | Cách sửa |
| --- | --- |
| HTTPS S3 trong metadata bị từ chối | Ánh xạ hostname AWS chính xác của bucket được phép sang SDK; không fetch HTTP tùy ý |
| CV không tồn tại bị requeue mãi | Quarantine và reject không requeue |
| Worker khác ứng dụng khiến readiness PASS | Kiểm tra active queue `document-parser.jobs`; tách queue Celery |
| Event thiếu/sai attempt được nhận sau retry | Yêu cầu số nguyên đúng retryCount; legacy thiếu attempt chỉ nhận ở attempt 0 |
| extractedData null | Reject permanent invalid event |
| Command cũ được phát sau retry/reset | Retire outbox command sai attempt hoặc trước started_at hiện tại |
| Job muộn ghi sau đổi CV/hủy/reset | RPC fence owner/version/source/state/attempt/generation dưới khóa |
| Kết quả thế hệ trước được áp dụng | Parser trả workflowGeneration; Workflow bỏ generation khác |
| Thiếu schema/trigger vẫn nhận việc | Health RPC và guard trước nhận/transition/claim/recovery |
| Thiếu retry metadata vẫn retry | Dừng với lỗi dependency |
| Secret xuất hiện trong lỗi/log | Ẩn settings repr/input và sanitize lỗi publisher; giữ interrupt |
| Shutdown không await đủ tasks | Cancel rồi gather toàn bộ background tasks |

## Migration cần duyệt — chưa áp dụng cloud

1. [Workflow 003](services/2.workflow-orchestrator/supabase/migrations/202610070003_runtime_outbox.sql): tạo outbox, trigger retry/command/notification; xử lý trigger audit và foreign key legacy tới public.users. Có thay đổi timestamp/schema; cần đọc toàn bộ file và đối chiếu schema dev.
2. [Workflow 004](services/2.workflow-orchestrator/supabase/migrations/202610070004_runtime_guards.sql): health RPC xác minh bảng/trigger và guard RPC create/transition.
3. [Parser 003](services/4.document_parser-service/migrations/202610070003_parser_consistency.sql): thay RPC để fence job stale, health contractVersion 2, backfill generation cho job cùng thế hệ. Nhánh deletion nằm trong định nghĩa RPC; áp dụng migration không gọi nhánh xóa đó.

Các migration 001/002 của từng service là điều kiện trước. Sau khi được duyệt: Workflow 003 → 004; Parser 003. Backup, đối chiếu constraint/trigger và chạy qua Supabase SQL Editor. Không dùng data.sql thay migration. File SQL gộp không được tạo do auto-review từ chối; chưa thực hiện DDL cloud.

## Chạy lại sau migration

Trong Service 4, restart API và worker ở hai terminal:

```powershell
python -m uvicorn app.main:app --host 127.0.0.1 --port 8001
python -m celery -A app.workers.parse_worker.celery_app worker --loglevel=INFO --pool=solo --concurrency=1 --without-gossip --without-mingle --hostname=parser@%h
```

Chạy `python scripts/verify_runtime.py` ở terminal khác. Queue task mới là `document-parser.jobs`; queue request vẫn `document-parser.requests`.

Test live trong Service 2 dùng Spring context riêng. Không chạy một Workflow outbox publisher khác cùng project trong lúc test; cần không có command pending không liên quan. Dùng project dev và CV metadata được phép sở hữu:

```powershell
$env:WORKFLOW_PARSER_LIVE_TESTS = 'true'
$env:WORKFLOW_PARSER_TEST_CV_ID = '<CV metadata id được phép dùng>'
npm.cmd test
```

`WorkflowParserLiveTest` clone metadata theo ID riêng, tạo workflow/PARSING và durable command, phát RabbitMQ thật, chờ Parser job/analysis/outbox và Workflow MATCHING/history. Cleanup chỉ các row test theo ID; không xóa object CV nguồn. Context test không phát command Matcher tiếp theo. Đây là E2E core, chưa kiểm chứng HTTP JWT/Gateway. Test DOCX cần metadata/object DOCX hợp lệ, không đổi extension của PDF.

## Giới hạn

SQL đã kiểm tra cú pháp bằng pglast; transaction/locking PostgreSQL thật chưa kiểm chứng vì Docker daemon chưa chạy. Cloud migration, restart và E2E còn BLOCKED/NOT_RUN. Matcher cần echo attempt cho kết quả retry; Service 5 không sửa trong lượt này. JD/xác nhận revision, Gateway, crash/concurrency và tải 10 phiên chưa nghiệm thu. Không khẳng định đã loại bỏ mọi lỗi.

Quy trình logic-fix-all thực hiện bằng truy vết code và tests. LogicScore: N/A vì tài nguyên shared/common và công cụ tính score không có trong môi trường; không suy ra điểm từ số test PASS.

## Workflow DB approval update ? 2026-10-07

User approved Workflow DB changes after the initial auto-review rejection. Prepared [Workflow-only atomic SQL bundle](services/2.workflow-orchestrator/supabase/workflow-runtime-approved.sql) from migrations 003/004 and [read-only verification](services/2.workflow-orchestrator/supabase/verify-runtime-schema.sql). This supersedes the earlier statement that no combined file exists: no Workflow+Parser combined file exists; the new bundle contains Workflow only. SQL syntax passed pglast. No remote DDL was executed: current environment provides Data API credentials, but no SQL management tool or PostgreSQL connection. Apply the entire Workflow bundle in Supabase SQL Editor, then run verification; health must return ready/contractVersion 2. Parser DB changes are not covered by this approval.

## Real login/upload/JSON delivery update - 2026-10-07

Implemented Gateway JWKS/route/body boundaries, raw binary authenticated Parser upload with owner-bound RPC, workflow creation requestId replay protection, task-scoped JSON polling UI, and complete README runbook. Parser 78 PASS; Workflow 29 PASS/3 skipped; User 23 PASS; Gateway 4 PASS; frontend 12 PASS plus build and 2 Edge browser tests with mocked APIs. SQL migration 004 syntax passed; live SQL semantics not tested. User doctor confirms Auth/JWKS reachable and anonymous profile/consent access blocked; authenticated RLS/email delivery still needs live verification.

Cloud metadata probes passed tables/broker/S3/Gemini but Parser health contract and new-queue worker remain blocked. Upload migration 004 adds parser_register_upload/parser_upload_health and removes only legacy cvs->users owner FK. No Parser cloud DDL or real login/upload E2E was executed. Existing Gemini authorization remains scoped to the supplied CV. Orphan S3 reconciliation after ambiguous metadata failure remains a documented operational limit. Runbook: LOCAL_DEMO_README.md.

Logic Fix All: review focused on the request boundaries (JWT ownership, file bytes/size, idempotent metadata/task creation, stale task results, transport/session change, failure paths). Scores/invocation counts N/A; unavailable shared Logic-Lens resources do not justify invented values.

## Latest runtime probe

Workflow health v2, Parser health v2 and Upload health v1 all PASS on cloud. This supersedes the earlier Parser migration BLOCKED note. Agent did not execute remote DDL. New-queue worker remains BLOCKED. User/Workflow/frontend local ports respond; Gateway and Parser API are not running. Full live browser E2E is still NOT_RUN. Updated auth-only launcher now starts Gateway too; its syntax passed, but full launcher execution was not performed.
