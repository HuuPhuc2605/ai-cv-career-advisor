# Matcher accuracy: local → deploy

Trạng thái: phương án đã được duyệt; lõi/evaluation/local integration đã triển khai. Quality gate nhãn người duyệt, held-out, staging và rollout chưa hoàn tất. Chi tiết: services/5.matching_gap-analysis/docs/accuracy-local-deploy.md.

## Phương án khuyến nghị

Giữ FastAPI/Workflow/event/ownership/revision hiện có. Tách lõi thuần Python trong Matcher: chuẩn hóa yêu cầu → E5 truy hồi → xác minh từng điều kiện → tổng hợp nhãn/điểm. Unit/evaluation gọi chính lõi này, runtime gọi qua JobProcessor; không viết thuật toán riêng cho test. Dùng dependency injection encoder/store hiện có.

Phương án khác: chỉ vá regex nhanh nhưng khó kiểm soát yêu cầu ghép; thêm LLM verifier cần network/quota và thay trách nhiệm Service5. Chọn lõi xác minh có quy tắc, có báo cáo đánh giá; chưa thêm LLM hoặc tinh chỉnh mô hình.

## Local và triển khai

- Cấp 1: fixtures JSON synthetic, fake encoder cho unit tests; E5 artifact pin thật cho evaluation. Chạy không cần Auth/S3/Gemini/cloud database.
- Cấp 2: giữ Compose integration PostgreSQL/PostgREST/RabbitMQ; adapter persistence local được inject ở composition/test runner, không mở HTTP/service_role fixture config ra production. Backend hiện chỉ chấp nhận HTTPS: chưa thể trỏ thẳng runtime vào PostgREST HTTP local bằng cách đổi env. Thiết kế adapter tách biệt hoặc HTTPS local tin cậy, giữ validation production.
- Cấp 3: cùng image Docker đã kiểm thử, đổi env tới staging/cloud; smoke synthetic cả JD/reference, auth/ownership/replay/outbox và revision.
- Pin schema/model/rubric/dataset revision trong báo cáo. Deploy bằng image tag/digest cố định; rollback image/config đồng bộ. Không sửa điểm lịch sử, không tự migration hoặc seed cloud khi khởi động.

## Kế hoạch triển khai sau khi phương án được duyệt

1. Tạo schema fixture có CV/JD, điều kiện, nhãn kỳ vọng và citation; đánh dấu synthetic/reviewed → schema validation đạt.
2. Tạo evaluation runner trên baseline hiện có → báo cáo theo nhóm ngôn ngữ/điều kiện, confusion matrix, sai citation và false-met.
3. Tách bộ chuẩn hóa yêu cầu bảo toàn AND/OR/phủ định/citation; yêu cầu mơ hồ không tách tùy tiện → regression cases đạt.
4. Tách verifier kỹ năng, thời lượng cùng kỹ năng, học vấn và phủ định; điều kiện chưa hỗ trợ trả reason rõ → unit tests thành công/lỗi/biên đạt.
5. Tổng hợp theo điều kiện, giữ 3 outcomes; thêm metadata điều kiện chưa xác minh nếu cần, cập nhật contract/frontend tương thích → response cũ/mới được kiểm tra.
6. Nối lõi mới qua JobProcessor, thêm runner/adapter local và cấu hình mẫu → không có nhánh thuật toán theo môi trường.
7. Đóng gói artifact/model/rubric pin vào image, chuẩn bị staging smoke và rollback → chạy image trên máy khác không phụ thuộc secret/cache cá nhân.
8. Kiểm chứng cuối: unit + evaluation held-out cùng bộ dữ liệu baseline + broker/API + Docker/staging smoke → báo cáo trước/sau, độ trễ và giới hạn; chỉ rollout sau kết quả được duyệt.

## Tiêu chí và việc cần chốt

Giả định CPU, <=10 phiên demo, không thêm LLM, dữ liệu synthetic và tokens ngoài Git. Người dùng/nhóm đồ án duyệt nhãn; agent không tự coi nhãn tạo ra là ground truth. Tách development/held-out theo CV/JD family trước tạo biến thể để tránh leakage. Chốt kích thước tập/nguồn và ngưỡng chất lượng sau baseline; không hứa accuracy khi chưa đo. Bắt buộc không cộng điểm do cosine đơn thuần, citation thuộc nguồn và quyền/revision không hồi quy. Báo false-met, bỏ sót, citation accuracy, coverage điều kiện được verifier hỗ trợ và latency riêng; unit fake encoder không chứng minh chất lượng model.

## Tiến độ

- [x] Schema/16 fixture development, runner so sánh baseline/E5 thật.
- [x] Lõi xác minh AND/OR, phủ định, thời lượng, bằng cấp; metadata trạng thái và contract tương thích.
- [x] JobProcessor dùng cùng lõi; integration local qua transport adapter hiện có.
- [x] 55 unit/regression tests, frontend build/15 unit/7 browser tests; audit UX độc lập.
- [x] Image accuracy-v3 chứa E5 pin; evaluation Docker --network none đạt cùng kết quả local.
- [x] Người dùng duyệt 16 nhãn development trong cuộc hội thoại ngày 2026-10-14; không yêu cầu sửa nhãn.
- [ ] Tạo/duyệt held-out riêng family và chốt ngưỡng chất lượng.
- [ ] Staging tách biệt, duyệt báo cáo cuối, rollout/rollback cloud theo digest.
