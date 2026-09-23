# ADR-002: Dùng kiến trúc Pipeline cho Document Parser & Advisor Chatbot

**Status:** Accepted
**Date:** 2026-09

## Context

Document Parser Service và Advisor Chatbot Service đều có đặc điểm chung: dữ liệu đi qua một **chuỗi bước xử lý tuần tự, mỗi bước biến đổi output của bước trước** (Document Parser: validate → extract → normalize → LLM → skill normalize; Advisor Chatbot: lưu tin nhắn → build context → build prompt → gọi LLM → guardrails → lưu phản hồi). Cả hai không cần điều phối nhiều nhánh song song phức tạp như Workflow Orchestrator, cũng không thuần là CRUD nhiều lớp như User Service.

## Decision

Áp dụng **kiến trúc Pipeline** cho Document Parser Service và Advisor Chatbot Service: mỗi bước là một thành phần độc lập, nhận input từ bước trước, trả output cho bước sau, dễ test riêng lẻ (unit test từng bước) và dễ thay thế một bước (vd đổi LLM Provider) mà không ảnh hưởng các bước khác.

Ngược lại, Matcher & Gap Analysis Service dùng **kiến trúc Layered** (API → Application Service → Builder/Engine → Repository) vì có nhiều thành phần cần phối hợp qua lại (Candidate Builder + Job Requirement Builder cùng nuôi Matching Engine) hơn là một chuỗi tuyến tính thuần tuý.

## Consequences

**Tích cực:**
- Mỗi bước trong pipeline test được độc lập (vd test riêng `SkillNormalizer` mà không cần chạy toàn bộ pipeline).
- Dễ thêm/bớt bước (vd thêm bước OCR cho CV dạng ảnh vào Document Parser) mà không phải sửa toàn bộ luồng.

**Đánh đổi:**
- Nếu một bước giữa chừng lỗi, cần cơ chế rõ ràng để dừng đúng chỗ và trả lỗi có ý nghĩa (đã xử lý bằng các `reason` code cố định — xem `communication.md` mục 5).
- Pipeline tuyến tính không phù hợp nếu sau này cần xử lý song song nhiều bước (khi đó cần cân nhắc chuyển một phần sang fork/join).
