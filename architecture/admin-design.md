# Quản trị CVision AI

Ngày duyệt: 2026-10-19. Người dùng chọn phạm vi A và xác nhận thiết kế tích hợp các service hiện có.

## Phạm vi và giả định

Admin quản lý tài khoản, nghề/kỹ năng/quan hệ, JD mẫu, giám sát và nhật ký. User Service sở hữu quyền/trạng thái tài khoản; Matcher sở hữu danh mục và phiên bản nguồn; từng service sở hữu thống kê của mình. Frontend `/admin` chỉ gọi Gateway. Không đọc CV/chat, sửa consent, huấn luyện hay thay điểm lịch sử. Demo tối đa 10 người đồng thời, nhóm tự vận hành, chưa 24/7. Danh sách phân trang, request có timeout; một service lỗi không làm mất toàn bộ dashboard.

## Thiết kế thực hiện

- Quyền `user/admin` và trạng thái khóa lưu bảng bảo vệ, không lấy từ user_metadata. SQL RPC kiểm quyền mới ở mỗi thao tác; khóa và đổi quyền có khóa giao dịch bảo vệ Admin cuối cùng, cấm tự khóa. Bootstrap Admin đầu tiên bằng SQL vận hành rõ UUID, không API tự nâng quyền.
- Gateway kiểm trạng thái tài khoản trực tuyến với User Service trên mọi API đã xác thực; User Service cũng kiểm khi login/refresh/current. Fail closed khi không đọc được trạng thái; không cache quyền trong JWT. Service nghiệp vụ trực tiếp phải áp cùng kiểm tra trạng thái qua shared runtime hoặc middleware tương ứng.
- Quản trị tài khoản chỉ thông tin cơ bản; khóa ở bảng trạng thái là nguồn quyết định truy cập, không phụ thuộc việc token JWT hết hạn. Đổi quyền/khóa ghi audit cùng giao dịch SQL.
- Matcher tạo nháp nghề/JD với thông tin nguồn, ngôn ngữ, cấp độ, kỹ năng và yêu cầu có dẫn chứng. Duyệt rồi xuất bản mới đưa vào danh sách tham chiếu; thay đổi dùng phiên bản mới, ngừng sử dụng chỉ chặn lựa chọn mới. Kết quả cũ giữ snapshot/ID/version. Kỹ năng và quan hệ có validate, không xóa vật lý nguồn đã dùng.
- Mọi thay đổi yêu cầu phiên bản kỳ vọng để phát hiện sửa đồng thời. Audit theo owner, chỉ metadata thay đổi, không CV/chat/token. API nhật ký chỉ đọc, phân trang; tổng hợp qua Gateway/User không ghi chéo bảng.
- UI có 5 mục, tìm kiếm/phân trang, trạng thái nháp/duyệt/xuất bản/ngừng, xác nhận thao tác nhạy cảm và lý do; thành công sau server xác nhận. Giữ semantic tokens Stitch đã đối chiếu trong frontend/DESIGN.md.
- Health có timeout, thống kê tổng hợp trạng thái xử lý, không payload lỗi chứa dữ liệu cá nhân; không cho retry tùy ý hoặc sửa job qua màn hình này.

## Nhật ký quyết định

| Quyết định | Phương án khác | Lý do |
| --- | --- | --- |
| Tích hợp các service hiện có | Admin Service riêng/công cụ ngoài | Ownership rõ, giảm vận hành |
| Kiểm quyền/trạng thái trực tuyến | Chỉ claim JWT/UI guard | Khóa và thu hồi quyền có hiệu lực với token cũ |
| RPC giao dịch + audit cùng transaction | Ghi dữ liệu rồi log HTTP | Không bỏ sót audit và bảo vệ Admin cuối cùng khi concurrent |
| Phiên bản bất biến khi xuất bản | Sửa nguồn tại chỗ | Không đổi kết quả cũ |
| Không mặc định đọc CV/chat | Quyền toàn bộ dữ liệu | Giữ riêng tư, đủ mục tiêu vận hành |

## Kiểm chứng và triển khai

Kiểm thử anonymous/non-admin/forged metadata, khóa với token cũ, hai admin thay đổi đồng thời, stale version, publish thiếu nguồn, nguồn ngừng không dùng mới nhưng lịch sử giữ nguyên, audit rollback, dashboard partial failure, UI desktop/mobile sáng/tối. Dùng dữ liệu synthetic. Migration chuẩn bị và chạy ở PostgreSQL local; không tự áp cloud hay tạo Admin trên tài khoản thật. Runbook ghi thứ tự migration, bootstrap, deploy và probe trước sử dụng.

## Review độc lập

Skeptic: chấp nhận các phản biện 1–9. Quyết định cụ thể: kiểm trạng thái ở từng dependency HTTP; global advisory lock cho role/khóa và đọc lại actor trong transaction; tách `publication_status` khỏi review_status hiện có, migration đánh dấu approved cũ là published. Ngừng tham chiếu rút cả nhóm career+sourceKind khỏi lựa chọn mới, không fallback phiên bản cũ. Existing workflow pinned tiếp tục dùng snapshot approved/withdrawn, lịch sử không lookup tên skill mới. Bảo vệ DELETE snapshot, sync vận hành qua RPC có audit/actor. Nhật ký phân trang riêng theo owner để lỗi một nguồn hiển thị rõ, không gộp cursor không ổn định. Khóa chặn request kế tiếp, không hứa hủy job đã nhận hoặc thu hồi dữ liệu đã tải. Bootstrap/SQL có quyền DBA nằm ngoài quyền ứng dụng.

Constraint Guardian: chấp nhận hai điều kiện bắt buộc: SECURITY DEFINER cố định search_path, revoke PUBLIC/anon, RLS/grants chặn ghi trực tiếp quyền/trạng thái/audit; secret chỉ backend. Status-check/health có timeout hữu hạn, lỗi quyền fail closed; page size tối đa50 phía server, dashboard biểu thị từng nguồn lỗi.

User Advocate: chấp nhận. Confirmation inline có lý do, lỗi409 giữ form kèm tải lại, timeout mutation báo chưa xác định kết quả và yêu cầu tải lại trước thử tiếp. 403 xóa dữ liệu Admin đang hiển thị,503 là tạm lỗi; thống kê unavailable không hiện0. Confirmation khóa giải thích job đã nhận có thể tiếp tục. Nhật ký phân trang theo owner. Contract chi tiết: admin-api-contract.md.

Arbiter: APPROVED để triển khai. Đã tiếp nhận objections stale JWT/direct bypass/last-admin race/snapshot/withdraw/audit/partial failure bằng các quyết định trên; không còn objection mở. Kiểm chứng implementation và cloud rollout vẫn là bước riêng, approval thiết kế không phải bằng chứng test đã đạt.

## Console Admin độc lập — 2026-10-19

Admin đăng nhập hoặc khôi phục phiên tại trang chung được chuyển thẳng đến `/admin`.
`/admin/login` là cửa vào đăng nhập quản trị riêng; đăng xuất console trở về đường dẫn này.
AdminPage sở hữu sidebar, breadcrumb, menu điện thoại, theme và đăng xuất riêng;
không dựng sidebar CV, quảng bá hoặc chat của WorkspacePage. Năm đường dẫn:
`/admin`, `/admin/users`, `/admin/catalog`, `/admin/sample-jds`, `/admin/audit`.
Quyền lấy từ máy chủ trước khi chọn giao diện. Lỗi quyền có retry, 403 có màn hình
chặn; tài khoản thường truy cập đường dẫn Admin có lối về không gian CV.
Không tạo mật khẩu hay tài khoản Admin mới; giữ quyền server và API hiện có.
Giữ semantic tokens Stitch đã xác minh, sáng/tối, focus menu/Escape và deep link.
Kiểm chứng giao diện dùng dữ liệu giả lập; không thay thế nghiệm thu Supabase thật.
