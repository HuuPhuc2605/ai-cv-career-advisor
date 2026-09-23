# ADR-003: Dùng RabbitMQ làm Message Broker cho Workflow Orchestrator

**Status:** Accepted
**Date:** 2026-09

## Context

Workflow Orchestrator cần điều phối Document Parser Service và Matcher & Gap Analysis Service theo kiểu **fire-and-wait-for-result** bất đồng bộ: gửi lệnh, không chặn chờ đồng bộ (vì Document Parser có thể mất hàng chục giây do gọi LLM), rồi nhận lại kết quả khi xong. Cần một message broker hỗ trợ: publish/subscribe theo routing key, retry, dead-letter queue (DLQ), và đơn giản để vận hành trong phạm vi đồ án.

## Decision

Chọn **RabbitMQ** làm message broker, với:
- 1 exchange dạng `topic`: `workflow-exchange`.
- Routing key theo quy ước `<domain>.<action>` / `<domain>.<action>.failed` (xem `communication.md`).
- Mỗi consumer queue có cấu hình dead-letter exchange trỏ về `workflow.dlq`.

**Lý do không chọn Kafka:** Kafka phù hợp hơn cho throughput cực lớn và event streaming/replay dài hạn — vượt quá nhu cầu của đồ án (số lượng CV xử lý không lớn, không cần replay log). RabbitMQ đơn giản hơn để cấu hình routing theo kiểu command/event 1-1 giữa các service, và có sẵn hỗ trợ DLQ, priority queue dễ dùng.

## Consequences

**Tích cực:**
- Tách rời được thời gian xử lý của Document Parser/Matcher & Gap khỏi vòng đời request ban đầu từ API Gateway.
- Retry + DLQ có sẵn giúp Workflow Orchestrator xử lý lỗi tạm thời (vd LLM timeout) một cách nhất quán.

**Đánh đổi:**
- Thêm một thành phần hạ tầng cần vận hành (RabbitMQ container, monitoring queue/DLQ).
- Debug luồng bất đồng bộ khó hơn luồng đồng bộ — cần dựa vào `taskId` xuyên suốt log để trace (xem `communication.md` mục 6).
