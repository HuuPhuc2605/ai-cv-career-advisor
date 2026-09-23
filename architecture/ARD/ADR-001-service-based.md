# ADR-001: Sử dụng kiến trúc Service-Based thay vì Monolith

**Status:** Accepted
**Date:** 2026-09

## Context

Hệ thống AI CV Career Advisor có nhiều luồng xử lý khác biệt rõ về tính chất: xác thực/routing (nhẹ, đồng bộ), xử lý CV (nặng CPU/IO, gọi AI, chạy lâu), matching/gap analysis (tính toán, có thể cần recompute hàng loạt), chat AI (cần real-time/streaming). Nếu gom chung vào một monolith, các luồng nặng (parse CV, gọi LLM) sẽ ảnh hưởng tới độ trễ của các luồng nhẹ (login, routing), và khó scale độc lập từng phần.

## Decision

Tách hệ thống thành các **service theo domain nghiệp vụ**: API Gateway (BFF), User Service, Workflow Orchestrator, Document Parser Service, Matcher & Gap Analysis Service, Advisor Chatbot Service. Mỗi service có ranh giới trách nhiệm rõ ràng (xem `contract.md` của từng service), nhưng **dùng chung một PostgreSQL** thay vì tách DB hoàn toàn theo kiểu microservices "database-per-service" — vì quy mô đồ án chưa cần độ cô lập đó, và việc dùng chung DB giúp đơn giản hoá truy vấn liên bảng (vd Advisor Chatbot cần join dữ liệu từ nhiều domain).

## Consequences

**Tích cực:**
- Mỗi service có thể chọn stack phù hợp với đặc thù xử lý (Node.js cho routing/orchestration nhẹ, Python cho xử lý AI/NLP nặng).
- Scale độc lập: Document Parser (nặng CPU/IO) có thể scale nhiều instance mà không ảnh hưởng API Gateway.
- Dễ phân công công việc theo service cho từng thành viên nhóm.

**Đánh đổi:**
- Dùng chung 1 PostgreSQL nghĩa là ranh giới dữ liệu chỉ được đảm bảo ở mức **logic** (quy ước owner/consumer trong `database.md`), không được DB engine ép buộc như kiến trúc database-per-service — cần kỷ luật code review để không service nào ghi sai bảng.
- Cần thêm lớp điều phối (Workflow Orchestrator) để quản lý luồng bất đồng bộ giữa các service — độ phức tạp vận hành cao hơn monolith.
