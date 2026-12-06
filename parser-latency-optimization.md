# Tối ưu CV → JSON

Ngày 2026-10-12. Người dùng đã duyệt thiết kế và cho phép triển khai. Thiết kế/kết quả chi tiết: [báo cáo Parser](services/4.document_parser-service/docs/latency-optimization.md).

Mục tiêu: upload → JSON CV PDF/DOCX 1–2 trang p50 ≤10 giây, p95 ≤15 giây; đo riêng một phiên và 10 phiên. Giữ Việt/Anh, public JSON, dẫn chứng, owner/revision, retry hữu hạn và result+outbox atomic. Không OCR. Đây là mục tiêu chưa chứng minh đạt E2E.

## Công việc

- [x] Đo stage timing và thời điểm UI nhận JSON → có duration theo task/attempt và User Timing chỉ ở bộ nhớ.
- [x] Giữ token usage/finishReason → kiểm thử MAX_TOKENS không thành success, không lộ thought text.
- [x] Chuẩn bị RPC skill lookup theo lô và adapter → kiểm thử aliases/unknown/dedup; fallback chỉ khi RPC mới thiếu 404/PGRST202.
- [x] Thêm optional thinking budget → kiểm thử payload budget 0; mặc định giữ provider behavior.
- [x] Tách schema LLM citation ID → kiểm thử nguồn/quote/JD/public JSON, không lộ reference nội bộ.
- [x] So sánh prompt cũ/gọn trên Gemini với dữ liệu giả lập → lưu token/time/failure; ghi rõ quota 429 và hạn chế mẫu.
- [x] Đồng bộ contract, README, context/design → có rollout flags/migration và nhật ký quyết định.
- [ ] Cache nội dung nếu có tỷ lệ parse lại đáng kể → chưa có số liệu, hoãn đúng điều kiện đã duyệt.
- [ ] Kiểm chứng cuối/rollout: local 89 tests Parser, frontend build và 2 browser tests PASS; SQL parse PASS. Cloud migration 005 chưa áp dụng, probe RPC 404; SLO E2E chưa đo.

## Nhật ký quyết định

Chọn tối ưu pipeline hiện tại thay parser quy tắc/đổi model để giới hạn chi phí đánh giá và xử lý lookup tuần tự. Compact citations và batch lookup bật mặc định; giữ khả năng rollback. Batch thiếu RPC mới dùng đường cũ, ghi warning và capability TTL60s. Không cache dữ liệu CV/catalog theo TTL này. Giữ thinking mặc định vì model thực tế là Flash-Lite và chưa có bằng chứng lợi ích đủ mạnh để đổi default.

DOCX giả lập: input giảm khoảng 73%; không suy tương đương cải thiện latency. Component concurrent/PDF có 429, không coi lỗi nhanh là tăng tốc. Chưa áp dụng migration, sửa .env thật hoặc restart dịch vụ người dùng. Cache nội dung vẫn có điều kiện, không nằm trong rollout ban đầu.
