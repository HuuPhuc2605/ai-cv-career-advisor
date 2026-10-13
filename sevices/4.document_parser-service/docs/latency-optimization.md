# Tối ưu độ trễ Parser — 2026-10-12

Người dùng duyệt phương án tối ưu pipeline hiện tại. Mục tiêu thảo luận: upload → JSON cho CV 1–2 trang p50 ≤10 giây, p95 ≤15 giây, đo riêng một phiên và 10 phiên. Chưa chứng minh đạt mục tiêu E2E.

## Đã triển khai

- Runtime mặc định `LLM_COMPACT_CITATIONS=true`: schema LLM nội bộ dùng citationId, backend dựng sourceId/quote từ dòng nguồn nguyên văn, loại reference trùng và validate lại. Nội dung nguồn gửi một lần, không lặp JSON Schema trong prompt gọn. Giữ sourceSegments/location và public ExtractedCvData; không đổi API/event/schemaVersion.
- `SKILL_BATCH_LOOKUP=true`: loại lookup trùng và aliases trước một RPC `parser_skills_lookup`. Khi chỉ RPC mới thiếu (`404/PGRST202`), fallback lookup cũ và ghi warning; cache khả năng RPC thiếu trong 60 giây trên HTTP client, không cache CV/catalog. Các lỗi quyền/timeout/server khác không bị coi là skill chưa ánh xạ.
- `LLM_THINKING_BUDGET` tùy chọn (0 tắt thinking trên model hỗ trợ). Mặc định bỏ cấu hình này để giữ hành vi provider. Không đổi model/.env thật; model trong các lần benchmark là gemini-2.5-flash-lite.
- Provider giữ usageMetadata và finishReason; bỏ text của thought parts. Output bị MAX_TOKENS hoặc kết thúc khác STOP không được lưu thành công, kể cả JSON parse được. Giữ timeout/retry và atomic finish/outbox hiện tại.
- Log duration với taskId/attempt: DOWNLOAD, FILE_VALIDATION, TEXT_EXTRACTION, LLM, SKILL_NORMALIZATION, COMMIT và tổng WORKER. Token usage/finishReason/số RPC không chứa nội dung tài liệu. JOB_AGE là từ job created_at đến claim, gồm retry/recovery; không gọi nó là thời gian queue thuần và cần đồng hồ máy đồng bộ.
- UI đo monotonic từ lần nhấn gửi đầu tiên đến nhận JSON, kể cả chờ polling/thử lại trong cùng lượt. User Timing entries `parser-upload`, `parser-workflow-create`, `parser-upload-to-json` chỉ ở bộ nhớ trình duyệt; không gửi analytics. Caption hiển thị tổng thời gian, không hiển thị số liệu nội bộ provider.

## Kết quả thử Gemini thật bằng dữ liệu giả lập

Mỗi mẫu DOCX có 11 dòng, một học vấn, một kinh nghiệm, một dự án và bốn kỹ năng; không đại diện mọi CV 1–2 trang. Kiểm tra bốn nhóm expected facts và exact evidence; không phải đánh giá đầy đủ mọi mô tả/achievement hay mọi bố cục. Benchmark chỉ extraction+LLM, không gồm upload/S3/queue/skill RPC/commit/UI. Mẫu ít nên p95 bên dưới là thống kê mô tả, không phải SLO tin cậy.

| DOCX tuần tự | PASS / tổng | p50 thành công | p95 thành công |
| --- | --- | --- | --- |
| Baseline | 2/4 | 3,156s | 3,687s |
| Prompt cũ + thinking 0 | 4/4 | 2,672s | 2,750s |
| Prompt gọn + thinking 0 | 4/4 | 2,391s | 4,812s |

Prompt gọn giảm input từ 1681/1721 token xuống 446/466 token (Anh/Việt), khoảng 73%. Output token không giảm rõ trên mẫu nhỏ: model chọn 11 references thay vì 4–6 quotes. Không suy rằng tốc độ tăng 73%; p95 prompt gọn tuần tự còn cao hơn trong lần thử này. Hai lỗi baseline đầu chỉ lưu loại HTTPStatusError nên không suy mã HTTP của chúng.

DOCX với tối đa 10 request đồng thời: baseline 3/4 PASS (p50 3,000s, p95 7,359s); thinking 0 3/4 PASS (4,234s/6,234s); compact 0 4/4 PASS (4,039s/5,421s). Hai request khác trả 429. Đây là 12 component requests có giới hạn concurrency 10, không phải 10 workflow E2E; provider implicit cache có xuất hiện trong usage và không kiểm soát được warm/cold.

PDF giả lập Việt/Anh đã kiểm tra extraction giữ đúng Unicode. Cloud PDF: baseline Việt PASS 2,688s, thinking 0 Việt PASS 2,281s; sáu request còn lại trả 429, gồm tất cả compact PDF. Không kết luận compact PDF hoặc compact với thinking mặc định đã PASS cloud. Bật prompt gọn mặc định là lựa chọn rollout dựa trên DOCX và unit validation, cần kiểm tra thêm khi quota khả dụng; rollback bằng `LLM_COMPACT_CITATIONS=false`. Không tăng số lần gọi để vượt quota.

Báo cáo máy đọc: latency-benchmark-sequential.json, latency-benchmark-concurrent.json, latency-benchmark-pdf.json. Lỗi không được tính vào percentile thành công; luôn đọc tỷ lệ lỗi cùng tốc độ.

## Rollout

1. Migration `migrations/202610120005_skill_batch.sql` chỉ thêm RPC đọc catalog, không thay parser_operation hoặc bảng dữ liệu. SQL đã parse local; chưa áp dụng cloud. Probe chỉ đọc Supabase hiện trả `404/PGRST202`. Fallback giúp deploy code trước migration, nhưng chưa giảm được số lượt mạng lookup trên cloud.
2. Review/ap dụng migration 005 vào đúng project theo quy trình Supabase; chạy `python scripts/verify_skill_batch.py`. `batchRPC=AVAILABLE` mới chứng minh RPC truy cập được; không thay kiểm thử locking/outbox.
3. Khởi động lại API/worker để nạp code/config. Có thể rollback prompt/batch bằng `LLM_COMPACT_CITATIONS=false` / `SKILL_BATCH_LOOKUP=false`. Không sửa .env thật trong nhiệm vụ này.
4. Khi quota cho phép, chạy benchmark với fixtures giả lập:

```powershell
python scripts/benchmark_latency.py --runs 3 --concurrency 1 --file-type docx --output docs/latency-benchmark-new.json
python scripts/benchmark_latency.py --runs 3 --concurrency 1 --file-type pdf --output docs/latency-benchmark-pdf-new.json
```

Chạy load với `--concurrency 10` riêng sau khi kiểm tra quota. Không retry vô hạn; không tính lỗi nhanh thành cải thiện latency. Tiếp theo đo workflow thật qua UI/worker logs với tài liệu giả lập để kiểm tra mục tiêu upload-to-JSON.

Cache extraction theo owner/model/prompt/catalog được giữ là bước có điều kiện: chưa có số liệu tỷ lệ parse lại nên chưa triển khai cache nội dung. Khác với cache capability 60 giây, cache extraction cần tích hợp tombstone/delete và revision/attempt/generation trước rollout.

## Kiểm chứng local

Unit tests mới bao phủ citation giả/thiếu/quote sai kiểu, requirement JD, duplicate citations, public JSON không lộ citationId, Unicode PDF, MAX_TOKENS, provider schema/thought metadata, batch lookup và fallback đúng lỗi. Chạy `python -m pytest -q` tại service. Frontend cần build trước Playwright vì cấu hình hiện dùng preview từ dist; E2E mock kiểm tra caption/timing và upload lỗi không fallback mẫu. Không xem mock E2E là cloud E2E.
## Cập nhật reliability sau benchmark — 2026-10-12

[Báo cáo mới](../../../doc/parser-reliability-fix-report.md) thay ghi chú fallback legacy: khi thiếu RPC005, runtime đọc catalog theo trang thay cho lookup từng skill. Dispatch ngay, recovery có Workflow guards, UI nhận JSON không chờ Workflow API. Quota ngày trả LLM_QUOTA_EXHAUSTED và terminal failure không retry business. Hai DOCX fixture đã đo cloud14,579s/9,516s; quota hiện hết nên chưa hoàn tất mục tiêu mọi CV dưới15s.

## Parser latency runtime update — 2026-10-12

Tối ưu dispatch qua kênh aio-pika confirmed đang mở, Gemini3 sampling/minimal, model gemini-3.5-flash-lite, worker Windows threads/concurrency1/heartbeat30, catalog metadata snapshot30s và warmup trước readiness. Không cache CV hoặc JSON, giữ schema/evidence/ownership/outbox. Ba lượt core backend upload→JSON với DOCX giả lập đạt12,859s/10,578s/9,687s; không phải HTTP/JWT/UI E2E hoặc p95/10 phiên.111 tests PASS. Xem doc/parser-under-15s.md; cập nhật này thay ghi chú model3.1/solo/no-catalog-cache cũ trong runtime.
