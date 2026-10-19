# Console Admin độc lập

Admin đăng nhập từ trang chung được chuyển đến `/admin`; cửa vào riêng là
`/admin/login`. Console có năm mục và sidebar riêng, không dựng các tính năng CV
hay chat của người dùng. Tài khoản thường vẫn dùng WorkspacePage.

Quyền được xác minh trước khi chọn giao diện. Lỗi kiểm tra quyền có nút thử lại;
không tự suy ra vai trò người dùng. 403 xóa dữ liệu quản trị đang hiển thị.
Đăng xuất quay về đăng nhập quản trị; đường dẫn con được giữ khi tải lại trang.

## Đánh giá UX độc lập

Judge `admin_ux_review` không tham gia xây UI. Đã xem ảnh render thực tế ở 1440px
và 390px, sáng/tối; trace xem tổng quan → tài khoản → xác nhận khóa → nhật ký.
Ảnh synthetic lưu trong `.local/admin-separated/` và `.local/admin/screenshots/`.

| Heuristic | Finding (located) | Severity | Fix |
| --- | --- | --- | --- |
| System status | Badge health cạnh lỗi thống kê dễ hiểu nhầm | Minor | Đổi thành Có phản hồi |
| Real world | Audit dùng mã thao tác và UUID | Minor còn lại | Giữ mã chính xác phục vụ tra cứu |
| Control/freedom | Hủy xác nhận, đăng xuất, Escape menu | Pass | Giữ |
| Consistency | Sidebar, breadcrumb và theme nhất quán | Pass | Giữ |
| Error prevention | Email đối tượng, lý do, busy và tải lại khi kết quả chưa rõ | Pass | Giữ |
| Recognition | Năm mục rõ, email trong xác nhận | Pass | Giữ |
| Efficiency | Deep link, tìm kiếm, phân trang | Pass | Giữ |
| Minimalism | H1/H2 lặp ở tài khoản và audit | Minor | Đổi H2 thành danh sách/thao tác gần đây |
| Error recovery | Retry quyền; thu hồi quyền xóa dữ liệu | Pass qua test | Giữ |
| Help | Placeholder lý do lệch ngữ cảnh khóa tài khoản | Minor | Đổi thành lý do trung tính |
| Krug | Nhãn điều hướng rõ nghĩa | Pass | Giữ |
| Fitts/transit | Bảng mobile cuộn ngang | Minor | Thêm gợi ý vuốt ngang; xác nhận giữ email |
| Gesture discovery | Bảng cần dấu hiệu cuộn | Minor | Thêm gợi ý |
| Visual weight | Dữ liệu và tác vụ là vùng chính | Pass | Giữ |
| Progressive disclosure | Chi tiết nhật ký/tiêu chí chỉ mở khi cần | Pass | Giữ |
| Tooltip timing | Không có tooltip tùy biến | N/A | — |
| Scroll restore | Lưu vị trí theo path | Chưa kiểm chứng bằng assertion | Không kết luận từ ảnh |
| Submit idempotency | Disable và expectedVersion; create chưa có server dedupe | Hạn chế có trước scope | Không coi disable nút là idempotency |

Judge đã xem lại ảnh sau sửa: overview, confirmation, saved và mobile menu đã mở
hoàn toàn. Không còn blocker/major trong scope. Badge, placeholder, heading và
feedback sau lưu đạt; cuộn ngang bảng và mã action còn là minor chấp nhận được.
Browser mock không chứng minh Supabase hoặc tài khoản Admin thật đã được cấu hình.

## Kiểm tra

Chạy trong `frontend`: `npm test`, `npm run build`, `npm run test:e2e -- --workers=2`.
Các fixture user khai báo vai trò user rõ ràng; fixture Admin giữ backend contract.
Bao gồm login/restore, deep link/reload, user bị chặn, retry quyền, logout, mobile
Escape/focus, sáng/tối, khóa/audit, JD nháp/duyệt/xuất bản/ngừng và thu hồi quyền.
Kết quả: 15 unit, production build và 47 browser tests đạt; 6 Admin tests chạy lại
đạt sau bổ sung chờ drawer kết thúc animation trước khi chụp ảnh. Frontend Docker
được build/cập nhật riêng; `/health` và `/admin/login` trả 200, browser thật mở
được giao diện đăng nhập quản trị trên cổng 8080.

Skill implement yêu cầu `/review`; không tìm thấy SKILL.md tương ứng ở hai thư mục
skills cục bộ. Thay thế bằng đọc diff và review độc lập cùng audit UX trên artifact.
