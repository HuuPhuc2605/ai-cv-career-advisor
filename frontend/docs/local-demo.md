# Demo local với tài khoản Supabase

## Real upload/JSON flow (2026-10-07)

See [complete local runbook](../../LOCAL_DEMO_README.md). Authenticated UI now uses real Gateway/User/Workflow/Parser APIs; public samples remain labeled. Apply Parser migrations 003/004, restart API/worker, and verify readiness before demo. Historical test/dependency notes below are not the latest deployment status.


Ngày kiểm tra: 2026-10-03. Frontend/auth/account đã tích hợp. CV, AI, chat, phiên bản và xuất PDF vẫn dùng dữ liệu mẫu. Không upload CV thật lên backend trong demo này.

## 1. Chuẩn bị project Supabase một lần

Mở project của bạn trong Supabase Dashboard.

1. SQL Editor → New query: sao chép toàn bộ `services/3.user-service/supabase/migrations/202610020001_profiles_consents.sql`, chạy một lần. Migration tạo `profiles`, `training_consents` và RLS. Nếu bảng đã tồn tại, đối chiếu trước; không chạy lại mù quáng.
2. Authentication → cấu hình Email: bật Email/password và Confirm email. Giữ signing key ES256 của project.
3. Authentication → Email Templates → Confirm signup: dán nội dung `services/3.user-service/supabase/email-templates/confirm-signup.html`.
4. Reset password: dán `services/3.user-service/supabase/email-templates/reset-password.html`. Các mẫu dùng `{{ .Token }}`, tương thích màn hình nhập OTP 6–10 chữ số.
5. Cấu hình SMTP cho địa chỉ thử nghiệm của bạn và kiểm tra gửi thư. Cấu hình Site URL theo `http://127.0.0.1:5173`; bản demo này dùng OTP, không callback qua URL.

Secret key không thể thay database password hoặc Supabase management access token để chạy SQL/cấu hình Auth. Không đưa các credential quản trị vào frontend. Runtime chỉ dùng URL và publishable key trong `.env` User Service.

## 2. Kiểm tra cấu hình

```powershell
Set-Location services/3.user-service
npm run doctor
```

Doctor chỉ đọc endpoint và schema, không tạo tài khoản hoặc gửi email. `MISSING` cần xử lý trước khi dùng tài khoản thật. `OK` chưa xác nhận email delivery hoặc RLS với user: cần thử toàn luồng riêng.

Tại lần kiểm tra ngày 2026-10-03: Auth/JWKS hoạt động; hai bảng còn thiếu trong schema cache. Chưa chạy migration hay sửa Auth Dashboard thay người dùng.

## 3. Chạy demo

Từ thư mục repository:

```powershell
.\scripts\start-demo.ps1 -Install
```

`-Install` cài dependency theo lockfile ở cả hai dự án; những lần sau có thể bỏ switch này. Script giữ lại process đang dùng cổng, không tự dừng process khác. Log ở `.local/demo/`, PID được in trong terminal. Dừng bằng Task Manager theo PID của process do script vừa tạo, hoặc chạy hai terminal như bên dưới để dùng Ctrl+C.

Mở **http://127.0.0.1:5173**. Vite proxy `/auth` và `/health` tới `127.0.0.1:3001`; cookie ở cùng origin frontend. Giữ nguyên hostname khi đăng nhập/tải lại, vì localhost và 127.0.0.1 có cookie riêng. HTTP local dùng COOKIE_SECURE=false; production yêu cầu HTTPS/Secure.

Chạy thủ công trong hai terminal cũng được:

```powershell
# Terminal 1
Set-Location services/3.user-service
npm start
```

```powershell
# Terminal 2, từ repository
Set-Location frontend
npm run dev
```

## 4. Thử luồng

- Chưa cấu hình Supabase: dùng “Khám phá bản demo” để xem giao diện CV/AI mẫu; API lỗi không tự đăng nhập giả.
- Đăng ký bằng email thử nghiệm của bạn → nhập OTP → đăng nhập. Nếu đã đăng ký trước đó, dùng “Đã có mã xác minh email?” hoặc gửi lại mã.
- Tài khoản: sửa tên, lưu consent, đổi mật khẩu; chỉ báo đã lưu khi backend xác nhận.
- Reload: lấy lại phiên qua refresh cookie; access token chỉ ở bộ nhớ, không localStorage.
- Quên mật khẩu: gửi mã → nhập OTP và xác nhận mật khẩu mới → đăng nhập rõ ràng.
- Logout: xóa dữ liệu phiên phía browser; lỗi mạng không báo máy chủ đã thu hồi thành công.
- Đặt lại demo chỉ xóa dữ liệu mẫu trong bộ nhớ, không xóa tài khoản/consent.

## 5. Kiểm thử và giới hạn

Frontend `npm test`: 10 ca; `npm run build`: đạt. User Service `npm test`: 23 ca. HTTP local/frontend/proxy health hoạt động; session không cookie trả 401, thiếu CSRF trả 403. Chưa có trình duyệt điều khiển trong phiên kiểm tra nên chưa xác minh trực quan, thao tác toàn luồng hoặc cookie qua browser thật. Chưa kiểm tra RLS/database/email trên tài khoản Supabase thật vì project còn thiếu schema/email setup.

Backend rate limit mặc định 20 yêu cầu/phút/IP cho toàn auth; khi thử liên tục có thể nhận 429, chờ theo server. Không tăng giới hạn để thay cho xử lý email hoặc lỗi cấu hình.

Luồng matching mới: xem [matching-guide.md](matching-guide.md). Hướng dẫn Docker: [DOCKER_README.md](../../DOCKER_README.md). Ghi chú kiểm chứng ở trên là lịch sử ngày 2026-10-03; trạng thái cập nhật trong hướng dẫn matching.
