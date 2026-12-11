# API Gateway (BFF) — Architecture Contract

Docker update2026-10-14: runtime có HOST và upstream *_SERVICE_HOST từ cấu hình
server; default loopback giữ local, root Compose dùng Docker DNS và bind0.0.0.0 bên
trong container. Không nhận upstream từ request; JWT, route allowlist và body limits
giữ nguyên. Runtime hiện tại và route thực tế tham khảo README; các route chat bên
dưới vẫn là thiết kế, không được thêm bởi nhiệm vụ Docker.

## 1. Responsibility

API Gateway chịu trách nhiệm:

- Là điểm vào REST/WebSocket duy nhất cho Web/Mobile Client.
- Xác thực JWT Bearer token cho mọi route cần đăng nhập.
- Định tuyến (route) request tới đúng service phía sau theo path.
- Forward file upload (multipart/form-data) dạng streaming, không buffer toàn bộ file.
- Chuẩn hoá lại response/error trả về client theo envelope chung của hệ thống.
- Relay WebSocket connection cho chat real-time tới Advisor Chatbot Service.

## 2. Out of Scope

API Gateway **không** chịu trách nhiệm:

- Bất kỳ business logic nào (parse CV, matching, chấm điểm, chat AI…).
- Truy cập trực tiếp PostgreSQL hoặc bất kỳ database nào.
- Lưu trữ trạng thái (stateless — không giữ session/task state).
- Tạo/emit event RabbitMQ (không tham gia luồng bất đồng bộ nội bộ của Workflow Orchestrator).
- Gọi trực tiếp AI/LLM Provider, Object Storage, hay Email Service.

## 3. Input Contract

Nhận **REST/WebSocket request** từ Web/Mobile Client:

```json
POST /api/v1/cv
Headers: { "Authorization": "Bearer <JWT>" }
Body (multipart/form-data): { "file": <binary> }
```

```json
POST /api/v1/chat/sessions/{id}/messages
Headers: { "Authorization": "Bearer <JWT>" }
Body: { "message": "..." }
```

| Field                  | Bắt buộc | Ghi chú                          |
| ------------------------ | -------- | ------------------------------------ |
| `Authorization` header   | ✅ (trừ public route) | JWT Bearer, verify trước khi route |
| Body theo route           | ✅       | Validate bằng DTO trước khi forward   |

## 4. Output Contract

**Response thành công:**

```json
{ "success": true, "data": { }, "meta": { "timestamp": "..." } }
```

**Response lỗi:**

```json
{
  "success": false,
  "error": { "code": "UNAUTHORIZED", "message": "...", "details": {} },
  "meta": { "timestamp": "...", "requestId": "req_01K..." }
}
```

Mọi response trả về client **phải** đi qua envelope trên — kể cả khi service phía sau trả nguyên trạng khác format.

## 5. Data Contract

**Read:** không có.
**Write:** không có.

API Gateway **không sở hữu bảng dữ liệu nào** — hoàn toàn stateless, không kết nối PostgreSQL.

## 6. Communication Contract

| Từ              | Đến                       | Cách thức                          |
| ---------------- | --------------------------- | -------------------------------------- |
| Web/Mobile Client | API Gateway                 | REST JSON / WebSocket                    |
| API Gateway       | User Service                 | Sync HTTP (REST)                          |
| API Gateway       | Workflow Orchestrator         | Sync HTTP (REST), forward file streaming   |
| API Gateway       | Advisor Chatbot Service        | Sync HTTP (REST) + relay WebSocket          |

API Gateway **không** giao tiếp qua RabbitMQ và **không** gọi trực tiếp Document Parser hay Matcher & Gap Analysis Service (những service đó chỉ nhận lệnh từ Workflow Orchestrator).

## 7. Architecture Constraints

- Stack bắt buộc: Node.js 20 + NestJS (TypeScript).
- Toàn bộ route cần đăng nhập phải qua `JwtAuthGuard` trước khi tới controller.
- Prefix cố định: `/api/v1`.
- Không được thêm business logic vào Gateway — mọi logic nghiệp vụ đặt ở service phía sau.
- Không được kết nối trực tiếp tới PostgreSQL, RabbitMQ, hay AI/LLM Provider.
- Mọi lỗi từ service phía sau phải được map lại qua `HttpExceptionFilter` theo đúng envelope lỗi chung, không để lộ nguyên trạng lỗi nội bộ (stack trace, chi tiết service…) ra client.
- Thêm route mới phải cập nhật bảng route trong `structure.md` và contract này (Input/Output Contract) trước khi merge code.

## Local upload/JSON contract - 2026-10-07

POST /api/documents?filename=cv.pdf forwards raw binary to Parser POST /documents (not multipart); JWT Bearer and Idempotency-Key UUID required. Backend enforces <=10 MB and PDF/DOCX signatures. Returns cvId/documentVersion/fileType after S3+metadata registration; it does not start Workflow. Frontend subsequently POSTs /api/workflows with cvId and optional UUID requestId; Workflow deduplicates requestId per owner and rejects reuse for a different CV. GET /api/documents/{cvId}?taskId=... returns owner/task-scoped job state and result envelope (JSON in result.extractedData). Gateway preserves distinct existing response shapes; it does not invent a unified envelope. JWT validation is repeated at backend. Internal/admin routes are not exposed. See root LOCAL_DEMO_README.md.

## History routes2026-10-15
GET /api/documents, /api/documents/{id}/extractions, /api/documents/{id}/extractions/{jobId}, /api/documents/revisions/{revisionId} route Parser. GET /api/matches và /api/matches/{taskId}/history route Matcher. JWT/no-store như API hiện có; header X-Document-Name encode được chuyển tiếp, không log hoặc tổng hợp dữ liệu ở Gateway.

## Advisor REST — 2026-10-17

Allowlist /api/chat/contexts GET; /api/chat/sessions GET/POST;
/api/chat/sessions/{UUID} GET/DELETE; /api/chat/sessions/{UUID}/messages POST;
/api/chat/sessions/{UUID}/transcriptions POST (audio thô, giới hạn riêng 2 MB, 2026-12-11).
/api/chat/sessions/{UUID}/speech POST (JSON {requestId}, giới hạn 64 KB; trả audio WAV base64, 2026-12-11).
Upstream ADVISOR_SERVICE_HOST/PORT (mặc định127.0.0.1:8003), giữ Bearer JWT,
Origin, no-store và body limit64KB. Không expose RPC/admin/WebSocket.
Xem hợp đồng Service6 v1, không nhận host hoặc userId định tuyến từ client.
## GitHub Advisor — 2026-10-17

Allowlist `/api/github/{status,repositories,jobs}` GET;
`/api/github/{link,callback,jobs}` POST; `/api/github/connection` DELETE;
`/api/github/jobs/{UUID}` GET/DELETE;
`/api/github/jobs/{UUID}/{retry,preview,generate}` POST.
Đến cố định Advisor8003, JWT/Origin/64KB/no-store như chat. Callback POST vẫn
xác thực; không expose RPC, admin, webhook hoặc arbitrary proxy URL.


## CV Builder design preview — 2026-10-21

POST `/api/cv-builder/drafts/{UUID}/pdf-preview` → Builder `/cv-builder/drafts/{UUID}/pdf-preview`.
JWT/live access/Origin/64KB/no-store; trả binary PDF nguyên vẹn, không log payload.
GET cùng đường dẫn không được allow; không expose internal renderer hoặc RPC.

## Admin — 2026-10-19

Allowlist /api/admin/* theo architecture/admin-api-contract.md từ root thay ghi chú
cấm mọi Admin route trước đây trong phạm vi các endpoint cụ thể này. JWT và live
User state cho mọi /api: non-admin403, status dependency503. Overview chỉ health
metadata; không arbitrary proxy/RPC/legacy internal.
