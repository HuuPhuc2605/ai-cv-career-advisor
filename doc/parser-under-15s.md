# Tối ưu Parser dưới 15 giây — 2026-10-12

Phạm vi: giữ JSON đầy đủ, schema/dẫn chứng, quyền dữ liệu và commit/outbox; tối ưu luồng hiện có sau khi parse thành công. Không dùng timeout15s để biến lỗi thành thành công, không trả JSON mẫu và không cache kết quả CV.

## Thay đổi

- Intake/recovery gửi Celery protocol v2 trên kênh publish-confirm riêng thuộc kết nối aio-pika đang mở. Tránh tạo kết nối AMQPS Celery mới trên đường xử lý request. Durable accept trước dispatch, mandatory routing, persistent message, cùng task/job ID; DB claim vẫn là hàng rào chống duplicate. Publish lỗi hoặc cancellation giải phóng reservation.
- Gemini3 dùng temperature1, bỏ topP tùy chỉnh từ Gemini2.5; Flash-Lite dùng thinkingLevel minimal. Không giảm output limit để che JSON bị cắt.
- Model local/default/example chuyển từ gemini-3.1-flash-lite sang gemini-3.5-flash-lite sau so sánh trên dữ liệu tổng hợp. Key/endpoint giữ nguyên. Giá token3.5 cao hơn3.1; đây không phải nâng billing/quota.
- Windows launcher dùng threads/concurrency1 để main loop xử lý broker/control độc lập với task; heartbeat30s, hostname riêng như trước. Không tuyên bố10 lượt đồng thời đạt SLA với một worker concurrency1.
- Khi thiếu RPC005, catalog kỹ năng có snapshot30s theo HTTP client/project, chỉ chứa tên kỹ năng. Không cache CV, owner, prompt hoặc JSON. Giữ thứ tự canonical và unknown skills; refresh chỉ publish sau khi đọc đủ trang thành công. Thay đổi catalog có thể cần tối đa30s để xuất hiện. RPC batch hiện hữu vẫn được ưu tiên.
- Worker warmup SDK/schema/catalog trước xử lý; launcher chờ /ready, báo warning nếu chưa ready. Warmup không đọc CV hoặc gọi Gemini.

## Bằng chứng

Log trước sửa: JOB_AGE khoảng14s (intake tới claim, không đồng nghĩa queue thuần), LLM16–21s, catalog fallback có thể đọc14 trang mất3,4s.

So model trên cùng CV tổng hợp qua LlmClient, có validation nguồn/schema:

| Model | Ba lượt LLM (giây) |
| --- | --- |
| 3.1 Flash-Lite, sampling đã chỉnh | 21.375 / 6.281 / 19.344 |
| 3.5 Flash-Lite | 8.610 / 8.515 / 8.172 |

Publish-confirm probe không có CV/job tương ứng:0,719s, worker nhận đúng protocol và claim bỏ qua.

Core backend integration dùng tài khoản test do người dùng chọn và DOCX hoàn toàn giả lập. Đo từ bắt đầu upload S3/register đến JSON COMPLETED đã commit trong Supabase, poll500ms; Workflow create/transition dùng RPC thật, outbox thực sự điều phối, Parser API/worker đang chạy. Đây **không phải** HTTP/JWT/Gateway/browser E2E.

| Vòng | Ba lượt upload→JSON backend (giây) | Nhận xét |
| --- | --- | --- |
| Sau xử lý worker bị kẹt | 34.250 / 12.641 / 12.781 | Lượt đầu có backlog; không đạt |
| Snapshot catalog | 16.391 / 9.594 / 10.515 | Lượt đầu sau restart chưa đạt |
| Warmup + cấu hình cuối | **12.859 / 10.578 / 9.687** | Cả3 đạt dưới15s |

Ba lượt cuối đều schema/source validation thành công,17 skills,2 experience,2 projects. Không lưu/in CV/JSON thô, email hoặc token trong báo cáo. Các workflow thử còn active đã CANCELLED để không retry matching; file/JSON giả lập còn thuộc tài khoản test. Không xóa CV thật.

111 Parser tests PASS: thêm test protocol Celery, duplicate dispatch, publish failure/cancellation, sampling Gemini3, TTL/expiry/project isolation. Readiness runtime HTTP200; launcher giữ worker hiện có. Không đổi Java/API public/schema database nên không chạy lại Maven hoặc browser suite.

## Giới hạn

Ba lượt tuần tự một DOCX tổng hợp không đủ chứng minh p95 trên nhiều CV/PDF hoặc10 phiên đồng thời. Startup/queue/ngoại mạng, quota và latency Google vẫn có biến động; không bảo đảm mọi CV bất kỳ luôn dưới15s. Người dùng cần kiểm chứng thêm thời gian trên UI và tập PDF/DOCX1–2 trang đại diện.

Benchmark gửi lại CV riêng tư bị auto-review từ chối do phạm vi ủy quyền xuất dữ liệu chưa rõ. Đã dùng phương án an toàn là dữ liệu tổng hợp; không né quyết định này hoặc tự gửi lại CV riêng tư.

Nguồn kỹ thuật: https://docs.celeryq.dev/en/stable/internals/protocol.html và https://ai.google.dev/gemini-api/docs/gemini-3; giá https://ai.google.dev/gemini-api/docs/pricing.
