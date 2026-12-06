# Lịch sử tài liệu và matching — 2026-10-15

Mục Lịch sử dành cho tài khoản đã đăng nhập, hai tab Tài liệu CV/JD và Kết quả đối chiếu. List phân trang20 mục qua API Gateway, có lọc trạng thái/loại/mode và tìm theo tên tài liệu. JSON đầy đủ chỉ tải khi mở chi tiết. State/token/nội dung chỉ trong bộ nhớ và được xóa khi đổi tài khoản; không lưu vào localStorage. Reload lấy lại từ backend.

Tài liệu mở đúng extraction jobId/attempt đã chọn, có các lần trích xuất phân trang và trạng thái Đang xem/aria-pressed. Nội dung hiển thị là extraction gốc; latest saved revision riêng cho Tiếp tục với CV này. Revision confirmed nạp lại không tạo bản mới, sửa mới tạo revision; JD riêng hiện cho xem, dùng lại cặp CV/JD từ lịch sử matching. Tài liệu chưa có result chỉ xem metadata, không tự dispatch workflow.

Matching mở taskId exact, đọc CV/JD revision gốc để validate evidence; giữ scoreVersion và source snapshot nếu có. Superseded vẫn xem điểm/dẫn chứng cũ, có cảnh báo và không cho tiếp tục từ bản cũ. Đối chiếu mới là nút có chủ đích nạp tài liệu vào workspace, người dùng xác nhận mục tiêu và chạy; chỉ xem không POST/AI. Không tự chọn career hiện tại thay snapshot cũ. Metadata language/date thiếu không bịa, UI ẩn unknown hoặc ghi chưa rõ.

Thiết kế tiếp nối Alexandria/Stitch: headline serif, bảng dòng/card, icon tài liệu/lịch sử, badge chữ, filter và detail tách rõ. Dùng semantic tokens/theme hiện có. Hỗ trợ1440/390px, sáng/tối, keyboard; không thêm dependency. Display name upload gửi qua header encode, query vẫn tên chung để tránh tên gốc ở access-log URL.

Kiểm chứng: Parser122, Matcher56, Gateway5, frontend15 tests PASS; frontend build PASS. SQL PostgreSQL16 thật trong database history_test riêng: migration/owner/cursor tie/exact job/revision/superseded/deletion/tombstone/grant PASS. Browser toàn bộ21 cases PASS (22,2s), bao gồm history sau UX fixes và hai mode matching. API mock synthetic; cloud chưa nghiệm thu khi migrations chưa được người dùng áp dụng. Ảnh tại `.local/ui-review/history`. Judge độc lập đã chỉ ra selected extraction chưa rõ/raw English/inline action/UNKNOWN; đã sửa và rerender, bản final audit ghi trong báo cáo hoàn tất.

Vận hành và giới hạn: `../../services/4.document_parser-service/docs/history.md`. Chưa xóa lẻ, download file gốc, so sánh score khác rubric hoặc benchmark p95/10phiên.
