# Rà soát Document Parser — 2026-10-07

Phạm vi: đối chiếu code hiện tại với sơ đồ C3 người dùng cung cấp, contract Parser, code Workflow và scope CV/JD đã chốt. Đây là kết quả đọc code và kiểm thử local, chưa xác minh database hoặc dịch vụ cloud.

## Kết luận

Service đã có cấu trúc pipeline tương ứng năm component C3, nhưng chưa hoàn chỉnh về giao nhận event, lỗi, bảo mật và scope CV/JD. `app/runtime.py::build_pipeline()` đã nối dependency thực tế; ghi chú cũ trong context về hàm luôn ném RuntimeError đã lỗi thời.

| Component C3 | Code thực tế | Khoảng thiếu |
| --- | --- | --- |
| Task Coordinator | `app/consumers/parse_request_consumer.py`, `app/workers/parse_worker.py` | Chưa giữ eventId/schemaVersion/attempt; message sai requeue; chưa có idempotency bền vững, giới hạn poison message hoặc phục hồi sau worker chết. |
| File Handler | `app/storage/object_storage_client.py`, `app/services/file_validator.py` | Kiểm tra loại khai báo và kích thước sau tải toàn bộ; chưa kiểm tra signature, file rỗng, nguồn URL/bucket được phép; upload trả key nhưng download không hiểu key đó. |
| Text & Data Extractor | `app/services/text_extractor.py`, `app/services/llm_client.py`, `app/services/http_llm_provider.py` | DOCX chỉ đọc paragraph, bỏ bảng; chưa xử lý PDF ảnh/text rỗng; schema chỉ education/experience/skills; thiếu JD, language, projects, mô tả/thành tích và sourceId/vị trí. |
| Data Normalizer | `app/services/document_normalizer.py`, `app/services/skill_normalizer.py` | Có làm sạch, alias và dedup nhưng bỏ kỹ năng không tra được catalog; chưa có nguồn dẫn chứng xuyên bước, schema/catalog version và kiểm tra căn cứ dữ liệu LLM. |
| Result Publisher | `app/repositories/sqlalchemy_repositories.py`, `app/publishers/parse_result_publisher.py` | Lưu DB và publish tách rời; chưa outbox/confirm rõ ràng; lỗi không lưu; hash cache hit chỉ publish, không lưu bản kết quả cho task/CV hiện tại. |

## Các phát hiện cần xử lý

1. **P0 — RabbitMQ:** Parser mặc định `workflow-exchange` DIRECT trong `app/core/config.py`. Workflow khai báo exchange này TOPIC và Parser exchange `document_parsing` DIRECT trong `config/RabbitMQConfig.java`. Dùng cùng tên khác type gây lỗi khai báo; cấu hình khác exchange có thể mất luồng tích hợp. Chưa đọc hoặc kiểm chứng cấu hình runtime thực tế.
2. **P0 — Kết quả và retry:** Consumer ACK sau dispatch Celery; chưa thiết lập late ACK/reject-on-worker-lost. Worker chỉ bắt built-in ConnectionError/TimeoutError; lỗi httpx/boto3/SQLAlchemy chưa được phân loại đầy đủ. Lỗi tải, upload, extract, normalize và DB nằm ngoài xử lý failure của pipeline; hết retry chưa bảo đảm có terminal event. LLM timeout đang publish failure ngay, cần phân biệt retry cục bộ với retry nghiệp vụ Workflow.
3. **P0 — Persistence/idempotency:** Lookup hash không ràng buộc owner, phiên bản schema/model/catalog; nhánh cache hit không ghi metadata/result mới. Upsert kiểu select-then-insert chưa có bằng chứng unique constraint chống race; commit→publish chưa atomic. Không khẳng định schema cloud dựa vào README.
4. **P0 — Bảo mật:** Route internal chưa có dependency xác thực/ownership trong code. Downloader nhận URL HTTP hoặc bucket S3 từ input, chưa allowlist hoặc giới hạn tải streaming. Chưa có luồng xóa metadata/object và ngăn retry tái tạo dữ liệu đã xóa.
5. **P1 — Scope:** Chưa có JD, phiên bản bất biến, nội dung người dùng hiệu chỉnh/xác nhận, nguồn dẫn chứng và bảo vệ prompt injection rõ ràng. Cần hòa giải contract CV cũ với scope đã chốt, cùng Workflow/Matcher; Parser không sở hữu matching hoặc điều phối toàn phiên.
6. **P1 — Vận hành:** `/internal/parse/{cv_id}/retry` trả 501; `/health` trả ok không phản ánh consumer background chết hoặc dependency thiếu. Chưa có bộ testcase runtime/E2E và AGENTS.md riêng như Service 2.

## Kiểm chứng

Lệnh trong thư mục Service 4: `python -m pytest -q -p no:cacheprovider`.

Kết quả: **PASS — 10 tests**, gồm validator/hash, normalization, alias/dedup, event alias, LLM JSON/timeout, cache hit và invalid LLM response. Các test dùng mock; chưa kiểm tra happy path lưu+publish đầy đủ, consumer/worker/publisher thật, DB concurrency, quyền truy cập, DOCX bảng, file hỏng, broker downtime hoặc E2E Workflow.

Không sửa code runtime, cấu hình secret hoặc schema cloud trong lượt rà soát. Người dùng đã xác nhận phạm vi và yêu cầu tiến hành ngày 2026-10-07. Đã bổ sung [thiết kế](04-document-parser-design.md), [kế hoạch](../../../document-parser-completion-plan.md), [AGENTS](../AGENTS.md), [rules](../../../.agents/rules/document-parser.md) và [testcases](../docs/runtime-verification.md). Các mục runtime trong kế hoạch vẫn chưa triển khai.
