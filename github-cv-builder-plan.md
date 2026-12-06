# Kế hoạch GitHub → CV → PDF

2026-10-20. Phạm vi/service, dữ liệu, duyệt phiên bản và xuất PDF đã được duyệt tại
[thiết kế](architecture/cv-builder-design.md). Còn hoàn thiện hợp đồng kỹ thuật,
stack/renderer và tiêu chí nghiệm thu. Đây là kế hoạch tài liệu, chưa triển khai.

Mục tiêu: thêm `services/7.cv-builder-service/`, hỗ trợ bổ sung CV sẵn có hoặc tạo
CV từ repo và thông tin tự khai, người dùng duyệt trước xuất PDF Việt–Anh.

| Bước | Công việc và vị trí | Phụ thuộc / điều kiện hoàn tất |
| --- | --- | --- |
| 1 | Hoàn thiện hợp đồng service 6/7, Parser, Workflow, Gateway và review quyền/xóa trên thiết kế nghiệp vụ đã duyệt | Trước code; hợp đồng xác định owner, snapshot, consent, error, idempotency, purge và repo-only; không xin duyệt lại dữ liệu/phiên bản/PDF |
| 2 | Thử nghiệm renderer trong container bằng CV giả lập, chọn stack/engine và ghi ADR | Sau 1; A4, tiếng Việt, text chọn được, nhiều trang, chặn tài nguyên mạng; ghi chi phí/phụ thuộc |
| 3 | Thêm collection repo-only và API evidence snapshot tại `services/6.advisor_chatbot-service/app/github_api.py`, `github_worker.py`, migration mới; giữ luồng cũ | Sau 1; không cần CV, có SHA/coverage/owner, không trả code/token; test cả hai loại job |
| 4 | Khởi tạo service 7 API/worker, config, Docker, Supabase RPC/bảng riêng và draft/revision/job | Sau 1–2; health/ready, JWT/owner/status, expectedRevision, claim/lease/tombstone đạt; SQL review trước áp |
| 5 | Thêm đối chiếu alias/song ngữ, evidence review và biểu mẫu hồ sơ vào Builder | Sau 3–4; ba nhãn với CV, not_applicable khi không CV; dependency/role không được nâng thành xác minh |
| 6 | Thêm preview/hash/consent, sinh CV JSON, sửa từng mục và approve revision trong Builder | Sau 5; chỉ dùng dữ kiện đã duyệt, giữ mục CV cũ; thay input vô hiệu duyệt và kết quả muộn |
| 7 | Thêm PDF worker/storage/download và tích hợp xóa/purge dẫn xuất với Advisor/Workflow | Sau 6; đúng revision approved/template, private object, retry không trùng, xóa không bị job tái tạo |
| 8 | Thêm `frontend/src/features/cv-builder/`, Gateway allowlist và Compose/launcher/runbook; đồng bộ frontend AGENTS/design cho nhánh không CV | Sau 5–7; hai luồng đi hết preview/duyệt/tải thật; có loading/retry, mobile và tokens Stitch |
| 9 | Nghiệm thu cuối: backend/PostgreSQL, browser, PDF, cloud E2E và đo tải; cập nhật báo cáo/tài liệu | Sau 8; chứng minh hai luồng, owner/revocation/purge/race, PDF Việt–Anh; công bố p50/p95/lỗi, tách mock khỏi live |

Đường phụ thuộc chính: 1 → 2/3 → 4 → 5 → 6 → 7 → 8 → 9.
Mỗi bước là một gói việc cần chia thành thao tác nhỏ khi thực hiện; không phải
ước lượng hoàn thành trong vài phút. Chưa chạy benchmark hoặc test runtime vì chỉ lập kế hoạch.

Hoàn tất khi người dùng có/không có CV đều tạo, chỉnh sửa, duyệt, mở lại và tải
đúng PDF của mình; dữ liệu có nguồn và xác nhận; xóa/thu hồi chặn mọi kết quả muộn.
