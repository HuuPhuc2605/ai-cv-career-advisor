# Workflow Orchestrator — Architecture Contract

## 1. Responsibility

Workflow Orchestrator chịu trách nhiệm:

- Nhận yêu cầu bắt đầu workflow (upload CV) từ API Gateway, tạo `taskId`.
- Quản lý vòng đời task qua Workflow State Machine: `queued → processing → done/failed`.
- Publish lệnh `cv.parse.requested` cho Document Parser Service, chờ kết quả (`cv.parsed` / `cv.parse.failed`).
- Publish lệnh `match.requested` cho Matcher & Gap Analysis Service, chờ kết quả (`career.matched`).
- Retry với backoff khi một bước lỗi tạm thời; đẩy vào DLQ khi vượt quá số lần retry cho phép.
- Đảm bảo idempotency (không xử lý trùng một event cho cùng `taskId`).
- Gửi thông báo hoàn thành/thất bại cho người dùng qua Email Service (qua Notification Adapter).

## 2. Out of Scope

Workflow Orchestrator **không** chịu trách nhiệm:

- Trích xuất/chuẩn hoá nội dung CV (thuộc Document Parser Service).
- Tính matching score, phân tích skill gap, xếp hạng career (thuộc Matcher & Gap Analysis Service).
- Gọi trực tiếp AI/LLM Provider hay BERT model.
- Xử lý chat/tư vấn (thuộc Advisor Chatbot Service).
- Gọi trực tiếp HTTP đồng bộ tới Document Parser hoặc Matcher & Gap Analysis (mọi điều phối phải qua event).

## 3. Input Contract

**Từ API Gateway (sync HTTP):**

```json
POST /internal/workflows
{ "userId": "usr_123", "file": <stream> }
```

**Từ Document Parser Service (async event):**

```json
// cv.parsed
{ "taskId": "task_9f21", "cvId": "cv_5567", "extractedData": { } }

// cv.parse.failed
{ "taskId": "task_9f21", "cvId": "cv_5567", "reason": "LLM_TIMEOUT", "message": "..." }
```

**Từ Matcher & Gap Analysis Service (async event):**

```json
// career.matched
{ "taskId": "task_9f21", "recommendations": [ ], "gaps": [ ] }
```

## 4. Output Contract

**Trả về API Gateway (sync):**

```json
{ "taskId": "task_9f21", "status": "queued" }
```

```json
GET /internal/workflows/{taskId}
{ "taskId": "task_9f21", "status": "done", "completedAt": "..." }
```

**Publish event (async):**

| Event                | Nhận bởi                     |
| ---------------------- | ------------------------------- |
| `cv.parse.requested`    | Document Parser Service           |
| `match.requested`       | Matcher & Gap Analysis Service     |
| `workflow.completed`    | Notification Adapter → Email Service |
| `workflow.failed`       | Notification Adapter → Email Service |

## 5. Data Contract

**Read/Write:**
- `cv_analyses` — sở hữu vòng đời `status`/`task_id` (`queued/processing/done/failed`); các service khác chỉ được **cập nhật phần dữ liệu của mình** (vd Document Parser ghi `extracted_data`) chứ không tự đổi `status` sang `done`/`failed` — Workflow Orchestrator là nơi duy nhất quyết định chuyển trạng thái cuối.

**Không ghi** vào: `cvs` (do Document Parser sở hữu), `career_recommendations`, `skill_gaps` (do Matcher & Gap Analysis sở hữu).

## 6. Communication Contract

| Từ                     | Đến                          | Cách thức          |
| ------------------------ | ------------------------------- | ---------------------- |
| API Gateway               | Workflow Orchestrator             | Sync HTTP (REST)          |
| Workflow Orchestrator      | Document Parser Service            | Async event (RabbitMQ)     |
| Document Parser Service    | Workflow Orchestrator             | Async event (RabbitMQ)     |
| Workflow Orchestrator      | Matcher & Gap Analysis Service      | Async event (RabbitMQ)     |
| Matcher & Gap Analysis      | Workflow Orchestrator             | Async event (RabbitMQ)     |
| Workflow Orchestrator      | Email Service                      | Qua Notification Adapter (async) |

## 7. Architecture Constraints

- Architecture style: **Event-Driven**.
- Stack bắt buộc: Node.js 20 + NestJS + RabbitMQ (`@nestjs/microservices`).
- Mọi giao tiếp với Document Parser và Matcher & Gap Analysis **phải** qua event — không được thêm HTTP call đồng bộ tới 2 service này.
- Mỗi consumer phải kiểm tra idempotency (Redis key theo `taskId + step`) trước khi xử lý.
- Retry tối đa 3 lần với backoff (5s/30s/2m); vượt quá → đẩy DLQ và chuyển `status = failed`.
- Không được thêm business logic (parse/matching) vào Orchestrator — chỉ điều phối và theo dõi trạng thái.
- Thêm event mới (routing key, payload) phải cập nhật bảng Message Topics trong `structure.md` và contract này trước khi merge code.
