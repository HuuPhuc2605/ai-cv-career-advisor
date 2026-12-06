# Xác thực Supabase qua User Service

Ngày chốt: 2026-10-02. Người dùng xác nhận phạm vi và chọn phương án 1. Trạng thái: backend User Service đã triển khai và kiểm thử; frontend chưa tích hợp. Chưa áp dụng migration/cấu hình email OTP hoặc kiểm chứng E2E Supabase thực tế.

## Phạm vi

- Đăng ký họ tên/email/mật khẩu, xác minh email, đăng nhập, khôi phục mật khẩu, khôi phục phiên và đăng xuất thật.
- Xem/sửa họ tên, email chỉ đọc, đổi mật khẩu; consent huấn luyện riêng, mặc định tắt.
- Supabase Auth sở hữu danh tính, mật khẩu và xác minh email. User Service là lớp API; Supabase PostgreSQL giữ hồ sơ ứng dụng và consent. Luồng auth/tài khoản mới không dùng MySQL.
- Dùng UUID Supabase làm userId cho tài khoản mới; kiểm tra kiểu ID trong hợp đồng nghiệp vụ. Không tự di chuyển tài khoản cũ hoặc xóa database cũ.
- Frontend giữ giao diện và workspace demo. Xử lý CV/AI, xóa dữ liệu liên service, đổi email, OAuth và xóa tài khoản thật ngoài phạm vi lần này.

## Giả định và điểm cần kiểm chứng

Demo tối đa 10 người đồng thời, nhóm tự vận hành, chưa yêu cầu 24/7. Hiển thị trạng thái chờ và lỗi mạng, cho thử lại; thời gian gửi email phụ thuộc Supabase/SMTP, chưa cam kết độ trễ khi chưa đo. Ưu tiên triển khai frontend/API cùng origin qua proxy; deployment khác origin cần cấu hình allowlist và cookie tương ứng.

Cần thiết kế migration Supabase PostgreSQL, kiểm tra cấu hình xác nhận email/SMTP, mẫu email OTP và rate limit của Supabase. Không tự giả định mã luôn dài sáu chữ số hoặc email đã được gửi thành công. Tài khoản cũ chưa có chính sách di chuyển.

## Kiến trúc và phiên

Frontend → API Gateway/proxy → User Service → Supabase Auth và Supabase PostgreSQL. Gateway còn là thiết kế, nên môi trường phát triển cần proxy tới User Service; không tuyên bố Gateway đã chạy.

Access token chỉ ở bộ nhớ frontend. Refresh token chỉ ở cookie HttpOnly, Secure trên HTTPS; môi trường HTTP local có cấu hình phát triển riêng. API không trả refresh token trong JSON. Backend cấu hình SameSite và kiểm tra Origin/CSRF cho request dùng cookie; CORS không dùng wildcard với credentials. Không ghi token/mật khẩu/OTP vào log.

JWT được kiểm tra chữ ký, issuer, audience và hạn sử dụng qua JWKS; ánh xạ subject tới userId ứng dụng ở backend. Thao tác tài khoản nhạy cảm cần xác thực phù hợp với trạng thái hiện tại trên Supabase, không tin metadata hay ID client gửi. JWT đã phát hành có thể còn hiệu lực tới hết hạn sau logout; không hứa thu hồi tức thời mọi access token.

Client Supabase của mỗi phiên/request không dùng chung trạng thái đăng nhập giữa người dùng. Secret chỉ nằm ở cấu hình backend nếu thao tác quản trị thực sự cần; luồng auth thông thường dùng publishable key. Không lưu key thật trong tài liệu, Git hoặc biến Vite chứa secret.

## Hồ sơ và consent

Bảng `profiles`: `id` UUID, khóa chính tham chiếu `auth.users(id)`, `full_name`, `created_at`, `updated_at`. Email lấy từ Supabase Auth.

Bảng `training_consents`: `user_id` UUID, khóa chính tham chiếu `auth.users(id)`, `granted` mặc định false, `updated_at`. Không có bản ghi nghĩa là chưa đồng ý. User Service sở hữu ghi hai bảng này.

Bật RLS; chỉ người dùng đã xác thực được đọc/tạo/cập nhật bản ghi có ID bằng `auth.uid()`. Policy cập nhật có cả USING và WITH CHECK; không cấp quyền anonymous. Backend dùng JWT người dùng để RLS có hiệu lực; admin client nếu cần phải tách riêng và kiểm tra ownership.

Cung cấp migration SQL có thể xem xét, chưa tự chạy trên project thật. Bỏ repository, dependency và cấu hình MySQL khỏi User Service khi triển khai. Các service CV/AI vẫn giữ phạm vi đã chốt.

## Luồng và lỗi

Đăng ký → chờ xác minh email → xác minh → đăng nhập → workspace. Gửi lại xác minh có rate limit và phản hồi từ server. Khôi phục mật khẩu dùng cơ chế Supabase phù hợp với mẫu email đã cấu hình; phiên recovery không được coi là đăng nhập bình thường trước khi hoàn tất đặt mật khẩu.

Khởi động frontend kiểm tra phiên bằng API refresh/session trước khi hiện nội dung được bảo vệ. Request đồng thời dùng chung một tác vụ refresh; request gốc thử lại tối đa một lần, không refresh lặp trên login/refresh. Mutation không tự retry nếu chưa có bảo đảm idempotency.

Tạo hồ sơ Supabase PostgreSQL theo subject đã xác thực bằng thao tác idempotent và khóa chính UUID. Auth thành công nhưng lưu hồ sơ lỗi không báo hồ sơ đã sẵn sàng; lần thử lại hoàn tất hồ sơ mà không tạo tài khoản trùng. Mật khẩu chỉ do Supabase Auth quản lý.

Logout gọi backend xóa cookie và thu hồi phiên phù hợp; frontend xóa session/cache, đóng stream. Mất mạng không báo thu hồi server thành công. Lỗi API thật không fallback sang demo. Consent và họ tên chỉ báo đã lưu sau khi Supabase PostgreSQL xác nhận; consent không dùng user metadata làm nguồn chuẩn.

## Kiểm thử và nghiệm thu

Mock Supabase Auth/PostgreSQL cho đăng ký, xác minh hết hạn/sai mã, gửi lại bị giới hạn, sai mật khẩu, recovery, refresh đồng thời, cookie và CSRF, JWT sai issuer/hết hạn, logout lỗi mạng, cập nhật hồ sơ/consent và lỗi lưu hồ sơ. Kiểm tra RLS, người dùng không sửa hồ sơ người khác, không rò phiên qua client dùng chung.

Frontend chạy typecheck/build và kiểm thử auth cần thiết; kiểm tra label, focus, nút chờ, lỗi form, reload và đổi tài khoản. E2E với tài khoản giả lập trên Supabase chỉ báo đạt sau khi chạy thực tế. Không tạo tài khoản thử hoặc gửi email trong giai đoạn thiết kế.

## Nhật ký quyết định

| Quyết định | Phương án khác | Lý do |
| --- | --- | --- |
| User Service kết nối Supabase Auth | Frontend gọi trực tiếp; chỉ chuyển database | Giữ API backend và refresh HttpOnly đã chốt |
| Supabase PostgreSQL giữ hồ sơ và consent | Giữ MySQL | Người dùng yêu cầu chuyển hoàn toàn auth/tài khoản sang Supabase |
| Supabase quản lý mật khẩu và xác minh | Giữ OTP/JWT tự quản lý | Tránh hai nguồn xác thực cạnh tranh |
| Không tự di chuyển tài khoản cũ | Migration tự động | Chưa có chính sách ánh xạ và xác minh |
| CV/AI và xóa dữ liệu vẫn demo | Tích hợp toàn bộ nghiệp vụ | Tập trung hoàn thiện auth và tài khoản đơn giản |

## Kế hoạch triển khai

1. Đối chiếu hợp đồng/schema; bổ sung cấu hình mẫu và migration có thể xem xét, không tự chạy trên dữ liệu thật.
2. Thay repository MySQL bằng Supabase PostgreSQL, bỏ dependency/cấu hình MySQL; tích hợp Supabase Auth, identity/hồ sơ, cookie và bảo vệ API tài khoản; cập nhật hợp đồng.
3. Thêm client/session frontend, nối form auth và tài khoản, giữ demo rõ ràng; cấu hình proxy phát triển.
4. Chạy kiểm thử phù hợp và build, đồng bộ hướng dẫn cấu hình; báo riêng phần chưa kiểm chứng trên Supabase.


## User Service Supabase — triển khai backend ngày 2026-10-02

`services/3.user-service` đã chuyển auth và tài khoản sang Supabase Auth/PostgreSQL, bỏ MySQL/Redis/OTP-JWT tự quản lý và AWS avatar. Đã có đăng ký/xác minh/gửi lại, login, recovery, đổi mật khẩu, refresh/session qua cookie HttpOnly, logout local, hồ sơ và consent dùng UUID/RLS. API yêu cầu header chống CSRF và Origin allowlist; refresh token không trả trong JSON. Frontend chưa tích hợp.

Migration và hướng dẫn: [User Service Supabase](../services/3.user-service/docs/supabase-setup.md). 23 kiểm thử backend mock/JWKS ký thật đạt; health 200 và Compose config hợp lệ. JWKS project thực tế là ES256. Kiểm tra chỉ đọc profiles/training_consents trả PGRST205: chưa sẵn sàng trong schema cache. Chưa áp dụng migration, cấu hình email OTP hoặc chạy E2E trên Supabase thật. Docker daemon chưa chạy nên chưa build/run image. Không tự di chuyển hoặc xóa database cũ.

## Tích hợp demo local ngày 2026-10-03

Frontend đã gọi User Service thật qua Vite proxy /auth và /health ở 127.0.0.1:5173 → 127.0.0.1:3001. Có đăng ký/xác minh/gửi lại/login/recovery, khôi phục phiên cookie khi reload, logout, sửa tên, consent và đổi mật khẩu. Access token chỉ ở bộ nhớ; request đồng thời refresh dùng chung, thử lại tối đa một lần; đổi mật khẩu không tự retry. CV/AI/chat/phiên bản vẫn demo riêng, không fallback API lỗi sang dữ liệu giả.

Hướng dẫn: frontend/docs/local-demo.md; launcher: scripts/start-demo.ps1; User Service có npm run doctor chỉ đọc cấu hình. Đã chuẩn bị migration và hai mẫu email OTP. 10 test frontend và 23 test backend đạt, frontend build đạt; frontend/proxy health HTTP 200, session không cookie 401, thiếu CSRF 403. Chưa có trình duyệt điều khiển để kiểm tra UI/E2E. Supabase Auth/JWKS hoạt động nhưng profiles/training_consents chưa có trong schema cache, người dùng xác nhận chưa cấu hình Supabase; chưa áp dụng migration hoặc sửa email templates và chưa kiểm chứng tài khoản thật.
