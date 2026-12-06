# Kế hoạch lịch sử trích xuất và matching

Ngày: 2026-10-15. Người dùng xác nhận bao gồm cả CV/JD đã trích xuất và kết quả matching, sau đó yêu cầu triển khai. Code/API/UI và migrations đã chuẩn bị, SQL local/tests đã qua; rollout cloud chờ áp SQL. Runbook: `services/4.document_parser-service/docs/history.md`, UI/audit: `frontend/docs/history.md`.

## Phạm vi và quyết định kiến trúc

Một mục **Lịch sử** trong workspace, hai tab **Tài liệu** và **Đối chiếu**. Parser (Service4) sở hữu tài liệu, kết quả trích xuất và revision; Matcher (Service5) sở hữu kết quả matching; Workflow (Service2) giữ trạng thái/attempt/liên kết đầu vào. PostgreSQL Supabase lưu dữ liệu, S3 giữ file gốc. Gateway chỉ routing; frontend ghép màn hình, không tạo database lịch sử riêng.

Chọn tận dụng dữ liệu đã lưu + API liệt kê/đọc chi tiết theo owner. Hai lựa chọn chưa dùng: Service2 gom mọi kết quả (sao chép dữ liệu, tăng đồng bộ); service lịch sử riêng (thêm vận hành/eventual consistency chưa cần cho demo). Không ghi chéo bảng owner, dù các service cùng Supabase project.

Tài liệu: tên tệp, CV/JD, ngày tải, trạng thái, ngày trích xuất; mở JSON/tóm tắt cũ, tiếp tục kiểm tra/xác nhận. Đối chiếu: thời điểm, CV, JD/nghề mục tiêu, trạng thái, điểm khi thành công; mở đúng kết quả/nguồn/phiên bản/rubric của lượt đó. Mở lịch sử không chạy lại Gemini/E5; chạy lại là thao tác riêng qua Workflow, tạo identity mới và không ghi đè lịch sử.

Giả định cần giữ khi triển khai: tối đa10 người đồng thời; lưu qua đăng xuất, không tự hết hạn trong bản đầu; chỉ chủ sở hữu truy cập; không training mặc định. Danh sách20 mục/trang, tối đa50, mới nhất trước theo `(createdAt,id)` và cursor; chỉ trả metadata, tải JSON khi mở. Mục tiêu đề xuất API danh sách p95≤1s ở10 phiên warm, đo riêng khỏi extraction, chưa bảo đảm. Service lỗi giữ dữ liệu đã tải, cho retry, không fallback dữ liệu giả.

Chưa gồm: tìm toàn văn trong CV, so sánh điểm giữa rubric khác nhau, tải file gốc qua URL công khai, phục hồi job tự động khi mở trang, xóa lẻ tài liệu/kết quả. Xóa tài khoản hiện có vẫn phải dọn lịch sử; xóa lẻ cần thiết kế riêng quan hệ phụ thuộc/tombstone trước khi thêm nút.

## Công việc và kiểm chứng

- [ ] **1. Chốt contract và rà schema thật:** kiểm tra `cvs`, `parser_jobs`, `parser_revisions`, `cv_analyses`, `workflow_jd_inputs`, `matcher_jd_runs` cùng RPC đọc/xóa. → Lập mapping owner/ID/trạng thái; xác định dữ liệu đã có và thiếu, không tự áp `data.sql`.
- [ ] **2. Metadata và migration tương thích:** bổ sung tên tệp hiển thị do Parser sở hữu (frontend hiện gửi `cv.pdf`/`jd.pdf`, không giữ tên gốc); bổ sung index owner/time/id và metadata mục tiêu lịch sử nếu thiếu. Tên chỉ là metadata, không dùng làm S3 key. → Upload replay/dedup giữ ID, không ghi đè metadata lịch sử; dữ liệu cũ dùng tên thay thế, không bịa tên gốc. SQL phải review trước áp dụng.
- [ ] **3. API lịch sử Parser:** đề xuất `GET /documents?type=&status=&q=&cursor=&limit=`, `GET /documents/{id}/extractions`, `GET /documents/{id}/extractions/{jobId}`, `GET /documents/revisions/{revisionId}`. → Owner filter phía server, đọc đúng job/revision/attempt cũ, dữ liệu đã xóa không xuất hiện; giữ GET latest hiện tại tương thích. Không dùng latest để mở một extraction lịch sử.
- [ ] **4. API lịch sử Matcher:** đề xuất `GET /matches?mode=&status=&cursor=&limit=`; giữ `GET /matches/{taskId}` và mở rộng contract lịch sử khi cần. → Đọc owner-bound inputs/revision gốc, scoreVersion/model/catalog version cũ; lượt superseded chỉ xem, không áp sang revision mới. Kiểm tra RPC hiện tại có chặn lịch sử khi superseded/deleted và xử lý nhất quán; chưa có run dùng Workflow để trả trạng thái nếu contract cho phép.
- [ ] **5. Gateway và frontend API:** allowlist route GET cụ thể, typed validation cho list/cursor/detail, tránh route tĩnh bị `/{id}` bắt nhầm. → Anonymous401, owner khác404, tham số giới hạn hợp lệ; logout/đổi user xóa state cá nhân, không lưu nội dung CV/token vào localStorage.
- [ ] **6. Giao diện Lịch sử:** thêm navigation/tab, list phân trang/lọc CV–JD/trạng thái và tìm theo tên; matching lọc mode/trạng thái. Tái dùng summary/review/results, hiển thị cảnh báo kết quả cũ, phân biệt extraction COMPLETED và revision confirmed. → Reload vẫn truy cập được lịch sử; empty/loading/error/retry/mobile/dark có trạng thái rõ, không preload toàn JSON.
- [ ] **7. Tiếp tục và chạy lại có chủ đích:** từ tài liệu cũ nạp đúng job/revision; xác nhận đã lưu không tạo revision thừa khi chỉ xem, sửa tạo revision mới. Matching mới dùng revision hợp lệ và requestId mới, giữ replay khi mạng lỗi. → Không gọi LLM/E5 khi mở lại; sửa input vô hiệu kết quả đang dùng; bản superseded không được gửi match mới trái policy hiện có.
- [ ] **8. Verification cuối và rollout:** Parser/Matcher/Gateway tests, Workflow tests nếu sửa, frontend build/unit và browser trace; integration Supabase/broker bằng fixtures synthetic, dọn đúng IDs. → Hai mode, phân trang trùng timestamp, retry/attempt, superseded, thiếu đầu vào, xóa tài khoản/job muộn, quyền owner, reload và10 phiên; ghi PASS/FAIL/BLOCKED cùng latency. Review/áp migration → deploy backend/Gateway tương thích → frontend; không đánh dấu cloud PASS từ mock.

Thứ tự: **1 → 2 → (3,4) → 5 → 6 → 7 → 8**. Có thể làm API Parser/Matcher độc lập sau contract; không yêu cầu thêm agent. Hoàn tất khi người dùng đăng nhập lại xem được đúng tài liệu và matching đã lưu, không mất provenance, không chạy lại AI và không đọc được dữ liệu tài khoản khác.
