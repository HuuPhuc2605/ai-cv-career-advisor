# Chạy CVision AI bằng Docker

Tại thư mục gốc repository:

```powershell
./scripts/start-docker.ps1
```

Hoặc dùng launcher (launcher tự bỏ qua build Matcher khi máy đã có image
`cvision-matcher:local` nhưng chưa có model artifact):

```powershell
./scripts/start-docker.ps1
```

Chỉ dùng `docker compose build` trực tiếp sau khi đã chuẩn bị đầy đủ
`.local/models/multilingual-e5-small` và `.local/wheels`; Dockerfile Matcher
cần hai thư mục này trong build context.

Mở **http://127.0.0.1:8080**. Docker chạy frontend tĩnh qua Nginx, Gateway,
User Service, Workflow, Parser API, Parser worker, Matcher E5 CPU và Redis.
Service6 hiện chỉ có tài liệu, chưa có runtime nên chưa thể chạy bằng Docker.
Frontend thật hiện hỗ trợ đăng nhập/upload/JSON; matching/advisor chưa được nối vào UI.

## Chuẩn bị lần đầu

- Docker Desktop Linux containers, Compose v2; Internet để tải image/dependencies.
  Nên cấp Docker ít nhất4GB RAM và giữ10GB dung lượng trống.
- Điền `.env` của Service1–5 từ các `.env.example`. Script chuẩn bị tạo bản dùng cho
  Docker tại `.local/docker/env`, bỏ dòng không phải KEY=value, không sửa bản gốc.
  Chạy lại script khi đổi cấu hình; không commit thư mục này hoặc in `compose config`
  đầy đủ vì chứa secret. Kiểm tra an toàn: `docker compose config --quiet`.
- Supabase Auth/schema/RPC, S3, RabbitMQ cloud và Gemini vẫn dùng cấu hình hiện có.
  Compose không tạo lại tài khoản, database cloud hoặc tự chạy SQL migration.
  Broker/vhost của Workflow, Parser, Matcher phải giống nhau.
- E5 cần artifact đã chuẩn bị tại `.local/models/multilingual-e5-small`:
  `python sevices/5.matching_gap-analysis/scripts/prepare_model.py --output .local/models/multilingual-e5-small` nếu chưa có.
  Build Matcher dùng wheelhouse CPU sẵn có hoặc tải dependencies chính thức.
  Launcher dùng image `cvision-matcher:local` sẵn có nếu thiếu model local và in cảnh
  báo; thay đổi source Matcher chỉ được đưa vào image sau khi chuẩn bị model và build
  lại. Nếu thiếu cả model lẫn image, launcher dừng với lệnh chuẩn bị cụ thể. Thư mục
  wheel cache không bắt buộc có sẵn; launcher tạo thư mục khi build Matcher.
- Parser cần key Gemini còn quota và S3 credentials. Không mount AWS profile host;
  dùng các biến S3_ACCESS_KEY/S3_SECRET_KEY/S3_REGION/S3_BUCKET trong Parser `.env`.
- Dừng các Workflow/Parser/Matcher và Parser worker đang chạy ngoài Docker khi sử
  dụng stack này thường xuyên, để tránh hai runtime cùng tiêu thụ broker cloud.
  Các launcher local vẫn dùng được khi đã `docker compose down`.

## Cấu hình mạng

| Container | Cổng bên trong |
| --- | --- |
| frontend |8080; xuất host127.0.0.1:8080|
| gateway |3000|
| user-service |3001|
| workflow |8002|
| parser |8001|
| parser-worker |Celery queue document-parser.jobs|
| matcher |8005|
| redis |6379; volume redis-data|

Nginx chuyển `/auth`, `/api`, `/health` tới Gateway cùng origin. Gateway gọi upstream
qua tên container; JWT/owner/CSRF/cookies vẫn do backend kiểm tra. Redis nội bộ được
dùng cho Workflow, tắt Redis IAM trong stack này; không thay cấu hình cloud gốc.
Chỉ frontend xuất cổng host, các backend/Redis ở mạng Docker riêng.

Đổi cổng web: `$env:CVISION_WEB_PORT='8081'` rồi chạy Compose; origin allowlist tự
theo cổng này. Stack dành cho HTTP loopback demo: cookie Secure=false và User Service
NODE_ENV=development. Khi triển khai công khai cần HTTPS và cấu hình cookie Secure.

## Quản lý

```powershell
docker compose ps
docker compose logs --tail 50 gateway parser parser-worker matcher workflow
docker compose restart parser parser-worker
docker compose down
```

`down` giữ volume Redis. Không dùng `down -v` nếu muốn giữ dữ liệu Redis.
`up --wait` chờ health của API/model, không chứng minh upload/Gemini E2E hoặc chất
lượng matching. Readiness Parser còn phụ thuộc worker và các dịch vụ cloud; xem log
nếu khởi động lỗi. Matcher warmup có thể mất hơn một phút lần đầu.

## Kiểm chứng2026-10-14

Build toàn bộ image và `start-docker.ps1 -NoBuild` PASS; cả8 container healthy,
kể cả ping đúng hostname worker Docker. Trang web/health200, thiếu token/cookie401,
origin lạ403. Tài khoản Auth synthetic: login, cookie HttpOnly, session, logout và
JWT routing Parser/Workflow PASS; account đã xóa. Gateway4 tests PASS, Parser111
tests trong Linux image PASS (URL Auth giả lập cho unit tests). Không chạy Gemini
hoặc upload CV trong lượt Docker này. Evidence .local/docker/verification.json và
auth-smoke.json. Stack kiểm thử đã dừng sau xác minh; image/volume giữ để khởi động
lại bằng lệnh trên, các tiến trình local có sẵn được giữ.

## Thiếu migration lịch sử

Nếu mục Lịch sử báo chưa sẵn sàng và RPC trả PGRST202, áp lần lượt Parser202610150007_history.sql và Matcher202610150004_history.sql theo sevices/4.document_parser-service/docs/history.md. Thiếu hai RPC này không chặn readiness/upload cốt lõi. Tên gốc của upload trong thời gian thiếu RPC không được lưu; API lịch sử chỉ hoạt động sau migration. Script start-docker in trạng thái container và log Parser khi startup thất bại.

## Advisor — 2026-10-17

Compose bổ sung service advisor (FastAPI8003, non-root, healthcheck /ready),
Gateway dùng ADVISOR_SERVICE_HOST=advisor,PORT=8003. Chuẩn bị .env service6 rồi
chạy scripts/prepare-docker-env.ps1. Review/áp SQL Advisor001 trước deploy;
không tự migration cloud. Chạy docker compose up -d --build advisor gateway frontend.
Xem sevices/6.advisor_chatbot-service/README.md. Ghi chú Service6 chưa có code
ở các mục lịch sử không còn mô tả source hiện tại.

## GitHub worker

Compose thêm advisor-worker dùng cùng image Advisor, env Advisor, concurrency1.
Khi thiếu GitHub App thì chờ; healthy heartbeat không có nghĩa GitHub đã cấu hình.
Tạo App và áp SQL002 theo sevices/6.advisor_chatbot-service/docs/github-setup.md.
