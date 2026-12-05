# ADR-004: Chuyển từ Embedding/Vector DB sang BERT + Rule-based Matching

**Status:** Accepted (thay thế quyết định ban đầu)
**Date:** 2026-09

## Context

Thiết kế ban đầu của Matcher & Gap Analysis Service dùng: Document Parser sinh **embedding vector** cho toàn bộ CV → lưu vào `cv_analyses.embedding` (cột kiểu `vector`, cần extension `pgvector`) → Matcher & Gap Analysis tính **cosine similarity** giữa embedding CV và embedding career để ra điểm phù hợp (semantic similarity 60%) kết hợp exact skill match (40%).

Cách tiếp cận này có nhược điểm cho quy mô đồ án:
- Cần thêm hạ tầng Vector DB/pgvector, tăng độ phức tạp triển khai.
- So khớp embedding **toàn văn bản CV** với embedding career khó giải thích ("tại sao điểm là 0.87?") — không phù hợp với mục tiêu Gap Analysis "explainable" đã đặt ra ban đầu.
- Khó viết test case cụ thể kiểu "ReactJS phải được coi là khớp với React" khi so sánh ở mức toàn văn bản.

## Decision

Chuyển sang:
1. **Skill Normalization** (Document Parser Service): chuẩn hoá tên skill ngay khi trích xuất (alias, loại trùng, map về skill chuẩn trong bảng `skills`).
2. **BERT-based Semantic Matching** (Matcher & Gap Analysis Service): chỉ chạy BERT ở **mức từng cặp skill** (không phải toàn văn bản CV), và **chỉ cho các skill không có exact match**, để tìm skill gần nghĩa (vd "Frontend Development" gần nghĩa với "React").
3. **Rule-based Scoring**: kết hợp exact match + semantic match bằng công thức trọng số tường minh (`WEIGHT_EXACT`, `WEIGHT_SEMANTIC` — xem `services/matcher-gap/tech.md`), thay vì suy ra điểm trực tiếp từ cosine similarity toàn CV.
4. Loại bỏ cột `embedding` khỏi `cv_analyses`, không dùng Vector DB/pgvector cho phiên bản đồ án hiện tại (xem `database.md`).

## Consequences

**Tích cực:**
- Giảm hạ tầng cần vận hành (không cần pgvector/Vector DB).
- Kết quả matching dễ giải thích hơn: có thể chỉ ra chính xác skill nào match exact, skill nào match semantic (và điểm semantic tương ứng), skill nào là gap.
- Dễ viết test case cụ thể ở mức skill (vd `"ReactJS" ↔ "React"`, `"SpringBoot" ↔ "Spring Boot"`).

**Đánh đổi / rủi ro cần theo dõi:**
- Chi phí tính toán: BERT chạy cho từng cặp skill chưa exact-match có thể chậm hơn nếu số lượng skill/career lớn — đã giảm thiểu bằng cách chỉ chạy cho phần chưa match (xem `BERTSemanticMatcher.match_unmatched`).
- **Chưa chốt** model BERT cụ thể và trọng số scoring cuối cùng — cần thử nghiệm với dữ liệu thật trước khi đưa vào báo cáo chính thức (xem ghi chú cảnh báo trong `services/matcher-gap/tech.md`).
- Nhóm quyết định **giữ lại** prototype embedding/vector cũ làm baseline, để có thể so sánh "Embedding approach vs BERT-based approach" trong phần AI Evaluation của đồ án nếu cần.
