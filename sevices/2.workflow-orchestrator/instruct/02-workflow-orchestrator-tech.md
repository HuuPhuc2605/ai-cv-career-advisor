# Workflow Orchestrator — Tech

## Giao tiếp & convention
- Nhận lệnh start workflow từ API Gateway qua REST JSON (sync), `task_id` dạng UUID trả về ngay lập tức.
- Nội bộ giao tiếp bằng **command/event bất đồng bộ** qua Event Bus/Queue — không dùng REST đồng bộ giữa Orchestrator và Document Parser/Matcher & Gap để tránh block.
- Trạng thái, timestamp theo ISO 8601, đồng bộ với response convention chung của hệ thống.

## Đề xuất công nghệ
- **Message Broker (Event Bus/Queue):** RabbitMQ hoặc Kafka — cần hỗ trợ DLQ và consumer group để scale worker xử lý event.
- **Idempotency:** lưu key idempotent (vd theo `task_id` + step) trong Redis hoặc bảng riêng trong PostgreSQL để tránh xử lý trùng khi retry.
- **Workflow State Store:** bảng trạng thái trong PostgreSQL (map với `cv_analyses.status`, `task_id`) hoặc dùng state-machine engine chuyên dụng (Temporal.io / AWS Step Functions style) nếu cần orchestration phức tạp hơn về sau.
- **Notification:** gọi Email Service qua REST/SMTP adapter, có retry riêng cho notification (không chặn workflow chính nếu gửi mail lỗi).
- **Observability:** log theo `correlationId` xuyên suốt toàn bộ vòng đời task để debug các luồng bất đồng bộ nhiều bước.
