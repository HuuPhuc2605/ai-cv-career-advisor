# API Gateway (BFF) — Tech

## Giao thức & quy ước API (theo tài liệu Tuần 3)
- REST API, payload JSON.
- **JWT Bearer authentication** cho mọi request cần đăng nhập.
- Prefix đường dẫn cố định: `/api/v1`.
- `id` dùng **UUID**.
- Timestamp theo chuẩn **ISO 8601** (vd `2026-09-08T14:30:00Z`).
- Upload CV dùng `multipart/form-data` (Gateway chỉ forward, không xử lý file).
- Response convention thống nhất:
  - Thành công: `{ "success": true, "data": {...}, "meta": { "timestamp": "..." } }`
  - Thất bại: `{ "success": false, "error": { "code", "message", "details" }, "meta": { "timestamp", "requestId" } }`

## Đề xuất công nghệ (chưa cố định trong tài liệu gốc — cần chốt khi triển khai)
- **API Gateway framework:** Kong / Spring Cloud Gateway / NGINX + Lua, hoặc tự viết bằng Node.js (Express/Fastify) nếu muốn nhẹ và đồng bộ ngôn ngữ với các service khác.
- **JWT verification:** thư viện chuẩn theo ngôn ngữ chọn (vd `jsonwebtoken` cho Node.js, `jjwt`/Spring Security cho Java).
- **Service discovery / routing:** cấu hình route tĩnh (giai đoạn đầu, ít service) hoặc tích hợp service registry khi mở rộng.
- **Rate limiting / logging / tracing:** nên gắn `requestId` (đã có trong response error) xuyên suốt để trace một request qua nhiều service — chuẩn bị cho log tập trung (ELK) hoặc distributed tracing (OpenTelemetry) sau này.
- **Triển khai:** đứng trước User Service, Workflow Orchestrator, Advisor Chatbot Service; có thể deploy dạng container (Docker) đứng độc lập, scale ngang dễ dàng vì stateless.
