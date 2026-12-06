# Advisor Chatbot Service

Service 6 hiện thực [thiết kế đã duyệt](../../architecture/advisor-chatbot-design.md):
tư vấn chung hoặc theo CV/matching, nhiều hội thoại lưu được, REST đầy đủ.
Không sửa CV, xuất PDF, đọc GitHub, tìm web hay tính lại điểm.

## Chuẩn bị

Python 3.11+ (Docker kiểm chứng Python 3.12), Supabase cùng project hiện tại.
Phụ thuộc Parser migrations001–007 và Matcher migrations001–004 cùng Workflow
matching inputs đã có. Không chạy `data.sql` thay migration.

1. Review rồi chạy toàn bộ [migration Advisor001](migrations/202610170001_advisor.sql)
   trong Supabase SQL Editor bằng tài khoản quản trị. Migration tạo
   `advisor_sessions`, `advisor_turns`, RPC, RLS/grants và trigger cleanup;
   không thay dữ liệu CV/matching. Đây là migration một lần, không chạy lại mù.
2. Copy `.env.example` thành `.env`, điền cùng SUPABASE_URL/backend secret và
   Gemini key/model mà tài khoản có quyền generateContent. Không dùng publishable
   key cho persistence. Không đưa key vào Vite, log hay Git.
3. Từ root:

```powershell
python -m pip install -e ./packages
python -m pip install -r ./services/6.advisor_chatbot-service/requirements.txt
Set-Location ./services/6.advisor_chatbot-service
python -m uvicorn app.main:app --host 127.0.0.1 --port 8003 --no-access-log
```

Gateway đọc `ADVISOR_SERVICE_HOST`/`ADVISOR_SERVICE_PORT`, mặc định127.0.0.1:8003.
Sau cập nhật Gateway/frontend, vào **Tư vấn AI** bằng tài khoản đăng nhập.
Chọn tư vấn chung, CV revision confirmed hoặc matching COMPLETED. Đổi nguồn tạo
cuộc mới. Lịch sử/phân trang đọc server, không lưu chat/token vào localStorage.
Nội dung câu hỏi/lịch sử gần đây/ngữ cảnh liên quan được gửi Google Gemini;
giao diện thông báo trước khi chat. Retention ở provider phụ thuộc chính sách
tài khoản; cần xác minh trước dùng dữ liệu cá nhân trong môi trường công khai.

Docker từ root sau khi áp migration:

```powershell
./scripts/prepare-docker-env.ps1
docker compose config --quiet
docker compose up -d --build advisor gateway frontend
```

Không tự áp SQL lúc startup. `/health` chỉ kiểm tra tiến trình; `/ready` kiểm
tra RPC persistence (không gọi LLM hoặc chứng minh model/quota khả dụng).
Thiếu migration trả503, không fallback sang dữ liệu mẫu. Chat demo công khai cũ
vẫn tách khỏi chat thật.

## Reliability, nguồn dữ liệu và xóa

JWT Supabase ES256/RS256 xác minh ở Gateway và backend; owner lấy từ JWT, không
nhận userId trong body. UUID requestId chống trùng theo session; cùng ID khác
nội dung/ngôn ngữ trả409. Mỗi session một lượt RUNNING. Chỉ retry lượt cuối bị
lỗi; completed replay trả nguyên phản hồi đã lưu, không gọi LLM.

Lease40s phục hồi process crash khi lần đọc/claim kế tiếp. Provider timeout12s,
pipeline deadline18s sau claim; tổng mục tiêu20s cần đo, không phải hard SLA
(xác thực, persistence cleanup hoặc mạng có thể vượt). Persistence timeout3s.
Fail không lưu phản hồi giả thành thành công; retry HTTP cùng requestId.

Ngữ cảnh đọc bằng `parser_history`/`matcher_history`, gắn revision và hash kết
quả matching; không tự chuyển sang revision mới. `parser_advisor_revisions` là
hợp đồng đọc metadata thuộc Parser được bổ sung trong gói SQL tích hợp này.
Account fence gọi `parser_lock_account` theo thứ tự account→session. Trigger
`advisor_account_cleanup` dọn dữ liệu Advisor khi `parser_deletions` nhận tombstone;
không coi đó là hoàn tất xóa object/dữ liệu service khác. Xóa chat cascade và
token/lease ngăn worker muộn ghi lại. Nguồn bị xóa/chuyển kết quả thì dừng dùng
nguồn và lịch sử để sinh câu trả lời; người dùng chọn chat mới.

Giới hạn: tin nhắn4000 ký tự; title120; tối đa250 lượt/session (tạo chat mới);
trang20/tối đa50; tối đa6 lượt hoàn tất gần nhất trong ngân sách12000 ký tự;
ngữ cảnh nguồn24000 ký tự, nguồn đơn3000; câu trả lời tối đa12 block/10000 ký tự,
LLM tối đa2200 output tokens. Phần ngữ cảnh bị cắt được đánh dấu.

Validator kiểm tra schema, loại nguồn, ID dẫn chứng và số liệu mới trong block
dữ kiện/viết lại. Không bảo đảm phát hiện mọi kỹ năng/suy diễn sai hoặc mọi
prompt injection; cần người đánh giá theo rubric trước nghiệm thu chất lượng.

## Kiểm thử

Từ thư mục service, sau khi cài package dùng chung:

```powershell
python -m pytest -q
```

Integration PostgreSQL dùng DB riêng, test sẽ DROP SCHEMA public trong
**advisor_test trên loopback**, tuyệt đối không dùng DB dùng chung:

```powershell
docker run --name cvision-advisor-test-db -e POSTGRES_PASSWORD=advisor_test_only -e POSTGRES_DB=advisor_test -p 127.0.0.1:18436:5432 -d postgres:16-alpine
$env:ADVISOR_TEST_DSN='postgresql://postgres:advisor_test_only@127.0.0.1:18436/advisor_test'
python -m pip install 'psycopg[binary]>=3.2,<4'
python -m pytest -q
```

Test dùng các hợp đồng đọc Parser/Matcher thật trên schema fixture, kiểm tra API
với PostgreSQL, hai mode matching, owner, result drift, retry/replay, lease,
claim cạnh tranh và tombstone/xóa. Không phải cloud E2E.

Smoke Gemini thật sau khi pytest đã chuẩn bị DB riêng (tối đa10 request, có dùng
quota provider; dữ liệu hoàn toàn giả lập):

```powershell
python scripts/verify_local.py --jobs 10
```

Script chỉ xóa session do chính lượt chạy tạo; lưu thống kê không chứa prompt/key
ở `.local/advisor/local-live-verification.json`. Không thay đánh giá bởi người.

Gateway: `npm.cmd test`; frontend: `npm.cmd test`, `npm.cmd run build`,
`npx.cmd playwright test e2e/advisor.spec.ts --workers=1`.
Browser test mock API, desktop/mobile sáng/tối, create/retry/reopen/delete.
Xem [báo cáo kiểm chứng](../../doc/advisor-implementation.md) để biết giới hạn.

### Bong bóng chat và clock tolerance

Bong bóng Tư vấn AI ở workspace mở hộp chat ngay trên trang đang xem; Escape/nút
thu gọn giữ bản nháp. Trên trang Tư vấn AI dùng giao diện đầy đủ. Modal native
quản lý focus/inert; state cá nhân bị bỏ khi logout/đổi tài khoản.
Advisor dùng JWT_CLOCK_SKEW_SECONDS mặc định30 (giới hạn0–30) để chịu chênh đồng
hồ nhỏ khi Supabase phát JWT. Không bỏ kiểm chữ ký/issuer/audience/exp; service
khác dùng thư viện chung vẫn mặc định0 trừ khi cấu hình rõ.

### Ngôn ngữ và khung chat tự động

Không cần chọn ngôn ngữ: hỏi Việt/Anh thì trợ lý đáp theo câu hỏi mới nhất;
đổi ngôn ngữ trong cùng cuộc chat được hỗ trợ. Tin ngắn mơ hồ theo phản hồi
trước. Tham số REST language được giữ làm fallback để không đổi schema/retry.
Khung chat có lịch sử thu gọn, gửi câu đầu tự tạo hội thoại, Enter gửi,
Shift+Enter xuống dòng, ô nhập neo dưới; nguồn CV/matching nằm trong Ngữ cảnh.
# Mở rộng GitHub–CV

Luồng riêng **GitHub & CV**: liên kết GitHub App, chọn tối đa3 repo/1 CV confirmed,
worker thu thập tại commit cố định, khai vai trò, duyệt đúng JSON/đoạn CV trước
Gemini, sao chép gợi ý hoặc chọn nguồn cho chat. Không gửi code/diff cho Gemini.
Chưa có App thì UI báo chưa cấu hình và chat hiện tại tiếp tục hoạt động.

Hướng dẫn tạo App, quyền, biến môi trường, SQL002 và Docker:
[docs/github-setup.md](docs/github-setup.md). Migration mới:
[202610170002_github.sql](migrations/202610170002_github.sql), chạy sau001.
Không chạy lại001; chưa tự áp migration lên Supabase của người dùng.


## Admin — 2026-10-19

Shared current_user kiểm User account state trực tuyến: blocked403, dependency503.
GET /admin/advisor/stats chỉ counts sessions/turn states, không title/chat/context.
Migration202610190003_admin.sql sau UserAdmin002. Không hủy job/response đã nhận.
Runbook doc/admin-implementation.md từ root; chưa rollout cloud.

Migration `202610210004_github_bulk_delete.sql` adds owner-locked atomic deletion of 1–500 selected GitHub jobs or every job for an owner (`p_job_ids = NULL`). The CV Builder calls it with the authenticated owner; it validates all IDs before deletion. Existing delete triggers remove derived chats and CV Builder source data. Apply it to the shared Supabase schema before deploying the new Builder endpoint/UI. This purge preserves the GitHub connection unless the user separately chooses unlink-and-purge.
