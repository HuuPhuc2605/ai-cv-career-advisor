# API Gateway local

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
Xem sevices/6.advisor_chatbot-service/README.md từ root. Cần SQL Advisor001 trước
khi khởi động dùng thật; các ghi chú chưa có chat phía trên là lịch sử.
