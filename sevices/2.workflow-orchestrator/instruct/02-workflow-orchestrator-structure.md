# Workflow Orchestrator — Structure

## Kiểu kiến trúc
**Event-Driven**, xoay quanh một Event Bus/Queue nội bộ, có cơ chế Retry & Idempotency + Dead Letter Queue (DLQ), và một Workflow State Machine theo dõi `correlationId + status`.

## Các thành phần bên trong
- **Job / Command Handlers:** nhận lệnh "start workflow" từ API Gateway (sync request).
- **Retry & Idempotency (+ DLQ):** đảm bảo lệnh được xử lý đúng một lần (idempotent execution); lệnh lỗi lặp lại quá số lần cho phép sẽ rơi vào DLQ.
- **Event Bus / Queue:** trung tâm trung chuyển command/event giữa các thành phần nội bộ.
- **API / Event Consumer:** đọc command/event từ Queue, phân phối tới Workflow State Machine.
- **Workflow State Machine (correlationId + status):** lõi điều phối — biết task đang ở bước nào (`parse command` → `match command` → `completed/failed`), lưu lại state vào **Workflow State Store**.
- **Notification Adapter:** khi state = completed/failed, gửi thông báo cho **Email Service** (external dependency).

## Luồng dữ liệu nội bộ
```
API Gateway --dispatch/start workflow--> Job/Command Handlers
Job/Command Handlers --idempotent execution--> Retry & Idempotency (DLQ nếu lỗi)
   --commands/events--> Event Bus/Queue --consume--> API/Event Consumer
API/Event Consumer --command--> Workflow State Machine
Workflow State Machine --parse command--> Document Parser Service   (external, sync/async event)
Workflow State Machine --match command--> Matcher & Gap Service      (external)
Document Parser Service / Matcher & Gap --result event--> Event Bus/Queue --> Workflow State Machine
Workflow State Machine --save state--> Workflow State Store
Workflow State Machine --completed/failed--> Notification Adapter --send notification--> Email Service
```

## Giao tiếp với service khác
- API Gateway → Orchestrator: **sync request** (start workflow, trả `task_id` ngay).
- Orchestrator ↔ Document Parser Service: **async event** (parse command / result event).
- Orchestrator ↔ Matcher & Gap Service: **async event** (match command / result event).
- Orchestrator → Email Service: **external dependency**, gửi qua Notification Adapter.

## Dữ liệu liên quan (data.sql)
- `cvs` (file vừa upload, `uploaded_at`)
- `cv_analyses` (`task_id`, `status`: queued/processing/done/failed — chính là trạng thái Workflow State Machine theo dõi)
