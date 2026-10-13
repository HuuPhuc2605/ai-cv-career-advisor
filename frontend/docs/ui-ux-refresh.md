# Cập nhật giao diện CV — 2026-10-12

Tác vụ chính: người dùng đã đăng nhập chọn PDF/DOCX, tải lên, theo dõi trích xuất và kiểm tra dữ liệu CV. Giữ React/TypeScript/Vite, màu tím và luồng API hiện có.

## Thay đổi

- Vùng chọn/kéo thả một CV, giới hạn định dạng/dung lượng, bỏ chọn hoặc đổi tệp. Khóa thao tác khi đang gửi/xử lý.
- Ba bước phản ánh dữ liệu thực; thông báo thành công/lỗi rõ, không hiển thị phần trăm tiến độ giả.
- Kết quả chia kỹ năng, học vấn, kinh nghiệm và dự án. JSON đầy đủ nằm trong phần mở rộng và có nút tải xuống.
- Điều hướng tài khoản thật tập trung vào trích xuất và tài khoản. Chuyển trang tài khoản rồi quay lại giữ phiên trích xuất; đăng xuất vẫn xóa dữ liệu trong bộ nhớ.
- Bố cục thích ứng, giao diện sáng/tối; trên điện thoại hướng dẫn nằm sau trạng thái và kết quả. Nút đổi giao diện nằm trong thanh đầu trang.

## Kiểm chứng

Build production đạt; 12 kiểm thử logic và 6 kiểm thử Playwright đạt. Playwright chạy Edge ở 1440px/390px, trace tải CV, loading, thành công, JSON mở rộng, download, bỏ chọn, định dạng sai, lỗi upload, workflow failed/retry và quota. Kiểm tra không tràn ngang, skip-link ẩn mặc định và hiện khi focus.

Ảnh trước/sau tại `.local/ui-review/before` và `.local/ui-review/after` ở gốc repository. Dùng dữ liệu tổng hợp và API giả lập, không gửi CV thật hoặc gọi Gemini. Thời gian trong ảnh là thời gian fixture, không chứng minh mục tiêu Parser dưới 15 giây.

Judge độc lập đọc ảnh render và đánh giá 10 heuristic Nielsen. Vòng đầu phát hiện vấn đề thuật ngữ kỹ thuật, JSON khó đọc, CTA sau thành công, tràn ngang và nút nổi. Vòng sau phát hiện hướng dẫn mobile đẩy kết quả quá xa; đã sửa và chụp lại. Chưa thực hiện khảo sát người dùng hoặc chứng nhận WCAG.

Vòng đánh giá cuối: không còn blocker/major quan sát được; 10 heuristic đạt trong trace được kiểm tra. Bỏ transition skip-link để trạng thái focus/blur đổi ngay, tránh ảnh chụp giữa hiệu ứng chuyển cảnh.

## Áp dụng mẫu Stitch

Đã nhận bản ZIP, đối chiếu HTML và ảnh gốc. Bảng màu/typography được ghi trong `../DESIGN.md`; stylesheet `stitch.css` áp dụng sau workspace. Màu chính #094CB2, gradient #3366CC, nền #FAF9FA, tiêu đề Noto Serif. Giữ tên CViva và hợp đồng API. Thêm phân biệt luồng thật/demo tại landing; đưa theme toggle vào header landing và topbar login.

Build và 8 E2E cuối đạt: thêm landing/login desktop/mobile và chờ theme ổn định trước ảnh dark. Ảnh mới ở `.local/ui-review/stitch`. Judge độc lập đánh giá lại 10 heuristic; các vấn đề đã ghi nhận về dark transition, nút theme che landing và bố cục login đã được sửa và kiểm tra trên ảnh mới. Không còn lỗi đã ghi nhận trong phạm vi audit.

Tương phản tính theo luminance sRGB: chữ trắng trên hai đầu gradient CTA 7.81:1/5.37:1; chữ phụ trên nền sáng 8.93:1, nền card tối 9.91:1. Đây là kiểm tra các cặp màu chính, không phải chứng nhận WCAG toàn ứng dụng. E2E dùng API giả lập và tài liệu tổng hợp.
