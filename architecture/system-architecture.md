# System Architecture — AI CV Career Advisor

## 1. Tổng quan

AI CV Career Advisor là hệ thống phân tích CV và gợi ý nghề nghiệp bằng AI, gồm 5 service nghiệp vụ chính (API Gateway, Workflow Orchestrator, Document Parser, Matcher & Gap Analysis, Advisor Chatbot) cộng với User Service và Email Service hỗ trợ.

Kiến trúc tổng thể: **Service-Based Architecture** — tách theo domain nghiệp vụ, giao tiếp qua REST (ở biên) và event bất đồng bộ (ở lõi xử lý), dùng chung một PostgreSQL (xem ADR-001, database.md). Đây không phải microservices "full-isolated" (mỗi service một DB riêng) — lựa chọn này phù hợp quy mô đồ án, giảm chi phí vận hành mà vẫn giữ ranh giới trách nhiệm rõ ràng giữa các service (mỗi bảng có đúng 1 service "sở hữu ghi", các service khác chỉ đọc — xem `database.md`).

## 2. Sơ đồ tổng thể (Container level)

```
                        ┌──────────────┐
                        │ Web / Mobile │
                        └──────┬───────┘
                               │ REST / WebSocket
                               ▼
                        ┌──────────────┐
                        │ API Gateway  │  (BFF — routing, JWT, envelope)
                        └──┬───┬───┬───┘
             ┌─────────────┘   │   └─────────────┐
             ▼                 ▼                 ▼
      ┌─────────────┐  ┌──────────────────┐  ┌───────────────────┐
      │ User Service│  │ Workflow          │  │ Advisor Chatbot     │
      │             │  │ Orchestrator      │  │ Service              │
      └──────┬──────┘  └───┬───────────┬───┘  └─────────┬───────────┘
             │             │           │                │
             │      (event)│           │(event)         │(sync)
             │             ▼           ▼                ▼
             │     ┌───────────────┐ ┌───────────────────┐  ┌────────────────┐
             │     │ Document      │ │ Matcher & Gap      │  │ AI/LLM Provider │
             │     │ Parser Service│ │ Analysis Service    │  │ (external)      │
             │     └───────┬───────┘ └─────────┬───────────┘  └────────────────┘
             │             │                   │
             │             ▼                   │
             │     ┌───────────────┐            │
             │     │ Object Storage│            │
             │     │ (external)     │            │
             │     └───────────────┘            │
             │                                  │
             └──────────────┬───────────────────┘
                             ▼
                     ┌───────────────┐
                     │  PostgreSQL   │  (dùng chung toàn hệ thống)
                     └───────────────┘

Workflow Orchestrator ──(event: workflow.completed/failed)──▶ Email Service (external)
```

## 3. Danh sách service & kiến trúc nội bộ

| Service                        | Kiến trúc nội bộ | Stack                              | Port | Tài liệu chi tiết |
| -------------------------------- | ------------------- | -------------------------------------- | ---- | -------------------- |
| API Gateway (BFF)                 | Routing layer          | Node.js 20 + NestJS                       | 3000 | `services/api-gateway/` |
| User Service                       | Layered                | (ngoài phạm vi 5 service đang chi tiết hoá) | —    | — |
| Workflow Orchestrator               | Event-Driven            | Node.js 20 + NestJS + RabbitMQ              | 3001 | `services/workflow-orchestrator/` |
| Document Parser Service              | Pipeline                | Python 3.11 + FastAPI + Celery                | 8001 | `services/document-parser/` |
| Matcher & Gap Analysis Service        | Layered                 | Python 3.11 + FastAPI                          | 8002 | `services/matcher-gap/` |
| Advisor Chatbot Service                | Pipeline                 | Python 3.11 + FastAPI (WebSocket)                | 8003 | `services/advisor/` |

## 4. Nguyên tắc thiết kế chính

1. **Đồng bộ ở biên, bất đồng bộ ở lõi:** API Gateway ↔ service phía sau luôn là sync REST/WebSocket; điều phối giữa Workflow Orchestrator ↔ Document Parser ↔ Matcher & Gap luôn qua event (RabbitMQ) — không service nghiệp vụ nào gọi HTTP trực tiếp lẫn nhau (xem `communication.md`).
2. **Một chủ sở hữu ghi cho mỗi bảng:** mỗi bảng trong PostgreSQL chỉ có đúng 1 service được phép ghi; service khác chỉ đọc (xem `database.md`, và mục Data Contract trong từng `contract.md`).
3. **Explainable AI:** Gap Analysis luôn dùng rule-based (so sánh level trực tiếp), không phụ thuộc hoàn toàn vào model AI cho quyết định cuối — đảm bảo kết quả giải thích được (xem ADR-004).
4. **Idempotency & Reliability:** mọi bước trong Workflow Orchestrator đều có idempotency key, retry có backoff, và DLQ khi vượt quá số lần retry.
5. **Không Vector DB cho phiên bản hiện tại:** hệ thống pivot từ Embedding/Vector DB sang BERT + Skill Normalization + Rule-based Scoring (xem ADR-004) — giảm độ phức tạp hạ tầng.

## 5. Liên kết tài liệu

- Chi tiết giao tiếp giữa các service: `communication.md`
- Chi tiết dữ liệu & quyền sở hữu bảng: `database.md`
- Các quyết định kiến trúc quan trọng: `ADR/`
- Chi tiết từng service (product/structure/tech/contract): `services/<tên-service>/`
- Chiến lược kiểm thử: `testing/test-strategy.md`
