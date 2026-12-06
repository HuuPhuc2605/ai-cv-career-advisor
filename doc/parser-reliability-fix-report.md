# Sửa Parser/Workflow và mục tiêu JSON dưới 15 giây

Ngày 2026-10-12. Chế độ: Logic Fix All, phạm vi Parser và luồng Workflow/UI liên quan do người dùng xác nhận. Không audit toàn repository; không sửa .env/model, không commit, không áp migration mới lên cloud. DeepAPI phục vụ scraping/email, không dùng cho pipeline này. Bộ logic-fix-all thiếu common/health/locate/explain/diff guides trên máy; áp dụng trace và kiểm thử trực tiếp, không chấm Logic Score thiếu căn cứ hoặc tuyên bố toàn bộ repository sạch lỗi.

Logic Score trước/sau: không chấm (thiếu quy tắc shared). Trạng thái code đã kiểm chứng local và nạp vào dịch vụ; SLO thành công chung còn BLOCKED bởi quota.

## Kết luận có bằng chứng

Supabase RPC health contractVersion2 hoạt động; job cũ hiện CANCELLED và Workflow history ghi PARSER_TIMEOUT→RETRY_EXHAUSTED. Không xác nhận giả thuyết migration003 thiếu. Khi bắt đầu kiểm tra, RabbitMQ document-parser.jobs có 0 consumers; API Parser vẫn chạy. Đã khởi động worker/API và reload Workflow sau sửa.

Hai lượt DOCX giả lập qua upload→S3→Workflow RPC/outbox→RabbitMQ→Celery→Gemini→Supabase result COMPLETED: **14,579s** và **9,516s**, đo monotonic. Đây không phải browser/JWT/Gateway E2E và không phải p95 đáng tin cậy. Worker tương ứng mất khoảng 5,563s/4,703s sau claim; Gemini ~2,375s/2,344s. Không suy thời gian queue từ JOB_AGE do đồng hồ host/database có sai lệch.

Các lượt PDF và DOCX kế tiếp gặp HTTP429. Log xác nhận quotaId **GenerateRequestsPerDayPerProjectPerModel-FreeTier**: hạn mức theo ngày đã hết. Trước khi thêm phân loại quota, smoke timeout ~47–48s do retry. Không tính lỗi thành công/tốc độ cải thiện. Mục tiêu JSON thành công dưới15s cho mọi CV/PDF và 10 phiên đồng thời **chưa hoàn tất**; cần quota khả dụng và tập CV đại diện. Không hứa code có thể vượt quota, không đổi sang provider/model khác ngầm hoặc trả JSON rỗng giả thành công.

Lượt PDF cloud cuối sau khi reload toàn bộ: Parser FAILED/LLM_QUOTA_EXHAUSTED sau12,343s; Workflow FAILED/retry_count0/PARSER_ERROR. `quotaHandledWithoutBusinessRetry=true` xác nhận consumer thực tế dừng retry business. Đây là BLOCKED extraction, không phải PASS JSON. Fixture đã dọn.

## Nhật ký sửa

| Vấn đề | Sửa và kiểm chứng |
| --- | --- |
| Intake chờ recovery tối đa10s mới dispatch | Persist→dispatch ngay→ACK; broker lỗi NACK, job durable; unit test xác minh thứ tự |
| Recovery gửi job khi Workflow terminal/attempt cũ; 50 job cũ có thể che job mới | Đọc active Workflow trước, lọc attempt/generation và job due theo `lease_until.lt.now` phía DB; claim vẫn atomic |
| Recovery/intake gửi task trùng liên tục | Dispatcher khóa + debounce60s trong một API process; publish lỗi không ghi suppression; DB claim vẫn là authority |
| Debounce có thể trì hoãn retry | Worker persist retry rồi publish countdown task, chỉ khi lease còn hiệu lực; giữ ngân sách retry DB |
| Parser PENDING trong khi Workflow đã terminal | GET latest reconcile bằng update conditional ID/state/created_at cutoff, rồi đọc mới để không che finish hoặc force-retry mới |
| Skill RPC005 thiếu gây N lượt lookup | Đọc catalog theo trang, normalize cục bộ; chọn canonical ID đầu như RPC cũ; unknown/alias giữ nguyên |
| UI chờ Workflow API dù JSON đã sẵn sàng | Đọc result trước, hiển thị COMPLETED/FAILED ngay; poll500ms trong15s đầu, sau đó2s |
| Nút thử lại dùng requestId của Workflow FAILED cũ | Tạo ID mới chỉ sau terminal được xác nhận; lỗi mạng vẫn giữ ID để idempotent; giữ CV không upload lại |
| Retry quota ngày không thể thành công trong vài giây | Parser reason LLM_QUOTA_EXHAUSTED, nonretryable; Workflow terminal trong một RPC/history transaction, không scheduler retry; UI báo rõ quota |
| Cold SDK và log HTTP noise | Reuse S3 client theo process, HTTP INFO được hạ; giữ timing/reason/status/quotaId công khai, không log document/provider body |

## Kiểm chứng

- Parser: `python -m pytest -q`, 100 tests PASS.
- Workflow: `npm test`, 34 tests tổng, 31 PASS, 3 integration/AWS tests SKIPPED; build PASS.
- Frontend: build/typecheck PASS; Playwright4 tests PASS (mock API, không phải cloud E2E).
- Cloud: read-only health/metadata, server-time recovery filter PASS; synthetic success2 lượt DOCX, quota failures ghi riêng. Fixture CV/Workflow/object/analysis/outbox chỉ thuộc IDs vừa tạo đã dọn; không xóa dữ liệu người dùng hoặc purge queue.

Artifacts: `services/4.document_parser-service/docs/parser-cloud-smoke.json`; lượt đầu14,579s ghi trong output phiên và báo cáo này, file JSON ban đầu được ghi đè bởi lượt9,516s trước khi đổi sang append. Không thêm lại số đo vào artifact như thể được script ghi ban đầu.

## Phạm vi và vòng rà soát

Source thay đổi trong Parser runtime, frontend documents, Workflow listener/state service và launcher/diagnostic scripts; config secret/DB schema không thay đổi. Tests liên quan dispatch/recovery/lease/catalog/quota/UI và atomic failure được thêm. Không rà sâu matcher/advisor/auth hoặc mọi tài liệu cũ.

Vòng1: trace intake→recovery→claim→process→finish→relay, sửa dispatch/recovery/catalog/UI. Vòng2: smoke phát hiện debounce ảnh hưởng retry, thêm countdown và reconcile cutoff. Vòng3: provider metadata xác nhận quota ngày, thêm permanent-failure branch và kiểm Java/Frontend. Không còn lỗi tái hiện ở các đường được unit tests kiểm tra; external quota và SLO toàn tập vẫn mở.

Skill invocations: logic-review methodology1; health/locate/explain/diff companion skills0 (thiếu tài liệu); manual trace/diff + unit/cloud verification thay thế, không giả nhận đã chạy đầy đủ bộ skill.

## Vận hành và giới hạn

```powershell
./scripts/start-workflow.ps1 -Restart
./scripts/start-parser.ps1 -RestartApi -RestartWorker
```

Hai launcher giữ logs trong .local, không mở cửa sổ; worker solo/concurrency1 phù hợp demo Windows hiện tại, không chứng minh10 phiên đều dưới15s. Không mở worker thứ hai vô tình. Debounce chỉ trong một API process, không phải reservation distributed; nhiều API replica vẫn có thể gửi duplicate nhưng atomic DB claim bảo vệ commit. Recovery giới hạn100 active workflows/50 jobs mỗi lượt phù hợp scope demo≤10. Worker solo không bảo đảm hard time limit như prefork; provider/file timeouts và lease vẫn cần theo dõi.

GET cancellation là reconciliation có điều kiện trên job cũ, không phát parse-success/failure giả. Completed result luôn giữ, kể cả Workflow sau đó failed ở Matching. Cache extraction chưa triển khai, không liên quan cache SDK/capability.

Cần quota Gemini được cấp lại hoặc cấu hình provider được người dùng lựa chọn trước khi xác minh PDF/CV thật và load10 phiên. Việc parse thành công dưới15s đã có bằng chứng cho hai fixture DOCX, chưa có bảo đảm chung cho mọi tài liệu hoặc mạng/provider bất kỳ.
