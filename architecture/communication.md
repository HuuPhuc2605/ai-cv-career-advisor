# Communication Architecture

## 1. Ma trận giao tiếp (Sync vs Async)

| Từ                      | Đến                           | Giao thức        | Đồng bộ? |
| -------------------------- | -------------------------------- | -------------------- | ---------- |
| Web/Mobile Client            | API Gateway                        | REST JSON / WebSocket   | Sync         |
| API Gateway                   | User Service                        | REST (HTTP)               | Sync         |
| API Gateway                   | Workflow Orchestrator                | REST (HTTP, multipart)      | Sync (trả `taskId` ngay, xử lý thật là async phía sau) |
| API Gateway                   | Advisor Chatbot Service                | REST + relay WebSocket        | Sync         |
| Workflow Orchestrator           | Document Parser Service                 | RabbitMQ event                   | Async        |
| Document Parser Service          | Workflow Orchestrator                    | RabbitMQ event                    | Async        |
| Workflow Orchestrator           | Matcher & Gap Analysis Service            | RabbitMQ event                     | Async        |
| Matcher & Gap Analysis Service    | Workflow Orchestrator                      | RabbitMQ event                      | Async        |
| Workflow Orchestrator           | Email Service                              | RabbitMQ event → Notification Adapter | Async  |
| Document Parser Service          | AI/LLM Provider                              | HTTP (external)                        | Sync (có timeout) |
| Document Parser Service          | Object Storage                                | SDK (S3/MinIO, external)                 | Sync |
| Advisor Chatbot Service            | AI/LLM Provider                                | HTTP (external)                            | Sync (có timeout + fallback) |
| Mọi service nghiệp vụ                | PostgreSQL                                       | SQL (SQLAlchemy/TypeORM)                     | Sync |

**Nguyên tắc:** không service nghiệp vụ nào (Document Parser, Matcher & Gap, Advisor Chatbot) gọi HTTP trực tiếp lẫn nhau. Mọi điều phối giữa Document Parser và Matcher & Gap đi qua Workflow Orchestrator bằng event.

## 2. Quy ước REST (áp dụng cho mọi endpoint public qua API Gateway)

- Base path: `/api/v1`
- Xác thực: JWT Bearer token (trừ `/auth/register`, `/auth/login`)
- `id`: UUID
- Timestamp: ISO 8601 (`2026-09-08T14:30:00Z`)
- Upload file: `multipart/form-data`
- Response bao bọc thống nhất:

```json
// Thành công
{ "success": true, "data": { }, "meta": { "timestamp": "..." } }

// Thất bại
{
  "success": false,
  "error": { "code": "CV_FILE_TYPE_NOT_SUPPORTED", "message": "...", "details": {} },
  "meta": { "timestamp": "...", "requestId": "req_01K..." }
}
```

## 3. Quy ước Event (RabbitMQ)

- Exchange: `workflow-exchange` (kiểu `topic`)
- Naming: `<domain>.<action>` cho thành công, `<domain>.<action>.failed` cho thất bại (vd `cv.parse.requested`, `cv.parsed`, `cv.parse.failed`)
- Payload luôn kèm `taskId` để trace xuyên suốt một workflow

| Routing key             | Publisher                     | Consumer                          |
| -------------------------- | -------------------------------- | -------------------------------------- |
| `cv.parse.requested`         | Workflow Orchestrator               | Document Parser Service                   |
| `cv.parsed`                    | Document Parser Service              | Workflow Orchestrator                        |
| `cv.parse.failed`               | Document Parser Service               | Workflow Orchestrator                         |
| `match.requested`                 | Workflow Orchestrator                  | Matcher & Gap Analysis Service                  |
| `career.matched`                    | Matcher & Gap Analysis Service           | Workflow Orchestrator                             |
| `match.failed`                        | Matcher & Gap Analysis Service            | Workflow Orchestrator                              |
| `workflow.completed`                    | Workflow Orchestrator                       | Notification Adapter → Email Service                 |
| `workflow.failed`                         | Workflow Orchestrator                        | Notification Adapter → Email Service                  |

**Reliability policy (Workflow Orchestrator):**
- Idempotency key: `idem:{taskId}:{step}` (Redis, TTL 24h) — bỏ qua nếu đã xử lý.
- Retry: tối đa 3 lần, backoff 5s / 30s / 2m.
- Vượt quá retry → đẩy vào `workflow.dlq`, cập nhật `status = failed`.

## 4. WebSocket (Chat streaming)

- Endpoint: `wss://<gateway>/ws/chat` (client) → relay tới `Advisor Chatbot Service /ws/chat/{sessionId}`
- Auth: JWT truyền qua query string khi handshake, verify trước khi accept connection.
- Message format:

```json
// Client gửi
{ "message": "..." }

// Server stream
{ "event": "chat.chunk", "delta": "..." }
{ "event": "chat.done" }
```

## 5. Bảng mã lỗi / reason dùng chung

| Code / reason                | Phát sinh tại              | Ý nghĩa                          |
| -------------------------------- | ------------------------------ | ------------------------------------ |
| `UNAUTHORIZED`                     | API Gateway                       | Token thiếu/không hợp lệ/hết hạn        |
| `CV_FILE_TYPE_NOT_SUPPORTED`         | Document Parser Service              | File không phải PDF/DOCX                  |
| `CV_FILE_TOO_LARGE`                    | Document Parser Service               | File vượt quá 10MB                          |
| `LLM_TIMEOUT`                            | Document Parser Service                | AI/LLM Provider không phản hồi trong 30s      |
| `NO_CANDIDATE_SKILLS`                      | Matcher & Gap Analysis Service            | User chưa có skill nào để matching               |
| `CAREER_CATALOG_EMPTY`                       | Matcher & Gap Analysis Service             | Danh mục career trống                              |

> Thêm mã lỗi mới phải cập nhật bảng này **và** phần Output Contract trong `contract.md` của service tương ứng.

## 6. Correlation & Tracing

- `taskId`: sinh tại Workflow Orchestrator khi bắt đầu workflow, truyền xuyên suốt mọi event liên quan (parse, match, notification) — dùng để trace 1 lượt xử lý CV trong log.
- `requestId`: sinh tại API Gateway cho mỗi request REST, chỉ xuất hiện trong response lỗi (`meta.requestId`) — dùng để tra log 1 request cụ thể từ phía client.

## Hợp đồng User Service Supabase (2026-10-02)

API trực tiếp dưới /auth được mô tả tại [User Service Supabase](../services/3.user-service/docs/supabase-setup.md). Trong service này response JSON trực tiếp; envelope /api/v1 ở trên vẫn là thiết kế Gateway chưa triển khai. userId là UUID Supabase; token kiểm tra qua JWKS. Refresh/session nhận cookie HttpOnly, không nhận refreshToken body; mọi POST/PUT yêu cầu X-CSRF-Protection: 1. Recovery, gửi lại và xác minh email là endpoint công khai có rate limit; profile/consent yêu cầu Bearer JWT. Gateway/proxy cần giữ Set-Cookie, Cookie, Origin và header CSRF, đồng thời ánh xạ prefix/path cookie theo topology. Avatar API cũ trả 410; contract mới thay thế luồng JWT/refresh JSON cũ của User Service.
