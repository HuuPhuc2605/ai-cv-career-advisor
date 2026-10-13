# Kiểm chứng Document Parser

## Runtime update ? 2026-10-07

Latest verification supersedes historical dependency/test results below: Parser **70 PASS**, Workflow **27 PASS / 3 SKIPPED**. Cloud lacks workflow_outbox; Parser requires migration 003 (health contractVersion 2) and a restarted worker on document-parser.jobs. Workflow requires migrations 003/004. Cloud migrations and E2E are not completed. See [fix report and rollout steps](../../../workflow-parser-fix-report.md).


## Kiểm thử PDF/DOCX cloud mới nhất

Xem [báo cáo component integration](document-cloud-test-results.md): PDF thật đã được người dùng đồng ý gửi Gemini PASS18,33s; DOCX giả lập paragraph+bảng PASS5,99s và object test đã dọn. Đã sửa prompt/schema provider; không thay validator để chấp nhận dẫn chứng sai. Workflow outbox Data API404/PGRST205, nên đầy đủ request/result persistence+broker+Workflow vẫn BLOCKED/NOT_RUN. Không coi component cloud PASS là V01/E2E đạt.

## Kết quả kiểm tra sau khi tạo năm bảng — 2026-10-07

- **PASS:** 52 tests local (`python -m pytest -q -p no:cacheprovider`), gồm bốn ca cấu hình broker mới; không phải E2E cloud.
- **PASS:** năm bảng parser_* qua Data API với limit=0, không đọc hồ sơ; RabbitMQ xác thực và exchange document_parsing tồn tại; Gemini model metadata HTTP200 (không generate).
- **BLOCKED:** RPC parser_operation health HTTP404/PGRST202. Cần chạy toàn bộ migration 002 trong SQL Editor; agent chưa áp dụng DDL cloud.
- **BLOCKED:** chưa có Celery worker trả heartbeat; S3 HeadBucket HTTP403; INTERNAL_API_TOKEN chưa cấu hình. HeadBucket thất bại không chứng minh GetObject cũng thất bại; cần xác minh policy/bucket và kiểm thử object giả lập riêng.
- **PASS có giới hạn:** TestClient không khởi động lifespan: /health 200, /ready 503, API tài liệu thiếu JWT 401, internal API chưa cấu hình token 503. Không chứng minh consumer đã chạy.
- **FIXED:** Settings hỗ trợ SPRING_RABBITMQ_* như Workflow, mã hóa credentials/vhost và ưu tiên RABBITMQ_URL nếu có; Celery dùng control_queue_exclusive để tránh broker từ chối transient non-exclusive queue (541). Sau sửa heartbeat không còn lỗi queue, nhưng chưa có worker.
- **NOT_RUN:** pipeline cloud, RPC concurrency/rollback, crash/replay, xóa thật, JD/confirmation integration và tải 10 phiên. Scope JD/Workflow chờ xác nhận/Gateway/Matcher exact revision vẫn chưa hoàn tất.

Chạy lại dependency checks từ thư mục service: `python scripts/verify_runtime.py`. Exit1 nếu có dependency BLOCKED; công cụ không in secret/CV, không generate hoặc ghi dữ liệu nghiệp vụ. Heartbeat tạo queue tạm exclusive. Kết quả này thay các probe lịch sử bên dưới.

Ngày 2026-10-07. Đây là bộ ca nghiệm thu cho [kế hoạch](../../../document-parser-completion-plan.md), không phải báo cáo runtime đã hoàn tất. Dùng hồ sơ giả lập, tài khoản dev A/B, bucket/prefix và database dev riêng; không dùng CV thật hoặc ghi lên cloud ngoài phạm vi được giao.

Cập nhật triển khai: xem [runtime mới](runtime-implementation.md). 34 tests Parser local đạt; phần transaction/concurrency logic dùng SQLite và mock, chưa chạy V01–V22 integration thật. API retry hiện 409 thay 501; internal auth fail closed. Database probe OperationalError; migration chuẩn bị chưa áp dụng. Compose config kiểm tra được, Docker image/run chưa kiểm chứng. Workflow tests đạt 22 ca, 2 AWS skipped; có thêm ca current/stale attempt, không coi Maven PASS là broker E2E.

Persistence update thay probe DSN ở trên: runtime chuyển Supabase PostgREST/RPC, 48 tests local đạt, hai SQL files kiểm tra cú pháp đạt. Metadata Data API kết nối thành công nhưng parser_* chưa có và parser_operation health HTTP404/PGRST202; cần áp dụng 001+002 theo [setup](supabase-setup.md). E2E/RPC transaction/locking thật vẫn NOT_RUN, Docker daemon chưa chạy.

## Baseline đã thực thi

Từ thư mục Service 4:

```powershell
python -m pytest -q -p no:cacheprovider
```

Lượt audit trước: **PASS — 10 tests** trong `tests/test_components.py`, `tests/test_pipeline.py`, dùng mock. Bao phủ validator/hash, normalize/alias, event alias, LLM JSON/timeout, cache hit và LLM invalid. Chưa chứng minh extraction file thật, success persistence đầy đủ, consumer/worker/DB/storage/provider thật hoặc E2E.

## Điều kiện chạy integration/E2E

1. Đối chiếu migration với schema/trigger/constraint dev, có owner UUID, inbox/job/outbox và revision đúng thiết kế; rollback/cleanup có phạm vi rõ.
2. Broker có DIRECT `document_parsing`, request queue `document-parser.requests`, binding cho `cv.parse.requested`; queue kết quả Workflow dùng `cv.parsed`/`cv.parse.failed`. Không khai báo lại TOPIC `workflow-exchange` thành DIRECT.
3. API/consumer, Celery worker và dispatcher/outbox relay hoạt động; storage policy, credentials dev và LLM mock server/quota thật sẵn sàng.
4. Workflow hỗ trợ attempt/revision và chờ xác nhận; Matcher đọc đúng bản, Gateway có route/auth. Phần này chưa có đầy đủ trong bản hiện tại.
5. Fixtures PDF text, PDF ảnh/rỗng/hỏng, DOCX paragraph+bảng, tệp quá 10 MB, URL nguồn sai; có CV/JD Việt/Anh, skill ngoài catalog và nội dung prompt injection giả lập.

Trạng thái toàn bộ V01–V22 bên dưới ở thời điểm viết: **NOT_RUN**. Nếu dependency hoặc chức năng thiếu khi thực thi, ghi **BLOCKED** với lý do cụ thể; không ghi PASS bằng việc đọc code.

## Ma trận nghiệm thu

| ID | Thao tác/điểm lỗi | Kết quả bắt buộc và evidence |
| --- | --- | --- |
| V01 | Phát parse request CV v1 vào topology dev | Worker nhận đúng queue; có result và event Workflow nhận; log exchange/type không conflict. |
| V02 | Event v2 thiếu identity/version/attempt hoặc schema không hỗ trợ | Reject theo contract, DLQ/quarantine hữu hạn; không bịa correlation; lưu count/reason không PII. |
| V03 | PDF/DOCX hợp lệ, file rỗng, signature giả hoặc file hỏng/mã hóa | File hợp lệ đi tiếp; lỗi có mã cố định, không gọi LLM; không chỉ dựa extension. |
| V04 | Stream vượt 10 MB dù Content-Length nhỏ/không có; DOCX nén bất thường | Ngừng tải/giải nén ở giới hạn; worker không tăng RAM không giới hạn, không ghi result success. |
| V05 | Source URI ngoài bucket/prefix/host cho phép, loopback/private/redirect | Từ chối trước truy cập đích; object reference lưu rồi tải lại thành công với nguồn hợp lệ. |
| V06 | Hai owner dùng file hash giống nhau; cache cùng owner/schema | Cache không xuyên owner; cache hit lưu result của job/CV revision hiện tại và outbox; invalidation khi schema/model/catalog đổi. |
| V07 | Ngắt consumer sau commit inbox trước enqueue; ngắt sau enqueue trước mark | Scanner phục hồi job; task trùng không gọi LLM/lưu result trùng; ACK có evidence inbox bền vững. |
| V08 | Hai workers claim cùng job đồng thời; retry technical | Một lease hữu hiệu và một terminal result; unique constraint chặn race, không chỉ assertion mock. |
| V09 | DB failure trong transaction result+outbox | Rollback cả hai; sau phục hồi có đúng result/outbox, không success event trước commit. |
| V10 | Ngắt relay trước publish hoặc sau confirm trước mark | Phát lại cùng eventId; consumer không tạo transition/result trùng; kiểm tra pending/published và broker confirm. |
| V11 | LLM timeout/429/5xx/connect error; sau đó success hoặc hết retry | Backoff hữu hạn; success không kèm failure terminal khác; hết retry lưu failure+outbox; attempt nghiệp vụ không tự đổi. |
| V12 | Result attempt/version cũ đến khi Workflow đang retry/new revision | Parser echo đúng attempt/version; Workflow không áp kết quả cũ hoặc mở matching bản mới. |
| V13 | DOCX chứa bảng theo thứ tự xen paragraph; PDF nhiều trang | Text và sourceIds trỏ đúng page/table/cell; không bỏ mất nội dung bảng, có fixture expected text. |
| V14 | PDF chỉ ảnh hoặc không có text | Trả lỗi/cảnh báo cần nhập tay theo contract; không tạo CV rỗng thành success, không OCR. |
| V15 | LLM JSON sai kiểu, sourceId không tồn tại, quote không khớp | Reject/đánh dấu không có căn cứ; không lưu fabricated fact; message không lộ prompt. |
| V16 | API thiếu JWT/service identity, JWT lỗi/hết hạn, A truy cập CV của B | 401/403 hoặc 404 theo contract đã chốt; không trả CV/result/metadata/URL của B. |
| V17 | Xóa lặp requestId; worker upload/commit đồng thời; message muộn | Tombstone chặn job mới/commit; drain/reconcile object; cleanup rows/cache/outbox PII; ACK chỉ sau hoàn tất, không tái tạo. |
| V18 | Broker/DB ngắt, consumer task chết, worker mất heartbeat | Liveness và readiness phân biệt; job/outbox giữ bền vững; phục hồi có terminal event, log không secret. |
| V19 | React aliases, skill lạ, Việt/Anh và prompt injection trong CV/JD | Dedup không mất raw/source; unknown unmapped; không thêm facts, không thực thi chỉ dẫn trong tài liệu. |
| V20 | Người dùng sửa/xác nhận extraction, concurrent edit hoặc submit lặp | Revision bất biến; conflict khi dùng revision cũ; xác nhận lặp idempotent; bản gốc được giữ. |
| V21 | Hai mode, JD lỗi/thay/bỏ, chưa xác nhận rồi nhận cv.parsed | Chưa matching trước xác nhận; JD lỗi không fallback; kết quả luôn gắn đúng CV/JD revision. |
| V22 | 10 phiên, hai mode và Việt–Việt/Anh–Anh/Việt–Anh/Anh–Việt | Đo queue/extract/LLM/DB/publish và tổng, số thành công/lỗi, median/p95; so mục tiêu <60 giây, ghi rõ retry/quota/cấu hình và không tính chờ người dùng. |

## Cách thực thi và ghi nhận

Unit tests dùng provider/storage/repository mock có injection lỗi, nhưng các ca race/transaction/crash cần PostgreSQL/RabbitMQ/storage dev thật. Dừng tiến trình tại ranh giới bằng fault injection có kiểm soát; chạy lại và đối chiếu rows/job/outbox/event/state/history. Không dùng sleep tùy ý thay việc chờ trạng thái có deadline.

Phát JSON đúng contract bằng công cụ broker trong môi trường dev; giữ v1/v2 fixtures riêng. Không dùng POST `/internal/parse/{cv_id}/retry` hiện tại để giả lập thành công: code đang trả 501. Chỉ kiểm thử endpoint mới sau khi kiểm tra router/OpenAPI. GET internal hiện chưa có auth, nên V16 là ca cho bản đích và phát hiện thiếu bảo vệ hiện tại.

Mỗi evidence ghi: ID, phiên bản code/schema, môi trường đã che thông tin nhạy cảm, request identity giả, input revision/attempt, kết quả mong đợi/thực tế, status, DB/event/state liên quan. Không lưu body CV thật, token, DSN, ký URL hoặc key. Mock PASS ghi riêng integration/E2E PASS.

## Tiêu chí hoàn tất

Tất cả ca bắt buộc liên quan đạt; không có BLOCKED bị đổi thành PASS. Worker crash/broker downtime không làm mất kết quả cuối; duplicate không thêm bản dữ liệu hoặc transition; ownership/xóa không rò hoặc tái tạo dữ liệu. CV/JD bốn cặp ngôn ngữ có source hợp lệ, người dùng xác nhận trước matching. Độ trễ được báo bằng phép đo; nếu chưa đạt mục tiêu thì ghi giới hạn và việc cần tối ưu.
