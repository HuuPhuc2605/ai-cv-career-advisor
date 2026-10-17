# Sửa PROCESSING_ERROR khi parse PDF — 2026-10-17

Log worker Docker xác nhận DOWNLOAD, TEXT_EXTRACTION, LLM và SKILL_NORMALIZATION
thành công; COMMIT thất bại với SupabaseError qua nhiều lần retry. Văn bản PDF
của lượt lỗi có 4 ký tự NUL (U+0000); không ghi nội dung hoặc thông tin chủ sở hữu
vào báo cáo. NUL trong sourceSegments không được PostgreSQL JSONB chấp nhận.

Kiểm chứng bằng job/CV/Workflow giả lập trên Supabase: RPC finish với NUL trả
HTTP400/22P05 (unsupported Unicode escape sequence); transaction rollback, job
vẫn RUNNING và không tạo cv_analyses. Cùng job với U+FFFD thay NUL trả200/true.
Đã dọn các fixture tạo trong lượt kiểm tra; không sửa job/CV thật.

TextExtractor thay NUL bằng ký tự thay thế U+FFFD trước khi tạo citation bank,
gọi LLM và kiểm tra exact quote; áp dụng cả extract và extract_segments, PDF/DOCX.
Số ký tự, sourceId/location và tệp gốc giữ nguyên. Không loại ký tự sau khi kiểm
tra dẫn chứng, không đổi schema/event, migration, model hoặc secret.

Kiểm chứng: 128 pytest PASS trong Linux container với môi trường test cô lập;
ca hồi quy kiểm PDF chứa NUL/tiếng Việt, vị trí và citation qua LlmClient thật
với provider giả lập. Lần chạy đầu trong môi trường runtime có 5 lỗi do env
broker/internal token và thiếu thư mục scripts; chạy lại với env cô lập và đầy
đủ scripts đạt. Build image Parser thành công; triển khai lại API/worker Docker.

Giới hạn: chưa chạy lại lượt CV thật qua Gemini hoặc kiểm chứng browser E2E.
Lượt FAILED cũ giữ nguyên để bảo toàn lịch sử; cần tạo lượt trích xuất mới từ UI.
