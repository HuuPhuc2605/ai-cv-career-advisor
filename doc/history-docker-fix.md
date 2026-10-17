# Logic Fix All — lỗi Docker và lịch sử, 2026-10-15

Phạm vi: readiness Parser, upload metadata lịch sử, launcher Docker và các API/UI đọc lịch sử liên quan; không audit toàn repository.

Nguyên nhân đã xác nhận: Supabase trả404/PGRST202 cho parser_history và matcher_history. UploadRepository.check_schema trước đây đòi RPC lịch sử nên /ready503 và Compose chặn Gateway/frontend. Giao diện có các route đọc lịch sử nhưng chưa có schema cloud để phục vụ.

Đã sửa: chỉ schema upload cốt lõi tham gia readiness; save_filename chỉ bỏ qua đúng404/PGRST202 khi migration đang thiếu, cảnh báo không chứa owner/filename. Permission, timeout và lỗi DB khác vẫn được báo. History API vẫn503 khi thiếu RPC, không fallback giả hoặc trả danh sách trống. Readiness log chỉ type/code; launcher in ps và log Parser khi thất bại. Cập nhật runbook để phản ánh rolling deployment.

Kiểm chứng: Parser127 tests PASS; build image PASS; restart Parser/worker PASS; /ready200; cả8 container healthy. git diff --check PASS. Không chạy Gemini hoặc upload CV thật. Không đổi lõi Matcher.

Chưa hoàn tất: áp Parser202610150007_history.sql rồi Matcher202610150004_history.sql vào Supabase. Chưa có kết nối SQL/management credential để agent tự áp dụng; người dùng đã được hỏi trạng thái SQL. Không tuyên bố history cloud đã sửa khi hai RPC còn404. Tải tệp PDF/DOCX gốc chưa nằm trong đặc tả lịch sử hiện tại; xem nội dung trích xuất/revision/matching dùng dữ liệu backend đã lưu.

Vòng kiểm tra: xác định lỗi bằng RPC trực tiếp → sửa targeted → unit/regression tests → build/restart → readiness và Compose healthy. Không có finding mới trong phạm vi sửa; thiếu migration cloud còn là điều kiện triển khai chưa đáp ứng.
