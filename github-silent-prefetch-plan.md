# Đọc trước repo sau 3 giây

Người dùng đã chọn A: cho bấm sớm, đọc trước âm thầm sau 3 giây lựa chọn ổn định.
Không hiển thị trạng thái đọc trước; chỉ hiển thị tiến độ sau khi bấm. Giữ giới hạn
3 repo, quyền chủ sở hữu, SHA và kiểm tra nguồn. Mục tiêu dưới 3 giây cho lượt đã
chuẩn bị; lượt bấm sớm hoặc GitHub chậm tiếp tục cùng job, không giả báo REVIEW.

- [x] Tách bộ điều phối đọc trước theo lựa chọn/phiên; debounce và gộp request.
- [x] Kiểm tra quyền, connection generation và HEAD khi nhận lại job đọc trước.
- [x] Nối UI, bỏ refresh bootstrap sau create; xử lý đổi chọn, lỗi, xóa, unmount.
- [x] Đồng bộ contract/context và ghi quyết định: debounce thay đọc ngay/toàn bộ;
      giữ durable job hiện tại thay thêm hàng đợi/cache bằng chứng riêng.
- [x] Kiểm thử debounce/reuse/race/retry/freshness; typecheck/build và đo browser
      giả lập cold/warm, ghi rõ giới hạn phép đo trước rollout local.

Job đã gửi có thể hoàn tất và xuất hiện trong lịch sử dù người dùng đổi lựa chọn.
Không tự xóa job như vậy vì lịch sử/xóa dẫn xuất dùng luồng xác nhận hiện tại.
Không tự gửi Gemini hoặc tự tạo CV khi đọc trước. Quy mô demo <=10 người, nhóm
tự bảo trì, không thêm dịch vụ. Không hứa latency mạng bên ngoài luôn dưới 3 giây.
