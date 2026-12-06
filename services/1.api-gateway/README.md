# API Gateway local

CV Builder preview: POST `/api/cv-builder/drafts/{UUID}/pdf-preview` forward tới
Builder cố định, JWT/live account status/Origin/no-store/body limit64KB như các
mutation CV khác. Không expose renderer qua GET hoặc URL upstream do client chọn.

Node.js 22.14+, không có dependency npm ngoài. Copy .env.example thành .env nếu chưa có; điền SUPABASE_URL cùng project Auth. Chạy `npm.cmd start`, port 3000, bind 127.0.0.1. Tests: `npm.cmd test`.

Docker chung: [DOCKER_README](../../DOCKER_README.md). HOST điều khiển bind
(mặc định127.0.0.1); USER_SERVICE_HOST/PARSER_SERVICE_HOST/WORKFLOW_SERVICE_HOST
mặc định127.0.0.1, Compose dùng tên container. Upstream chỉ từ cấu hình server,
không từ request người dùng; route/JWT/CSRF và body limits giữ nguyên.

| Route | Backend |
| --- | --- |
| /auth/* theo allowlist register/login/session/profile/password/consent | User 3001, giữ cookie HttpOnly |
| POST /api/documents?filename=cv.pdf | Parser 8001 /documents, raw binary ≤10 MB, Idempotency-Key UUID |
| GET /api/documents/{cvId}?taskId=... | Parser đọc JSON theo owner/task |
| /api/workflows và status/history/retry/cancel | Workflow 8002 /internal/workflows |

JWT ES256/RS256 xác minh qua JWKS tại Gateway và backend. Không forward admin/internal route tùy ý. Body streaming có giới hạn và upstream timeout; lỗi dependency không fallback dữ liệu mẫu. Gateway không đọc DB/S3 hoặc gọi Gemini; chưa có chat/WebSocket/production deployment.

Hướng dẫn toàn hệ thống: [LOCAL_DEMO_README](../../LOCAL_DEMO_README.md).

## Advisor REST — 2026-10-17

Thêm /api/chat/contexts (GET), /api/chat/sessions (GET/POST),
/api/chat/sessions/{UUID} (GET/DELETE), /api/chat/sessions/{UUID}/messages (POST)
đến Advisor8003, host/port cấu hình ADVISOR_SERVICE_HOST/PORT. JWT, Origin,
64KB body limit và no-store giữ nguyên; không expose internal/RPC/WebSocket.
Xem services/6.advisor_chatbot-service/README.md từ root. Cần SQL Advisor001 trước
khi khởi động dùng thật; các ghi chú chưa có chat phía trên là lịch sử.


## Admin — 2026-10-19

Thêm allowlist /api/admin/* theo architecture/admin-api-contract.md từ root.
Mọi API đã xác thực kiểm User /admin/access trực tuyến sau JWT, timeout5s, fail closed;
mutation Admin cần CSRF. Overview probe fixed upstream health3s; stats theo owner.
Không expose RPC hoặc legacy admin/internal tùy ý. Cần migration Admin trước rollout.
Runbook: doc/admin-implementation.md từ root.
