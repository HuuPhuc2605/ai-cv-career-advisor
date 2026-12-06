# Kiểm tra lại mục tiêu upload → JSON dưới 15 giây

Ngày 2026-10-12. Người dùng đo UI 18s và 22s: yêu cầu end-to-end chưa đạt. Các số đo backend trước đó không chứng minh latency qua JWT/Gateway/trình duyệt.

## Phát hiện và sửa

- Hai lượt thật: LLM 3.875/3.938s, nhưng normalization 3.750/6.343s. Supabase thiếu `parser_skills_lookup` (PGRST202), fallback đọc 14 trang skills. Snapshot chỉ giữ 30s, hết hạn giữa hai lượt.
- Tăng TTL metadata skills lên 300s, giữ giới hạn độ cũ 5 phút, không gia hạn khi hit. Chỉ cache tên kỹ năng theo Supabase client; không cache CV/JSON/owner. Khi hết hạn hoặc restart, vẫn phải đọc toàn bộ nếu RPC chưa có. Warmup worker dùng cùng cache.
- UI đọc JSON mỗi poll; kiểm tra Workflow riêng tối đa một lần mỗi 5s. Backend vẫn reconcile workflow terminal trong đọc document; UI vẫn phát hiện workflow thất bại trước khi có job, ưu tiên JSON đã hoàn tất, giữ idempotency/retry.
- Chi tiết lượt hiển thị thời lượng tải tệp, tạo lượt, chờ và nhận JSON. Tổng vẫn đo bằng performance.now, không cắt bớt thời gian để đạt ngưỡng.
- So sánh header Date Supabase: đồng hồ local nhanh khoảng 14.35s. JOB_AGE là chênh lệch wall clock, không phải queue latency; thêm clockVerified=False trong log. Không tự sửa đồng hồ hệ thống.

## Kiểm chứng

111 pytest PASS; frontend build PASS; 8 Playwright E2E PASS với API giả lập. Playwright không chứng minh tốc độ cloud.

Luồng backend thật dùng DOCX hoàn toàn tổng hợp và tài khoản test đã được người dùng chỉ định. Đo bằng monotonic từ upload S3/register đến JSON đã commit và schema/evidence validation; workflow qua RPC/outbox thật, worker thật, poll 500ms. Không đi qua browser/JWT/Gateway.

| CV tổng hợp | Ba lượt backend upload → JSON, giây |
| --- | --- |
| 17 kỹ năng, 2 kinh nghiệm, 2 dự án | 9.547 / 9.375 / 8.906 |
| 17 kỹ năng, 3 kinh nghiệm, 6 dự án | 12.610 / 10.844 / 10.829 |

Cache warm, tuần tự, chưa phải p95 hoặc concurrent-load test. Normalization cache hit gần 0s. File/JSON giả lập được giữ trong tài khoản test; workflow thử còn active được hủy riêng để không retry downstream.

## Kết luận còn mở

Không xác nhận mọi upload → JSON UI dưới 15s. Cần đo lại trên UI sau bản sửa; số đo chi tiết giúp phân biệt upload/workflow/wait. RPC cloud thiếu vẫn là vấn đề chưa xử lý tận gốc. Migration có sẵn: `services/4.document_parser-service/migrations/202610120005_skill_batch.sql`; tạo hàm read-only chỉ service_role được gọi, không sửa dữ liệu CV. Chưa áp dụng SQL lên Supabase trong lượt này. Sau áp dụng kiểm tra log `mode=batch count=1`, rồi đo UI đại diện cả cold/warm và tải đồng thời. Nếu cần giới hạn tuyệt đối 15s cho mọi CV, cấu hình cloud/network/model hiện tại chưa đủ bằng chứng đáp ứng; timeout 15s không phải trích xuất thành công.
