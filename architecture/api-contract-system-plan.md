# Kế hoạch hợp đồng API toàn hệ thống

Ngày: 2026-10-27  
Trạng thái: Đã xác nhận thiết kế, chưa triển khai runtime  
Phạm vi: Public REST, Admin API, internal RPC và event/message

## 1. Mục tiêu và phạm vi

Thiết lập một chuẩn hợp đồng API thống nhất nhưng không gom ownership nghiệp vụ
giữa các service. Hợp đồng phải bảo vệ dữ liệu cũ, revision, approval, source
fence, approved snapshot, PDF export và các luồng xóa dữ liệu.

Phạm vi bao gồm:

- Public API qua API Gateway.
- User/Auth, Parser, Workflow, Matcher, Advisor/GitHub/Chat và CV Builder.
- Admin API và các endpoint health/readiness.
- Internal HTTP/RPC có xác thực service-to-service.
- RabbitMQ event giữa Workflow, Parser và Matcher.
- JSON Schema cho payload quan trọng và AsyncAPI có chọn lọc cho event.

Không bao gồm việc viết lại service, đổi database ownership, tự động áp migration
cloud hoặc xóa endpoint legacy trong giai đoạn đầu.

## 2. Nguyên tắc kiến trúc

1. Gateway là public entry point duy nhất của frontend.
2. Service sở hữu dữ liệu là nơi quyết định quyền, trạng thái và tính hợp lệ cuối.
3. Workflow vẫn điều phối pipeline CV/JD: parse → matching → hoàn tất/thất bại.
4. Advisor và CV Builder giữ domain job riêng khi job có lifecycle và dữ liệu riêng.
5. Contract trung tâm định nghĩa chuẩn chung; contract chi tiết vẫn nằm gần service.
6. Không nhận `userId` từ client để quyết định owner hoặc định tuyến.
7. Mọi mutation quan trọng phải có idempotency hoặc optimistic concurrency.
8. Không trả secret, token, raw CV, prompt, stack trace hoặc provider exception.

## 3. Cấu trúc tài liệu đích

```text
architecture/api-contract/
├── README.md
├── standards.md
├── auth-and-security.md
├── errors.md
├── pagination-and-idempotency.md
├── job-lifecycle.md
├── compatibility-matrix.md
├── public/
│   ├── gateway.openapi.yaml
│   └── admin.openapi.yaml
├── internal/
│   ├── service-rpc.md
│   └── service-auth.md
├── events/
│   ├── asyncapi.yaml
│   └── schemas/
└── schemas/
    ├── error.schema.json
    ├── pagination.schema.json
    ├── job-status.schema.json
    └── correlation.schema.json
```

Contract riêng hiện có của từng service tiếp tục là nguồn chi tiết nghiệp vụ;
tài liệu trung tâm chỉ điều phối chuẩn, ownership, compatibility và liên kết.

## 4. Chuẩn public REST

Runtime giữ prefix `/api` để không phá frontend và client hiện tại. `X-API-Version:
1` là version mặc định cho contract chuẩn. Chỉ dùng `/api/v2` khi có breaking
change không thể tương thích bằng field tùy chọn hoặc adapter.

Header chuẩn:

- `Authorization: Bearer <access-token>`.
- `X-Request-Id: UUID`, Gateway tạo nếu thiếu.
- `Idempotency-Key: UUID` cho upload và mutation tạo job.
- `X-API-Version: 1`.
- `X-CSRF-Protection: 1` cho mutation dùng cookie/session.
- `Origin` theo allowlist.

Response JSON chuẩn:

```json
{
  "success": true,
  "data": {},
  "meta": {
    "requestId": "uuid",
    "timestamp": "2026-10-27T10:00:00Z",
    "version": 1
  }
}
```

PDF/stream binary là ngoại lệ: trả trực tiếp `application/pdf`, `no-store`,
`X-Request-Id`, không bọc JSON. Response shape cũ được giữ trong compatibility
period nếu frontend đang phụ thuộc.

## 5. Inventory và ownership

| Domain | API | Owner |
|---|---|---|
| Auth/account | login, refresh, profile, consent, deletion | User |
| CV/JD source | upload, parse, revision, confirm, history | Parser |
| Workflow | task, status, retry, history | Workflow |
| Matching | CV-JD/career match, score, gap, evidence | Matcher |
| GitHub | connection, repository, collection, evidence, delete | Advisor |
| Chat | session, context, message, delete | Advisor |
| CV Builder | draft, preview, generate, approve, export, PDF | CV Builder |
| Admin | users, catalog, skills, audit, stats | User/Matcher/Gateway |
| Health | health, readiness, dependency status | Từng service/Gateway |

Mỗi endpoint phải ghi method/path, visibility, auth, request/response schema,
error codes, idempotency, version/source fence, pagination/binary behavior,
retry/timeout, audit và deletion impact.

## 6. Workflow và event contract

Workflow giữ vai trò orchestrator cho:

```text
workflow.created
→ cv.parse.requested
→ cv.parsed / cv.parse.failed
→ match.requested
→ matching.completed / matching.failed
→ workflow.completed / workflow.failed
```

Event envelope bắt buộc có `eventId`, `eventType`, `schemaVersion`, `occurredAt`,
`producer`, `taskId`, `userId`, `attempt` và `payload` tối thiểu. Consumer phải
idempotent, kiểm owner/task/input version và đưa message lỗi quá retry vào DLQ.

Event không chứa JWT, GitHub token, raw CV, prompt hoặc PDF. AsyncAPI/JSON Schema
áp dụng trước cho Workflow–Parser–Matcher; Advisor và CV Builder tiếp tục dùng
domain job contract riêng, không phát event thay đổi Workflow nếu chưa có use case
được duyệt.

## 7. Idempotency, version và approval fence

- Cùng owner + cùng request key + cùng payload trả kết quả cũ.
- Cùng key nhưng payload khác trả `409 REQUEST_ID_CONFLICT`.
- Mutation chỉnh sửa dùng `expectedVersion`; lệch version trả `409 VERSION_CONFLICT`.
- Kết quả gắn `userId`, revision/source IDs, task ID, input version và hash/snapshot.
- Sửa nguồn làm kết quả cũ thành superseded.
- Sửa draft làm approval/PDF thành stale.
- Preview không tạo approval hoặc job.
- Export chỉ dùng approved snapshot; không cần source GitHub hiện tại.
- Worker đến muộn phải bị chặn bởi owner, tombstone, lease và version fence.

## 8. Bảo mật và deletion

Gateway xác thực ở biên; service sở hữu dữ liệu xác thực lại owner và trạng thái
tài khoản. Resource khác owner trả `404`; tài khoản bị khóa trả `403`.
Internal RPC dùng service identity, audience, timestamp/nonce hoặc HMAC.

Deletion dùng lifecycle `DELETE_REQUESTED → DATA_PURGED →
STORAGE_CLEANUP_PENDING → DELETED`. Worker cleanup có lease; không trả hoàn tất
khi object storage chưa xác nhận. Account tombstone và source deletion chặn worker
ghi kết quả muộn. GitHub unlink giữ lịch sử; purge mới xóa dữ liệu dẫn xuất theo
contract.

## 9. Kiểm thử và rollout

### Kiểm thử

1. JSON Schema validation cho request/response/event.
2. Gateway consumer contract với từng upstream.
3. Provider contract tại từng service.
4. Test owner isolation, error code, idempotency, CAS, retry, deletion và legacy payload.
5. E2E: upload → parse → confirm → matching → evidence → draft → approve → PDF.
6. Chaos cases: worker muộn, hai tab sửa, source unlink, account deletion và storage lỗi.

### Rollout

1. Inventory endpoint/event và ownership matrix.
2. Tạo schema/contract ở chế độ cảnh báo, chưa đổi runtime.
3. Chuẩn hóa correlation/error nhưng giữ response cũ.
4. Bật validation nghiêm ngặt theo từng domain.
5. Cập nhật Gateway/frontend adapter.
6. Chạy smoke test liên service và theo dõi lỗi.
7. Chỉ dọn legacy sau khi `rg`, route map, contract test và E2E chứng minh không còn consumer.

## 10. Giả định phi chức năng

- Quy mô ban đầu khoảng 10 user đồng thời; SLO thực tế phải đo, chưa coi là cam kết.
- Ưu tiên owner isolation, không lưu PII trong log/event.
- Nhóm phát triển tự vận hành; chưa yêu cầu HA 24/7.
- Mỗi service chịu trách nhiệm migration và rollback contract của mình.
- Compatibility period phải được ghi rõ trước khi bỏ field/endpoint.

## 11. Decision log

1. Chọn contract theo ownership, có chuẩn trung tâm, thay vì một OpenAPI khổng lồ.
2. Dùng AsyncAPI/JSON Schema có chọn lọc cho event và API rủi ro cao.
3. Giữ `/api` để tương thích runtime; dùng `X-API-Version` trước `/api/v2`.
4. Giữ Workflow làm orchestrator pipeline CV/JD.
5. Giữ Advisor/CV Builder domain job riêng.
6. Dùng idempotency, CAS và source/approved snapshot fence.
7. Không đổi database ownership hoặc xóa legacy trong đợt contract đầu.

## 12. Trạng thái triển khai contract

- Phase 1 hoàn tất: chuẩn chung, JSON Schema, OpenAPI/AsyncAPI inventory và compatibility matrix.
- Phase 2 hoàn tất: route inventory Gateway tại `architecture/api-contract/public/route-inventory.md` và test chống lệch inventory tại `services/1.api-gateway/test/contract-inventory.test.js`.
- Gateway runtime tests hiện xác nhận allowlist, owner/auth boundary, internal route blocking, binary PDF forwarding và route forwarding.
- Chưa bật response-envelope enforcement hoặc tự động thêm `X-Request-Id` vì đây là thay đổi runtime cần rollout riêng.
- Chưa đổi routing key RabbitMQ; contract ghi rõ command `match.requested` và result `matching.completed/failed` theo runtime hiện tại.
- Phase tiếp theo: provider/consumer contract test cho từng service và schema validation ở chế độ cảnh báo.
- Phase 3 đang triển khai: Parser có 5 contract tests cho event alias/version/failure reason; Matcher có 3 contract tests cho command/result/failure. CV Builder tiếp tục dùng các test approval/export snapshot hiện có làm provider contract.
- Schema validation hiện chạy ở test/documentation layer; chưa chặn traffic runtime và chưa tự động sửa payload legacy.
- Phase 4 hoàn tất đợt Gateway rollout: correlation, structured error và JSON-object shape validation áp dụng cho toàn bộ `/api/*` và `/auth/*`; response thành công/PDF vẫn giữ compatibility.
- Gateway chặn JSON sai với `422 VALIDATION_INVALID_JSON`, không forward xuống upstream. Validation field-level, owner, revision, approval và business state vẫn thuộc service owner.
- Upload binary và PDF không bị buffer; Gateway tiếp tục streaming/forward trực tiếp.
