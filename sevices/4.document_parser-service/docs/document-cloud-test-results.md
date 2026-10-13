# Kiểm thử tài liệu cloud — 2026-10-07

Phạm vi: PDF thật do người dùng chỉ định và đồng ý gửi tới Google Gemini; DOCX hoàn toàn giả lập có paragraph và bảng. Không lưu nội dung CV, prompt, dữ liệu extraction hoặc credentials vào báo cáo/Git. Đây là component integration, chưa phải E2E Workflow.

| Kiểm tra | Kết quả |
| --- | --- |
| File PDF cục bộ tồn tại, signature/size | PASS |
| S3 GetObject và checksum khớp PDF cục bộ | PASS |
| PDF extraction cục bộ | PASS: 1 source segment, 2403 ký tự |
| PDF S3 → extraction → Gemini → schema/evidence → normalization | PASS sau sửa: 18,33 giây; 1 education, 1 experience, 24 skills, 2 projects, 49 evidence, 1 source segment |
| DOCX giả lập: paragraph và bảng → S3 → Gemini → schema/evidence → normalization | PASS với cấu hình cuối: 5,99 giây; 6 evidence, 6 source segments |
| Dọn object DOCX test | PASS, chỉ xóa object ngẫu nhiên vừa tạo |
| Signature PDF không hợp lệ | PASS: bị từ chối cục bộ |
| Workflow outbox metadata | BLOCKED: HTTP404/PGRST205, workflow_outbox chưa có trong Data API |
| Workflow API → outbox → Parser consumer/worker → result DB/outbox → Workflow listener | NOT_RUN/BLOCKED; không giả lập bước này thành E2E PASS |
| Retry/crash/replay/duplicate trên cloud; 10 phiên, JD và xác nhận | NOT_RUN |

Lỗi phát hiện: Gemini trả skills là object thay vì string[]; dẫn chứng bị thay đổi khoảng trắng/nội dung. Cấu hình cuối dùng responseMimeType application/json + responseJsonSchema từ Pydantic, temperature0 và maxOutputTokens8192. Prompt nêu đúng kiểu skills và cung cấp citation bank gồm các substring nguyên văn. Validator vẫn chặn quote/sourceId không hợp lệ, không hạ kiểm tra dẫn chứng để làm test xanh. Component PASS không chứng minh mọi fact đều đúng hoặc kết quả LLM ổn định qua nhiều lượt.

Trong lần thử đầu có lỗi LLM_UNAVAILABLE retryable; các lần kế tiếp có LLM_RESPONSE_INVALID. Những kết quả này không được ghi thành result nghiệp vụ vì chạy process_document trực tiếp, không seed workflow/job và không gọi finish/relay. Không ghi đè CV metadata hoặc chuyển trạng thái workflow thật.

## Điều kiện tiếp tục E2E

Review và chạy [migration003 của Workflow](../../2.workflow-orchestrator/supabase/migrations/202610070003_runtime_outbox.sql). File có thay đổi trigger, constraint và quyền, cần chạy sau migration001/002 của Workflow trong đúng project; chưa được agent áp dụng. Không chỉ tạo một bảng trống vì trigger cũng chịu trách nhiệm enqueue event.

Sau đó khởi động lại worker Parser để nạp thay đổi provider/prompt, chạy API Parser8001 và Workflow8002, tạo test CV metadata với owner đúng và source s3://bucket/key trong dữ liệu test riêng. Không thay file_url trên bản CV thật để thử. Kiểm tra request phát qua workflow_outbox, job/result+outbox Parser, broker confirm và Workflow history; cleanup chỉ các test IDs đã tạo. API Workflow còn cần access token test hợp lệ.

Dòng `file cv=...` trong .env không phải tên biến dotenv hợp lệ; có thể chuyển thành comment hoặc dùng TEST_CV_REFERENCE=... (không được runtime đọc). Warning này không phải nguyên nhân lỗi LLM. Agent không sửa .env hoặc secret.

CV cục bộ ở root Service4 được bỏ qua bởi .gitignore; fixture giả lập trong tests vẫn có thể quản lý trong Git. Không commit CV đã được tracked từ trước nếu có.
