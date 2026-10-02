---

# 📙 FILE 3: `02-workflow-orchestrator-structure.md`

```markdown
# Workflow Orchestrator — Structure

> **Service:** Workflow Orchestrator  
> **Pattern:** Event-Driven Orchestration Saga  
> **Components:** 6 (theo C3 diagram)

---

## 1. Kiểu kiến trúc

**Event-Driven Orchestration Saga Pattern** — kết hợp:

| Đặc điểm                   | Chi tiết                                    |
| -------------------------- | ------------------------------------------- |
| **Entry point**            | Sync (API Gateway → Orchestrator)           |
| **Internal orchestration** | Async (qua RabbitMQ)                        |
| **State management**       | State Machine + PostgreSQL                  |
| **Reliability**            | Idempotency (Redis) + Retry + DLQ           |
| **Audit**                  | Log mọi transition vào `workflow_histories` |

**Lý do chọn Orchestration Saga (không dùng Choreography):**

- Workflow nhiều bước, cần track trạng thái tập trung
- Cần retry/compensation logic phức tạp
- Dễ debug: chỉ cần xem log của Orchestrator

---

## 2. Các thành phần bên trong (6 components theo C3)

### 🟦 Component 1: Workflow API

**Vai trò:** Entry point cho API Gateway (start workflow, poll status).

**Files:**

- `controller/WorkflowController.java`
- `controller/AdminWorkflowController.java`
- `service/WorkflowApiService.java`

**Chức năng:**

- Nhận request start workflow, tạo `taskId` (UUID)
- Persist `WorkflowEntity` với state = PENDING
- Trả về ngay (không block) — 202 Accepted
- Cung cấp endpoint poll status

**Giao tiếp:**

- Sync HTTP với API Gateway
- Sync in-process với `StateMachineService`

**Endpoints:**

| Method | Path                                        | Hàm                    |
| ------ | ------------------------------------------- | ---------------------- |
| POST   | `/internal/workflows`                       | `createWorkflow()`     |
| GET    | `/internal/workflows/{taskId}`              | `getWorkflowStatus()`  |
| GET    | `/api/workflows`                            | `listMyWorkflows()`    |
| GET    | `/api/workflows/{taskId}/history`           | `getWorkflowHistory()` |
| POST   | `/api/admin/workflows/{taskId}/cancel`      | `adminCancel()`        |
| POST   | `/api/admin/workflows/{taskId}/force-retry` | `adminForceRetry()`    |

---

### 🟦 Component 2: State Machine Engine

**Vai trò:** "Não bộ" — quyết định transitions dựa trên events.

**Files:**

- `config/StateMachineConfig.java`
- `service/StateMachineService.java`
- `statemachine/WorkflowStateMachine.java`
- `statemachine/StateMachineAction.java`
- `statemachine/StateMachineGuard.java`
- `statemachine/StateMachineListener.java`

**Chức năng:**

- Định nghĩa 8 states: `PENDING, PARSING, MATCHING, ANALYZING_GAP, COMPLETED, FAILED, RETRYING, CANCELLED`
- Định nghĩa 9 events: `START, PARSE_SUCCESS, PARSE_FAILED, MATCH_SUCCESS, MATCH_FAILED, GAP_SUCCESS, GAP_FAILED, RETRY, CANCEL`
- Xử lý transition dựa trên event
- Trigger action khi transition (log, dispatch task)
- Guard: kiểm tra điều kiện trước khi transition (VD: retry_count < 3)

**State Transitions:**

| From          | Event         | To            | Action                 |
| ------------- | ------------- | ------------- | ---------------------- |
| PENDING       | START         | PARSING       | Dispatch parse task    |
| PARSING       | PARSE_SUCCESS | MATCHING      | Dispatch matching task |
| PARSING       | PARSE_FAILED  | RETRYING      | Handle retry           |
| MATCHING      | MATCH_SUCCESS | ANALYZING_GAP | Dispatch gap analysis  |
| MATCHING      | MATCH_FAILED  | RETRYING      | Handle retry           |
| ANALYZING_GAP | GAP_SUCCESS   | COMPLETED     | Notify user            |
| ANALYZING_GAP | GAP_FAILED    | RETRYING      | Handle retry           |
| RETRYING      | RETRY         | PARSING       | Re-dispatch parse      |
| RETRYING      | CANCEL        | FAILED        | Compensate             |
| ANY           | CANCEL        | CANCELLED     | Stop workflow          |

**Giao tiếp:** Sync in-process với `TaskDispatcherService`, `WorkflowStateService`.

---

### 🟦 Component 3: Task Dispatcher

**Vai trò:** Publish command event cho các Worker service.

**Files:**

- `service/TaskDispatcherService.java`
- `messaging/MessageProducer.java`
- `messaging/QueueNames.java`
- `messaging/MessageMapper.java`

**Chức năng:**

- Publish `cv.parse.requested` khi state = PENDING
- Publish `match.requested` khi state = MATCHING
- Publish `workflow.completed` / `workflow.failed` khi kết thúc
- Đảm bảo message có đủ metadata: `taskId`, `correlationId`, `timestamp`

**Methods:**

| Method                                              | Mô tả                               |
| --------------------------------------------------- | ----------------------------------- |
| `dispatchParseTask(taskId, cvId)`                   | Publish `cv.parse.requested`        |
| `dispatchMatchingTask(taskId, cvId, extractedData)` | Publish `match.requested`           |
| `dispatchNextTask(taskId)`                          | Dựa trên state hiện tại để dispatch |
| `publishCompleted(taskId, userId, result)`          | Publish `workflow.completed`        |
| `publishFailed(taskId, userId, error)`              | Publish `workflow.failed`           |

**Giao tiếp:** Async Publish vào RabbitMQ.

---

### 🟦 Component 4: Event Listener

**Vai trò:** Consume kết quả từ Worker, cập nhật state, dispatch bước tiếp.

**Files:**

- `listener/ParseEventListener.java`
- `listener/MatchingEventListener.java`
- `listener/DeadLetterListener.java`
- `messaging/MessageConsumer.java`
- `service/IdempotencyService.java`

**Chức năng:**

- Lắng nghe `cv.parsed`, `cv.parse.failed`
- Lắng nghe `career.matched`, `career.match.failed`
- Lắng nghe DLQ để alert admin
- **Idempotency check** trước khi xử lý
- Gọi `StateMachineService.handleEvent()` để transition
- Gọi `TaskDispatcherService` để dispatch bước tiếp

**Methods:**

| Method                  | Queue                 | Mô tả                |
| ----------------------- | --------------------- | -------------------- |
| `onParseCompleted()`    | `cv.parsed`           | Handle parse success |
| `onParseFailed()`       | `cv.parse.failed`     | Handle parse failure |
| `onMatchingCompleted()` | `career.matched`      | Handle match success |
| `onMatchingFailed()`    | `career.match.failed` | Handle match failure |
| `onDlqMessage()`        | `dlq.workflow`        | Alert admin          |

**Giao tiếp:** Async Consume từ RabbitMQ.

---

### 🟦 Component 5: Workflow State Repository

**Vai trò:** Lưu trữ trạng thái workflow + audit log.

**Files:**

- `repository/WorkflowRepository.java`
- `repository/WorkflowHistoryRepository.java`
- `repository/WorkflowRetryRepository.java`
- `repository/NotificationRepository.java`
- `service/WorkflowStateService.java`
- `entity/WorkflowEntity.java`
- `entity/WorkflowHistoryEntity.java`
- `entity/WorkflowRetryEntity.java`
- `entity/NotificationEntity.java`

**Chức năng:**

- Đọc/ghi `workflows.current_state`, `status`, `retry_count`
- Ghi audit log vào `workflow_histories` (dùng trigger DB)
- Ghi retry log vào `workflow_retries`
- Query workflow theo user/status

**Bảng DB:**

| Table                | Owner        | Purpose            |
| -------------------- | ------------ | ------------------ |
| `workflows`          | Orchestrator | Main state         |
| `workflow_histories` | Orchestrator | Audit log          |
| `workflow_retries`   | Orchestrator | Retry log          |
| `notifications`      | Orchestrator | User notifications |

**Giao tiếp:** Sync với PostgreSQL qua JPA.

---

### 🟦 Component 6: Retry Handler

**Vai trò:** Xử lý lỗi, retry với backoff, compensate khi cần.

**Files:**

- `service/RetryHandlerService.java`
- `service/WorkflowRetryService.java`
- `service/RetryScheduler.java`

**Chức năng:**

- Đếm số lần retry (max 3)
- Tính backoff: 5s → 30s → 2m (exponential)
- Schedule retry sau delay (dùng `TaskScheduler`)
- Compensate (rollback) nếu vượt max
- Đẩy message vào DLQ

**Methods:**

| Method                                   | Mô tả                    |
| ---------------------------------------- | ------------------------ |
| `handleFailure(taskId, reason, message)` | Entry point khi có lỗi   |
| `shouldRetry(taskId)`                    | Check retry_count < 3    |
| `scheduleRetry(taskId, delayMs)`         | Schedule retry sau delay |
| `compensate(taskId)`                     | Rollback, set FAILED     |
| `calculateBackoff(attempt)`              | Tính delay theo attempt  |

**Backoff Formula:**

**Giao tiếp:** Sync in-process + ghi DB + đẩy DLQ.

---

## 3. Luồng dữ liệu nội bộ

---

## 4. Giao tiếp với service khác

| Từ                   | Đến                  | Cách thức      | Sync/Async |
| -------------------- | -------------------- | -------------- | ---------- |
| API Gateway          | Orchestrator         | HTTP REST      | Sync       |
| Orchestrator         | Document Parser      | RabbitMQ event | Async      |
| Document Parser      | Orchestrator         | RabbitMQ event | Async      |
| Orchestrator         | Matcher Service      | RabbitMQ event | Async      |
| Matcher Service      | Orchestrator         | RabbitMQ event | Async      |
| Orchestrator         | Notification Adapter | RabbitMQ event | Async      |
| Notification Adapter | Email Service        | HTTP/SMTP      | Async      |
| Orchestrator         | PostgreSQL           | JDBC           | Sync       |
| Orchestrator         | Redis                | RESP           | Sync       |

---

## 5. Data Layer

### 5.1. Bảng Orchestrator SỞ HỮU

| Table                | Columns chính                                                                                              | Purpose            |
| -------------------- | ---------------------------------------------------------------------------------------------------------- | ------------------ |
| `workflows`          | `id, user_id, cv_id, current_state, status, retry_count, last_error, started_at, completed_at, updated_at` | Main state         |
| `workflow_histories` | `id, workflow_id, from_state, to_state, event, triggered_by, error_message, created_at`                    | Audit log          |
| `workflow_retries`   | `id, workflow_id, attempt_number, failed_step, error_message, next_retry_at, created_at`                   | Retry log          |
| `notifications`      | `id, user_id, workflow_id, type, title, content, is_read, created_at`                                      | User notifications |

### 5.2. Bảng Orchestrator ĐỌC/GHI MỘT PHẦN

| Table         | Cột được ghi        |
| ------------- | ------------------- |
| `cv_analyses` | `status`, `task_id` |

### 5.3. Bảng Orchestrator CHỈ ĐỌC

| Table   | Mục đích                    |
| ------- | --------------------------- |
| `cvs`   | Lấy thông tin CV để forward |
| `users` | Lấy email cho notification  |

---

## 6. RabbitMQ Topology

### 6.1. Queues

| Queue                 | Type    | Publisher       | Consumer             | DLQ |
| --------------------- | ------- | --------------- | -------------------- | --- |
| `cv.parse.requested`  | Command | Orchestrator    | Document Parser      | No  |
| `cv.parsed`           | Event   | Document Parser | Orchestrator         | No  |
| `cv.parse.failed`     | Event   | Document Parser | Orchestrator         | Yes |
| `match.requested`     | Command | Orchestrator    | Matcher Service      | No  |
| `career.matched`      | Event   | Matcher Service | Orchestrator         | No  |
| `career.match.failed` | Event   | Matcher Service | Orchestrator         | Yes |
| `workflow.completed`  | Event   | Orchestrator    | Notification Adapter | No  |
| `workflow.failed`     | Event   | Orchestrator    | Notification Adapter | No  |
| `dlq.workflow`        | DLQ     | Any             | Admin alert          | -   |

### 6.2. Exchange

| Exchange            | Type   | Routing Key Pattern                         |
| ------------------- | ------ | ------------------------------------------- |
| `workflow.exchange` | Direct | `cv.*`, `match.*`, `career.*`, `workflow.*` |
| `dlx.exchange`      | Direct | `dlq.*`                                     |

### 6.3. Retry Policy

| Config       | Value              |
| ------------ | ------------------ |
| Max attempts | 3                  |
| Backoff      | 5s → 30s → 2m      |
| DLQ          | Sau 3 lần vẫn fail |

---

## 7. Idempotency Strategy

**Key Schema:**

**Steps:**

- `parse` — khi nhận `cv.parsed` / `cv.parse.failed`
- `match` — khi nhận `career.matched` / `career.match.failed`

**Logic:**

**Failure handling:**

- Nếu Redis down → fallback dùng bảng `idempotency_keys` trong PostgreSQL

---

## 8. Observability

### 8.1. Logging

**Format:**

**Levels:**

- `INFO` — State transitions, dispatch, complete
- `WARN` — Retry, idempotency skip, DLQ
- `ERROR` — Failure, exception, DLQ

### 8.2. Metrics (Micrometer + Prometheus)

| Metric                            | Type      | Mô tả                    |
| --------------------------------- | --------- | ------------------------ |
| `workflow.started.count`          | Counter   | Số workflow bắt đầu      |
| `workflow.completed.count`        | Counter   | Số workflow hoàn thành   |
| `workflow.failed.count`           | Counter   | Số workflow thất bại     |
| `workflow.retry.count`            | Counter   | Số lần retry             |
| `workflow.duration.seconds`       | Histogram | Thời gian xử lý          |
| `workflow.dlq.count`              | Counter   | Số message vào DLQ       |
| `workflow.idempotency.skip.count` | Counter   | Số lần skip do duplicate |

### 8.3. Health Checks

- `/actuator/health` — Overall
- `/actuator/health/db` — PostgreSQL
- `/actuator/health/rabbit` — RabbitMQ
- `/actuator/health/redis` — Redis

### 8.4. Tracing

- Correlation ID = `taskId`
- Propagate qua RabbitMQ headers: `x-correlation-id`
- Optional: Spring Cloud Sleuth / OpenTelemetry

---

## 9. Package Structure

**Tổng:** 50 files
