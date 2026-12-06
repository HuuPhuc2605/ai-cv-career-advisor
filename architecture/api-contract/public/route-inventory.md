# Gateway Route Inventory — Runtime Baseline

Nguồn kiểm kê: `services/1.api-gateway/src/server.js`. Đây là baseline để đối
chiếu OpenAPI và consumer contract; không tự động mở route mới.

## Public/auth routes

| Method | Path | Upstream | Auth |
|---|---|---|---|
| `GET` | `/health` | Gateway | Không |
| `POST` | `/auth/login`, `/auth/register`, `/auth/refresh` và auth operations đã allowlist | User | Theo operation |

## Authenticated user routes

| Domain | Paths/runtime patterns | Upstream |
|---|---|---|
| Documents | `/api/documents`, `/api/documents/{id}`, extractions, revisions, confirm | Parser |
| Workflow | `/api/workflows`, `/api/workflows/{id}`, history/retry/cancel, `/api/workflows/matches` | Workflow |
| Matching | `GET /api/careers`, `GET /api/matches...` | Matcher |
| Chat | `/api/chat/contexts`, `/api/chat/sessions...` | Advisor |
| GitHub | status, repositories, jobs, link, callback, connection, retry, preview, generate | Advisor |
| CV Builder | bootstrap, drafts, preview, pdf-preview, generate, approve, export, jobs, PDF, deletions | CV Builder |

## Admin routes

- User: `/api/admin/access`, users, user stats/audit.
- Matcher: catalog, skills, matcher stats/audit.
- Services: parser/workflow/advisor stats.
- Gateway: `/api/admin/overview` health metadata.

## Explicitly blocked

- Arbitrary upstream proxy or host from client.
- `/internal/*` and service RPC through Gateway.
- Advisor WebSocket and legacy public chat WebSocket.
- `GET` for CV Builder `pdf-preview`.
- Unsupported methods such as PUT on chat sessions or DELETE on matching results.

## Known contract gaps to resolve in later phases

1. Một số auth route vẫn dùng `/auth/*`, trong khi public API khác dùng `/api/*`.
2. Response envelope chưa đồng nhất ở mọi endpoint runtime.
3. Gateway đã thêm `X-Request-Id` cho response lỗi/local và forward tới upstream; các service chưa bắt buộc phải log/echo theo cùng chuẩn.
4. OpenAPI inventory hiện mô tả nhóm route, chưa thay thế contract chi tiết của service.

## Runtime enforcement rollout

Gateway hiện áp dụng correlation, structured JSON errors và JSON-object shape
validation cho toàn bộ `/api/*` và `/auth/*`. Upload binary/PDF vẫn streaming hoặc
trả trực tiếp. Validation field-level, ownership, revision, approval và business
state vẫn do service owner kiểm tra.
5. Admin path cần tiếp tục đối chiếu với `architecture/admin-api-contract.md`.
