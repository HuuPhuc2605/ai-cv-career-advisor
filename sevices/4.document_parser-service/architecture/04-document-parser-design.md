# Thiết kế hoàn thiện Document Parser

Ngày 2026-10-07. Phạm vi đã được người dùng xác nhận; tài liệu mô tả bản đích để triển khai theo [kế hoạch](../../../document-parser-completion-plan.md), không khẳng định code hoặc schema cloud đã có các tính năng này. [Audit](04-document-parser-audit.md) ghi hiện trạng.

Cập nhật sau triển khai code: [runtime-implementation](../docs/runtime-implementation.md) ghi phần đã làm và phần còn mở. Pipeline CV mới dùng object đã đăng ký, không upload bản thứ hai; hash cache bị tắt thay vì reuse thiếu owner/version. JD/xác nhận end-to-end và Gateway/Matcher vẫn cần phối hợp. Thiết kế này tiếp tục là bản đích, không dùng để ghi PASS cho chức năng chưa kiểm chứng.

## Phạm vi và giả định

- Phục vụ sinh viên IT intern/fresher; Parser sở hữu CV/JD người dùng, raw file, nội dung trích xuất và hiệu chỉnh.
- Giữ năm component C3: Task Coordinator → File Handler → Text & Data Extractor → Data Normalizer → Result Publisher.
- Python 3.11, FastAPI, Celery, RabbitMQ, PostgreSQL và S3/MinIO. Người dùng đã xác nhận Parser dùng Supabase Data API/PostgREST/RPC cùng project và bảng nghiệp vụ với Service 2/3; result+outbox atomic bằng RPC finish, không dùng DSN runtime.
- PDF/DOCX tối đa 10 MB/tệp, Việt/Anh; chưa OCR. Lỗi JD không tự bỏ JD hoặc đổi mode.
- Demo tối đa 10 phiên đồng thời; mục tiêu toàn luồng dưới 60 giây phải đo, không tính thời gian xác nhận. LLM timeout khởi điểm 30 giây; retry có thể khiến lượt lỗi vượt mục tiêu.
- Nhóm tự vận hành, chưa có SLA 24/7. CV là dữ liệu riêng tư; consent training riêng, không tự xuất dữ liệu vào training.

Thông tin môi trường còn cần kiểm chứng: schema/constraint/trigger/RLS thực tế, database DSN, bucket và policy, broker topology/TLS, Redis cho Celery nếu dùng, model/quota, Gateway và hợp đồng revision/xác nhận của Workflow/Matcher. Đây là đầu vào triển khai, không ngăn việc chuẩn bị tài liệu.

## Các phương án

| Phương án | Lợi ích | Chi phí/rủi ro |
| --- | --- | --- |
| Hoàn thiện pipeline hiện có — khuyến nghị dùng cho kế hoạch | Tận dụng code/test, bổ sung reliability và CV/JD từng bước | Cần migration, phối hợp hợp đồng và kiểm thử crash/replay |
| Viết lại hoàn toàn | Có thể tổ chức lại runtime từ đầu | Tăng thời gian, mất baseline, vẫn phải xử lý cùng rủi ro giao nhận |
| Chỉ sửa wiring/config | Tích hợp demo CV nhanh | Không đáp ứng JD, ownership, version và phục hồi lỗi |

Kế hoạch theo phương án đầu, phù hợp scope được xác nhận. Chi tiết event v2/API/schema dưới đây là đề xuất triển khai; phải hòa giải với consumer và schema thực tế trước đổi runtime.

## Pipeline và ranh giới

```mermaid
flowchart TD
    W[Workflow] -->|parse request| Q[RabbitMQ document_parsing DIRECT]
    Q --> C[Task Coordinator: validate + durable inbox/job]
    C --> J[Celery dispatch và phục hồi job]
    J --> F[File Handler: owner + tải giới hạn + validate + hash]
    F --> E[Text & Data Extractor: PDF/DOCX + source segments + LLM]
    E --> N[Data Normalizer: schema + skills + evidence]
    N --> P[Result Publisher: result + outbox transaction]
    F -->|lỗi cuối cùng| P
    E -->|lỗi cuối cùng| P
    N -->|lỗi cuối cùng| P
    P --> D[(PostgreSQL Parser)]
    D --> O[Outbox relay: confirm + replay]
    O -->|parsed hoặc failed| Q
    Q --> W
    F <--> S[S3/MinIO]
    E <--> L[LLM Provider]
```

Parser báo hoàn tất bước trích xuất; Workflow quản lý mode, bước chờ xác nhận, retry nghiệp vụ và matching. Không gọi Matcher/Advisor để tự điều phối. Danh mục skills do Matcher sở hữu ghi; Parser chỉ đọc snapshot/catalog được cho phép. Không embedding, BERT, score, gap hoặc agent tư vấn trong Parser.

## Task Coordinator: giao nhận và retry

Đề xuất lưu request vào inbox/job trước ACK RabbitMQ, unique eventId và unique khóa nghiệp vụ `(taskId, documentId, documentVersion, attempt)`. Dispatcher gửi Celery từ job đã commit; scanner phát lại job chưa dispatch/hết lease. Crash sau enqueue nhưng trước đánh dấu dispatch có thể gửi task trùng, nên worker phải claim lease trong DB và bỏ qua job đã terminal. Late ACK/reject-on-worker-lost hỗ trợ giao nhận, không thay thế DB idempotency.

Message sai JSON/schema đi DLQ, không requeue vô hạn. Nếu chưa có identity hợp lệ thì không bịa taskId để phát failure. Lỗi hạ tầng nhận request trước commit có thể nack/requeue với backoff; theo dõi và cảnh báo khi dependency hỏng kéo dài.

`attempt` là lần retry nghiệp vụ do Workflow cấp, không phải số retry nội bộ Celery. Parser echo attempt/version trong mọi kết quả; Workflow so với attempt hiện hành. Giới hạn retry nội bộ khởi điểm tối đa ba lần, backoff có jitter; lỗi đầu vào/quyền/config không retry. Timeout/429/5xx/connectivity được phân loại; invalid JSON không lặp vô hạn. Hết retry ghi failure terminal+outbox. Job đã terminal không chạy lại LLM khi chỉ publish thất bại.

## File Handler

Canonical object reference là bucket/key hoặc URI `s3://bucket/key` có thể tải lại; không lưu bare key rồi coi như HTTP URL. Metadata do Parser sở hữu và gắn owner/revision. Upload mới dùng reference bất biến; tránh upload lại file đã thuộc bucket Parser khi không cần.

Kiểm tra owner và tombstone trước đọc file. Chỉ cho phép bucket/prefix hoặc host đã cấu hình; ưu tiên object reference thay URL tùy ý. Nếu hỗ trợ URL, chặn địa chỉ private/loopback/link-local, kiểm tra DNS và từng redirect, giới hạn timeout/bytes streaming. Content-Length không thay thế đếm bytes thực tế.

Validate file rỗng, signature PDF/ZIP-DOCX, cấu trúc DOCX, nội dung mã hóa/hỏng, giới hạn ZIP giải nén/pages/text. Hash SHA-256 để cache, không dùng làm authorization. Cache scope owner+documentType+hash+schema/model/prompt/catalog version; cache hit vẫn lưu result của job/revision hiện tại cùng outbox. Object upload và DB không atomic: lưu dấu cleanup/reconcile cho object mồ côi và retry upload cùng key an toàn.

## Text & Data Extractor và Data Normalizer

Extractor tạo source segments trước LLM, giữ text gốc và location: PDF page/block hoặc DOCX paragraph/table/row/cell. Normalization giữ ánh xạ về source gốc; không dùng offset trên text đã làm sạch để trỏ vào bản gốc. PDF ảnh/text rỗng trả lỗi cần hiệu chỉnh/nhập thủ công; chưa OCR. DOCX đọc cả bảng theo thứ tự nội dung.

Schema dữ liệu đích có documentType, documentVersion, language (`vi`, `en`, `mixed`, `unknown`), schemaVersion, sourceSegments, warnings, model/prompt/catalog version. CV gồm education, experience, projects, skills, mô tả/thành tích; JD gồm vị trí/cấp độ, requirements, responsibilities và thông tin nguồn. Trường không thấy giữ null/rỗng có cảnh báo, không suy diễn số năm hay trình độ kỹ năng.

LLM nhận tài liệu như dữ liệu không đáng tin; tách instructions khỏi nội dung, không cấp tool/action cho extractor. Yêu cầu JSON theo schema; kiểm tra độ dài, kiểu dữ liệu, sourceIds tồn tại và quote khớp segment. Dẫn chứng không hợp lệ phải bị từ chối/đánh dấu, không âm thầm giữ như fact.

Skill normalization giữ rawName, sourceIds, canonicalName/skillId tùy chọn, mappingStatus; alias chỉ đổi biểu diễn, không thêm kỹ năng. Kỹ năng chưa có catalog được giữ `unmapped`, không loại bỏ như code hiện tại. Payload CV v1 vẫn trả `skills: string[]`; bản v2 cần adapter/migration phối hợp Matcher để không đổi list thành object đột ngột.

## Result Publisher và ownership dữ liệu

Đề xuất Parser sở hữu document revisions, source segments, parse jobs/results, inbox/outbox và deletion tombstones. Giữ `cvs`/`cv_analyses` đang có và mở rộng qua migration đã đối chiếu; không tự tạo bảng thay thế hoặc FK sang users legacy chỉ từ data.sql. `userId` là UUID Supabase; ownership ở repository/service, không tin userId từ payload chưa đối chiếu metadata.

Result thành công/thất bại và outbox được ghi trong một transaction DB, có unique job key. Không ghi trạng thái toàn workflow vào `cv_analyses`; parse job có trạng thái kỹ thuật riêng. Relay publish persistent, publisher confirm và xử lý unroutable; chỉ đánh dấu gửi sau confirm. Crash sau confirm trước mark có thể gửi trùng cùng eventId, consumer phải idempotent. Relay dùng claim/lease nếu có nhiều instance.

Nếu DB mất kết nối chưa thể ghi terminal result, giữ job/message để phục hồi và readiness báo không sẵn sàng; không ACK rồi chỉ log lỗi. Payload failure dùng enum và message đã bỏ secret/URL ký/PII. Quy tắc failure v2 phải được cập nhật trong contract trước triển khai.

## API, phiên bản và phối hợp service

API người dùng qua Gateway: upload/register metadata, đọc đúng revision/result, hiệu chỉnh nội dung và xác nhận. Đường dẫn public và deletion/event JD sẽ được chốt ở công việc 1/6, không giả định chúng đã tồn tại. Kiểm tra JWT issuer/audience/signature/expiry và owner phía backend; API internal dùng service identity có quyền phù hợp, không mở debug chứa CV công khai.

Hiệu chỉnh tạo revision mới có source đoạn do người dùng nhập, giữ nguyên bản trích xuất cũ; xác nhận gắn revision chính xác. Không retry từ `cvId` rồi tự tạo task ngoài Workflow. Retry API hiện trả 501 sẽ được thay bằng luồng Workflow có attempt mới hoặc loại bỏ khỏi contract khi tích hợp API Workflow.

Workflow hiện chuyển ngay từ `cv.parsed` sang matching; phải bổ sung bước chờ xác nhận và tham chiếu CV/JD revision trước E2E scope đầy đủ. Matcher hiện dùng taskId/userId và profile theo schema cũ; cần hỗ trợ exact analysis/revision và unmapped skills. Gateway/frontend hiển thị nội dung/warnings và gửi xác nhận; Advisor vẫn sở hữu đề xuất chỉnh CV và bản xuất.

## Xóa và vận hành

Xóa theo requestId idempotent từ Workflow, không tự hoàn tất xóa toàn tài khoản. Ghi tombstone trước, chặn claim/commit/publish success mới, hủy job và dọn metadata/raw/cache/outbox có PII. Object delete được theo dõi để retry; chỉ ACK thành công sau phần dữ liệu Parser sở hữu đã được dọn. Worker upload đang chạy phải được drain hoặc reconcile trước ACK để không để lại object sau xóa. Message cũ phải kiểm tra tombstone; thiết kế TTL tombstone theo thời gian replay/backup được chốt ở migration, không xóa dấu chặn quá sớm.

Tách liveness process khỏi readiness: DB/schema, broker topology, consumer task còn chạy, worker heartbeat và outbox backlog. Kiểm tra provider config/quota bằng probe phù hợp, không gọi LLM tính phí cho mỗi health request. Log task/job/event/attempt/step/duration/code; không log text CV, prompt hoặc secret. API, worker, dispatcher/relay cần hướng dẫn chạy riêng; Dockerfile hiện chỉ chạy API. Chuẩn bị deployment Linux/container cho worker; kiểm chứng lệnh dev Windows riêng thay vì khẳng định worker đã chạy.

## Kiểm chứng và rủi ro

[Bộ testcase](../docs/runtime-verification.md) bao phủ success/failure, crash trước/sau commit/confirm, duplicate/retry attempt, quyền, xóa, PDF/DOCX thật giả lập, prompt injection, CV/JD và song ngữ. Mốc hiện tại là 10 mock tests PASS; chưa có evidence cloud/E2E. Đo queue delay, download/extract/LLM/DB/publish và độ trễ tổng với 10 phiên; không coi số concurrent users bằng số worker/LLM calls.

Rủi ro còn lại: delivery at least once cần mọi consumer hỗ trợ duplicate; LLM dẫn chứng hợp lệ vẫn có thể hiểu sai; object storage/DB cần reconciliation; quota/retry tăng độ trễ; schema/event v2 đòi hỏi rollout phối hợp. Chỉ công bố hoàn chỉnh khi các ca bắt buộc có evidence, không chỉ health xanh.

## Decision log

| Quyết định/đề xuất | Phương án khác | Lý do và trạng thái |
| --- | --- | --- |
| Giữ pipeline năm component, CV/JD, không OCR/matching | Viết lại hoặc mở rộng sang tư vấn | Phạm vi đã xác nhận |
| Hoàn thiện code hiện có theo từng gói | Chỉ sửa config | Hướng khuyến nghị trong kế hoạch, giảm công viết lại |
| Supabase Data API/PostgREST + RPC | SQLAlchemy/DSN trước đây | Người dùng đã xác nhận cùng project/bảng nghiệp vụ với Service 2/3; thay quyết định giữ SQL adapter runtime |
| DIRECT document_parsing | DIRECT workflow-exchange | Khớp code Workflow; sửa config triển khai ở công việc 1 |
| Inbox/job/outbox bền vững, at least once | Chỉ Redis claim hoặc commit rồi publish | Đề xuất reliability; migration/constraint cần xác minh |
| Echo attempt và revision | Chỉ taskId/cvId | Đề xuất chống event muộn; cần sửa Workflow đồng thời |
| Giữ unmapped skill + evidence | Loại skill ngoài catalog | Đề xuất bảo toàn dữ kiện, Matcher quyết định tương quan |
| Schema/event v2 rollout có adapter | Đổi payload tại chỗ | Đề xuất tránh phá consumer CV v1 |
| Tombstone + cleanup trước deletion ACK | Xóa rows rồi báo xong | Đề xuất chống job muộn/tệp mồ côi |

## Login/upload/JSON implementation update - 2026-10-07

User explicitly requested the real flow: login -> select PDF/DOCX -> Parser upload to S3 and cvs metadata -> Workflow -> Parser -> GET /documents/{cvId} -> JSON on UI. This supersedes previous notes saying all authenticated CV UI is fixture-only. React web remains the stack; React Native/Expo was not introduced.

Gateway is a local Node loopback reverse proxy with JWKS verification, route allowlist, streaming upload limit and auth cookie forwarding. Frontend /auth and /api use Gateway. Parser owns upload metadata via service_role RPC parser_register_upload (new migration 004); Workflow creation uses optional requestId for replay safety. UI uses server states/task-scoped results, in-memory tokens/data, and no fallback to mocks. Existing public sample mode stays explicitly labeled.

Parser migrations 003/004 and restarted queue document-parser.jobs are deployment prerequisites, not applied by the agent. Browser tests use synthetic files and mocked APIs; full cloud E2E remains not run. JD/matching/advisor/revision/export UI are outside this implementation request. Target remains demo scale <=10 sessions; latency/load and crash/orphan-object reconciliation still require live validation. Runbook: root LOCAL_DEMO_README.md.

Decision: retain existing auth and React web, add a bounded raw-binary upload API rather than multipart buffering, keep orchestration in Workflow, and show JSON without pretending matching has completed. Alternative of uploading directly to S3 from frontend was not chosen because backend validation/ownership and credentials already exist in Parser.
