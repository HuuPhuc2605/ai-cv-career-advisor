# Audit performance GitHub → CV → PDF (2026-10-21)

## Kết luận

Hệ thống đã có một số tối ưu hữu ích nhưng **chưa chứng minh đạt mục tiêu 30 giây**. Đây là mục tiêu cần đo trên luồng thành công thật, không thể suy ra từ số request riêng lẻ hay benchmark GitHub giả lập. Docker hiện không có `request_timing`/`stage_timing` trong log 24 giờ gần nhất, nên chưa có p50/p95 thực tế để xác nhận.

Định nghĩa đề nghị cho SLO: p95 thời gian máy xử lý ≤30 giây, tính từ khi API nhận yêu cầu thu thập repo tới lúc PDF được trả về. Cộng thời gian collection, các lần gọi backend cần thiết, queue, Gemini, render, storage, kiểm tra quyền và tải PDF; trừ các khoảng người dùng đang đọc/chỉnh sửa/xác nhận. Đo riêng từ lúc bắt đầu thu thập tới khi evidence sẵn sàng, lúc bắt đầu biên soạn tới khi draft hoàn chỉnh, và lúc export tới khi tải xong để tìm chặng vượt ngân sách.

## Audit theo chặng

| Chặng | Hiện trạng trong code | Bằng chứng/thời gian | Đánh giá |
|---|---|---|---|
| Liệt kê repo | Trang đầu 5 repo; prefetch trang kế tiếp sau 400 ms; có nút xem thêm. Không cache quyền. | Chưa có timing live. Mỗi lần phân trang vẫn gọi GitHub. | Cải thiện UX và tải tăng dần; chưa có số latency đầu trang. |
| Tạo lượt và xác minh repo | `verify()` gọi `/user`, `/user/installations` và quét danh sách repo đã cài; worker xác minh lại toàn bộ trước collection và lại xác minh trước khi lưu từng repo. | Một lượt có thể lặp nhiều trang GitHub theo số installation/repo. | Nút thắt rõ ràng: xác minh lặp và quét toàn danh sách; cần thiết kế ticket lựa chọn ngắn hạn có chữ ký hoặc kiểm tra theo repo mà vẫn đảm bảo installation/revocation. Chưa thay cách này vì phải giữ chặt ranh giới quyền. |
| Thu thập 1–3 repo | Worker xử lý từng repo tuần tự; bên trong mỗi repo, đọc commit/PR/blob có concurrency tối đa 6. Có giới hạn 50 file/repo, 2 MB/repo và deadline GitHub 110 giây/lượt. | Benchmark cũ 448 ms dùng 94 request giả lập với latency 20 ms/request và 50 file; không đại diện GitHub thật. | Không thể suy ra <30 giây cho 3 repo từ benchmark giả lập. Deadline hiện tại còn dài hơn toàn bộ SLO. |
| Tạo draft/preview/approve | Có các lần đọc/ghi DB và kiểm tra nguồn Advisor trực tiếp. Bootstrap cache 15 giây chỉ giữ dữ liệu trình bày; không cache quyền/bằng chứng. | Ảnh DevTools trước đó: approve 3,91 giây. Không có trace để tách DB, Advisor và gateway. | Có thể chiếm vài giây; cache bootstrap không giảm các lần kiểm tra nguồn đồng bộ. |
| Gemini biên soạn | Job bền vững chạy qua worker tuần tự; timeout Gemini 35 giây. UI gửi dữ liệu đã duyệt và nhận job status rút gọn. | Chưa có timing Gemini live sau triển khai instrumentation. | Một request Gemini có thể vượt 30 giây; do đó không có bảo đảm cứng <30 giây với timeout hiện tại. |
| Duyệt/xuất PDF | Approve kiểm tra nguồn đồng bộ. Export vào queue; worker kiểm tra nguồn trước render, trước upload và sau upload. Storage upload timeout 15 giây. Renderer cục bộ nhanh trong benchmark synthetic: median warm 13,34 ms cho 8 mục. | Ảnh DevTools trước đó: export 3,57 giây; PDF render synthetic không gồm queue, source checks, storage hoặc network. | Render không phải bottleneck chính hiện thấy; source checks, queue và storage chưa đo riêng. |
| Tải PDF | Metadata/owner check, kiểm tra evidence trực tiếp, tải private storage, rồi kiểm tra lại version/source/owner. Polling dùng status gọn và đọc kết quả đầy đủ một lần. | Ảnh DevTools trước đó: PDF 7,98 giây. Storage timeout cấu hình 15 giây. | Tối ưu giảm payload/đọc lặp nhưng vẫn còn nhiều network hop để bảo toàn quyền và revision. |

Các thời gian từ ảnh là quan sát của một phiên trước, không phải baseline thống kê; không cộng chúng thành một tổng vì có thể gồm polling đồng thời/lặp. Chúng cho thấy đường tải PDF/approve/export đã có request vài giây và cần đo lại sau khi rollout code mới.

## Các tối ưu đã có

- GitHub hiển thị 5 repo đầu, tải trang tiếp theo nền và cho phép xem thêm.
- Polling dùng RPC trạng thái gọn; chỉ đọc draft/evidence đầy đủ khi hoàn tất.
- PDF đi qua private storage, có kiểm tra owner/version/source; không phát URL công khai.
- Có log thời gian route/stage và script p50/p95, nhưng chưa có mẫu live trong log Docker.
- Log hiện chưa có correlation ID xuyên API/worker; `source_verification` còn gộp nhiều lần check vào cùng nhãn. Script hiện tính p50/p95 độc lập theo stage/route, chưa tính được tổng thời gian một lượt từ repo tới PDF.

## Việc cần làm trước khi công bố SLO

1. Deploy các thay đổi hiện có cùng migrations `202610210001_pdf_fast_path.sql` và `202610210002_github_job_status.sql`; hiện trạng cloud chưa được xác nhận trong audit này.
2. Sửa log collection để đo riêng xác minh đầu vào, từng repo, từng lần kiểm tra quyền và thời gian queue. Gắn correlation ID ngẫu nhiên theo lượt, không log owner, repo name, code, prompt hay dữ liệu CV.
3. Chạy tối thiểu 30 lượt thành công trên repo thật, gồm 1 và 3 repo, cold/warm, repo nhỏ/lớn; ghi p50/p95, lỗi, kích thước repo và điều kiện mạng/model. Chạy lần lượt với tài khoản thử nghiệm, không load test production.
4. Đo các khoảng máy xử lý bằng monotonic clock ở backend/workers và kết hợp theo correlation ID. Không dùng tổng cột Network nếu polling chồng lấn.
5. Tối ưu sau khi có baseline: bỏ xác minh toàn danh sách lặp nhưng giữ xác minh trực tiếp quyền repo trước khi lưu; cân nhắc xử lý các repo song song có giới hạn; đặt deadline stage tổng ≤30 giây theo cách fail rõ ràng/partial có consent; giảm lượt source verification chỉ khi có kiểm tra owner/version/revocation tương đương.
6. Đặt SLO thành p95 ≤30 giây cho lượt thành công, không hứa mọi lượt luôn dưới 30 giây khi GitHub, Gemini, Supabase hoặc mạng ngoài chậm/hết quota.

## Giới hạn audit

Đây là audit code/log tại workspace. Không gọi GitHub thật, không chạy inference Gemini thật, không áp migration hoặc deploy trong lượt audit. Containers đang chạy nhưng không phát timing logs trong cửa sổ truy vấn; vì vậy mọi kết luận latency ngoài các quan sát DevTools và benchmark synthetic cần được xác minh sau rollout.


## Implementation follow-up (2026-10-21)

Code changes now run up to three selected repositories concurrently with two concurrent GitHub reads per repository (six maximum), check installation membership at job creation and selected immutable repository access before persisting evidence, and cap collection at 22 seconds / 360 API calls / 4 seconds per request. Selected commit heads are pinned concurrently. Advisor evidence combines the account-status and snapshot RPCs in parallel and validates selected repositories without rereading the full job. Local edit, preview, approve, and export requests use the existing owner-bound source snapshot DB fence; Gemini send, worker boundaries, and PDF download retain live source validation. PDF export removes the duplicate pre-upload live check while preserving before-render and after-upload checks. Upstream ceilings are now source 5s, Gemini 12s, storage 6s, and Builder DB RPC 5s.

Queue-age RPC migrations: services/6.advisor_chatbot-service/migrations/202610210003_queue_age.sql and services/7.cv-builder-service/migrations/202610210002_queue_age.sql. API requests, workers, and PDF response now correlate by the collection UUID; the frontend passes it in X-CV-Workflow-ID. The report script calculates nearest-rank route/stage p50/p95 and end-to-end successful workflow wall-clock p50/p95 by union span, counting queue wait and concurrent collection once. Validation: Advisor 28 passed / 2 skipped; Builder 8 passed / 11 skipped (database integration requires dedicated local DSN); frontend 17 passed and production build passed. Synthetic tests are not live SLO evidence. Deployment/migration and real traffic sampling remain required; do not claim p95 <=30s before at least 30 real successful samples.
