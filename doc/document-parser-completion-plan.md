# Kế hoạch hoàn thiện Service 4

Phạm vi được người dùng xác nhận ngày 2026-10-07: pipeline C3, CV/JD Việt–Anh, độ tin cậy, quyền dữ liệu và rules/AGENTS. Lượt này hoàn tất tài liệu; các checkbox runtime dưới đây chưa triển khai.

Cập nhật sau yêu cầu code: đã triển khai runtime CV tương thích Workflow, job/outbox/lease/retry, extraction/evidence, file security, API auth/revision/deletion và readiness. [Chi tiết và phần còn mở](services/4.document_parser-service/docs/runtime-implementation.md). Checkbox giữ tiêu chí nghiệm thu toàn scope: chưa đánh dấu hoàn tất khi DB/E2E hoặc phần phối hợp JD/xác nhận/Gateway/Matcher chưa đạt.

Persistence mới đã xác nhận/triển khai: Supabase PostgREST/RPC cùng project Service 2/3; [setup](services/4.document_parser-service/docs/supabase-setup.md), migration 001+002 chưa áp dụng cloud. Data API metadata đã truy cập được; bảng parser_* chưa có, RPC health 404/PGRST202. 48 tests Parser local đạt; không còn cần DATABASE_URL cho runtime. Việc 2 bao gồm review/ap dụng RPC và kiểm chứng transaction thật, không đánh dấu hoàn tất chỉ bằng mock.

Thiết kế: [Parser](services/4.document_parser-service/architecture/04-document-parser-design.md). Hiện trạng: [audit](services/4.document_parser-service/architecture/04-document-parser-audit.md). Kiểm chứng: [testcases](services/4.document_parser-service/docs/runtime-verification.md).

## Công việc theo thứ tự

- [x] **Tài liệu nền:** tạo thiết kế, decision log, AGENTS, rule, testcase; đồng bộ README, contract và context → kiểm tra link, trạng thái hiện tại/mục tiêu, không nhận nhầm runtime đã hoàn tất.
- [ ] **1 — Hợp đồng tích hợp (P0):** sửa `app/core/config.py`, `.env.example`, consumer/publisher theo DIRECT `document_parsing`; cập nhật event schema và DTO/listener/outbox Workflow cho eventId, userId, version, attempt → chạy ca V01/V02/V11/V12; không còn conflict exchange hoặc nhận kết quả attempt cũ.
- [ ] **2 — Persistence (P0, sau 1):** kiểm tra schema thực tế; mở rộng models/ports/repositories và chuẩn bị migration cho owner, revision, parse job/inbox/outbox/tombstone, unique key → V06/V08/V09/V10/V17; result+outbox atomic, một kết quả mỗi job, cache không xuyên owner. Không áp dụng cloud trong bước chuẩn bị.
- [ ] **3 — File Handler (P0, sau 2):** sửa storage/validator cho object reference thống nhất, nguồn được phép, giới hạn streaming/signature/ZIP, checksum; kiểm tra owner trước tải → V03/V04/V05/V16; chặn tệp/nguồn sai và tải lại được object đã lưu.
- [ ] **4 — Coordinator và Publisher (P0, sau 2–3):** sửa consumer/worker/pipeline; durable dispatch, lease, late ACK, retry hữu hạn, terminal failure, outbox publish confirm → V07–V12/V18; worker chết hoặc broker ngắt vẫn phục hồi, message sai không lặp vô hạn.
- [ ] **5 — Extraction/Normalization (P1, sau 3–4):** mở rộng schemas, text_extractor, llm_client/provider, normalizers cho CV/JD, DOCX bảng, sourceId/location, language, unknown skills → V13/V14/V15/V19; JSON có dẫn chứng hợp lệ, không mất kỹ năng ngoài catalog.
- [ ] **6 — API và phiên bản (P1, sau 1–2–5):** sửa internal_router, thêm API tài liệu qua Gateway với JWT/ownership, hiệu chỉnh/xác nhận bất biến; retry qua Workflow → V16/V20/V21; input sửa tạo revision mới, chưa xác nhận không matching. Phối hợp Gateway/Workflow/Matcher/frontend, không tự đổi riêng Parser.
- [ ] **7 — Xóa và vận hành (P1, sau 2–4–6):** thêm consumer xóa và phục hồi cleanup; readiness cho DB/broker/consumer/worker/outbox, log không PII, cấu hình API/worker/outbox riêng → V17/V18/V22; ACK xóa chỉ sau cleanup, job muộn không tái tạo dữ liệu.
- [ ] **8 — Verification cuối (sau 1–7):** chạy pytest, integration PostgreSQL/RabbitMQ/storage dev, E2E hai mode với bốn cặp ngôn ngữ; đo 10 phiên đồng thời → ghi PASS/FAIL/BLOCKED/NOT_RUN và evidence vào testcase; đo mục tiêu dưới 60 giây, không tự tuyên bố đạt.

Đường găng: 1 → 2 → 3 → 4 → 5 → 6 → 7 → 8. Mỗi mục là một gói thay đổi; tách commit nhỏ theo file/ca kiểm chứng khi thực thi. Có thể chuẩn bị fixtures/testcases khi dependency runtime chưa sẵn sàng.

Hoàn tất khi: năm component C3 hoạt động; CV/JD có owner/revision/dẫn chứng; không mất terminal result sau crash; bảo vệ API/xóa; Workflow chờ xác nhận trước matching; toàn bộ ca bắt buộc có evidence. Test mock đạt hoặc health 200 riêng lẻ không đủ.
