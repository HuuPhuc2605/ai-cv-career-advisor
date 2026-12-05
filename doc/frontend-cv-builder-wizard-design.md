# Thiết kế wizard frontend CV, GitHub và PDF

Ngày xác nhận: 2026-12-05
Trạng thái: Đã được người dùng xác nhận, sẵn sàng triển khai

## Phạm vi

Thiết kế lại frontend theo hướng tối giản, chỉ thay đổi cách điều hướng và hiển thị. Không thay đổi API, service, database, quyền sở hữu dữ liệu, pipeline GitHub, evidence, draft hoặc PDF.

## Cấu trúc điều hướng

Sidebar giữ bốn khu vực:

1. **CV, Đối chiếu & Bằng chứng**: xem CV đã trích xuất, chọn JD/nghề mục tiêu, chạy đối chiếu và xem bằng chứng. Khu vực upload chỉ còn là trạng thái khởi tạo khi chưa có CV, không chiếm màn hình của CV đã sẵn sàng.
2. **GitHub, CV & Tạo PDF**: wizard ba bước để thu thập repo/CV, xác nhận evidence và duyệt/xuất hồ sơ.
3. **Lịch sử tư vấn AI**: có hai tab độc lập: lịch sử CV/lượt đối chiếu và các phiên tư vấn AI.
4. **Tài khoản & dữ liệu**: có hai tab độc lập: hồ sơ tài khoản và chính sách & dữ liệu để người dùng đọc/duyệt.

Không còn mục điều hướng riêng cho “CV của tôi” hoặc “GitHub và CV”.

## Wizard GitHub, CV & Tạo PDF

Sử dụng một route và một trạng thái UI `activeStep`, không tạo route backend mới.

Ba bước là ba tab nội bộ, mỗi lần chỉ hiển thị đúng một tab; không xếp các bước thành các khối trên cùng một màn hình.

### Bước 1 — Repo và CV đầu vào

- Chọn CV đầu vào.
- Chọn và đọc repository GitHub.
- Hiển thị trạng thái đọc và lỗi theo từng thao tác.
- Chỉ cho phép chuyển tiếp khi CV và dữ liệu repo cần thiết đã sẵn sàng.

### Bước 2 — Xác nhận bằng chứng và thông tin

- Hiển thị evidence theo repository/nhóm.
- Chọn kỹ năng và mức độ xác nhận.
- Nhập thông tin hồ sơ bổ sung.
- Có nút quay lại bước 1 và tiếp tục bước 3.

### Bước 3 — Xác nhận hồ sơ và xuất PDF

- Hiển thị preview hồ sơ toàn màn hình.
- Giữ các chức năng chỉnh sửa profile hiện tại.
- Đặt duyệt hồ sơ và xuất PDF trong cùng khu vực.
- Hiển thị trạng thái biên soạn/export và cho phép xem/tải PDF hoàn tất.
- Có nút quay lại bước 2.

Thanh tab phía trên hiển thị: `1. Repo và CV đầu vào | 2. Xác nhận bằng chứng và thông tin | 3. Thiết kế hồ sơ và tạo PDF`.

## Component và trạng thái

Phần hiển thị được cô lập theo ba tab trong builder hiện tại; logic API hiện tại được tái sử dụng, không tạo API mới.

Trạng thái chính gồm `activeStep`, `busy`, `notice/error` và dữ liệu draft/evidence/profile hiện có. Request lỗi giữ nguyên bước và dữ liệu, không fallback sang dữ liệu mẫu. Khi refresh, frontend suy ra bước từ dữ liệu server: chưa có evidence về bước 1, evidence chưa hoàn tất về bước 2, hồ sơ đủ/draft sẵn sàng về bước 3.

## Giao diện và kiểm thử

- Mỗi lần chỉ hiển thị một bước chính.
- Giữ semantic token, typography, responsive layout và accessibility hiện tại.
- Nút quay lại giữ nguyên dữ liệu đã nhập/chọn.
- Kiểm tra sidebar, điều kiện chuyển bước, refresh, loading, lỗi API, job export, desktop và mobile.
- Không thay đổi nội dung CV, evidence, tài khoản hoặc dữ liệu lịch sử.

## Giả định phi chức năng

- Quy mô và mục tiêu hiệu năng giữ nguyên hệ thống hiện tại; frontend không thêm request ngoài các API đang có.
- Token, CV, evidence và dữ liệu cá nhân tiếp tục nằm trong cơ chế lưu trữ hiện tại; không đưa vào localStorage.
- Backend giữ trách nhiệm xác thực, ownership, approval/version và tính đúng đắn của PDF.
- Mã frontend vẫn do cấu trúc feature hiện tại sở hữu; không tạo service mới.

## Decision log

| Quyết định | Lựa chọn | Lý do |
|---|---|---|
| Điều hướng | Gộp CV, đối chiếu, bằng chứng | Giảm mục trùng lặp và giữ cùng luồng tài liệu |
| Điều hướng | Gộp GitHub, CV, PDF | Phản ánh đúng quy trình tạo CV |
| Lịch sử/tài khoản | Giữ riêng | Đây là dữ liệu và thao tác độc lập với wizard |
| Wizard | Một route, đổi `activeStep` nội bộ | Ít ảnh hưởng API, dễ quay lại và giữ trạng thái |
| Hiển thị | Một bước mỗi lần | Giảm chiều dài trang và tập trung thao tác |
| Phạm vi | Chỉ frontend | Giữ nguyên service/API/backend đã hoạt động |
