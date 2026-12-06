# User Service với Supabase

Trạng thái: backend đã triển khai; chưa áp dụng migration hoặc kiểm chứng E2E trên project Supabase thật. Frontend hiện vẫn là demo. User Service không cần MySQL, Redis, SMTP riêng, JWT secret tự ký hoặc AWS S3. Email do Supabase Auth gửi.

## Cấu hình và chạy

Node.js 22 LTS được dùng trong Docker; cần Node.js 20.19+ nếu chạy local với jose 6.

```powershell
Set-Location services/3.user-service
Copy-Item .env.example .env
# Điền SUPABASE_URL, SUPABASE_PUBLISHABLE_KEY và SUPABASE_JWKS_URL vào .env.
npm ci
npm test
npm start
```

Biến môi trường được kiểm tra khi khởi động. Secret key không cần cho API này: Auth dùng publishable key; PostgREST dùng publishable key + Bearer JWT người dùng để RLS có hiệu lực. Không đặt secret trong Vite hoặc commit .env.

Supabase Dashboard:

1. Xem xét và chạy `supabase/migrations/202610020001_profiles_consents.sql` trong SQL Editor. Migration tạo bảng mới trong transaction; nếu bảng đã tồn tại, phải đối chiếu schema trước khi chạy. Không di chuyển/xóa dữ liệu MySQL cũ.
2. Bật Email/password và Confirm email; tắt anonymous sign-in trong phạm vi sản phẩm này.
3. Cấu hình mẫu **Confirm signup** và **Reset password** chứa `{{ .Token }}` để người dùng nhập OTP qua API; mã phải là 6–10 chữ số. Mẫu email mặc định có liên kết chưa đáp ứng luồng OTP này. Cấu hình SMTP, hạn mã và rate limit trong Supabase.
4. Dùng signing key bất đối xứng ES256 hoặc RS256 và JWKS của project. Backend không hỗ trợ JWT HS256 cũ.
5. Kiểm tra PostgREST expose schema public, RLS và grants của hai bảng. Không cấp quyền anon, delete hoặc service role cho frontend.

Tham chiếu chính thức: [Email templates](https://supabase.com/docs/guides/auth/auth-email-templates), [JWT signing keys](https://supabase.com/docs/guides/auth/signing-keys).

## API

Base path `/auth`. Request/response JSON. Mọi response auth có `Cache-Control: no-store`. Mọi POST/PUT cần `X-CSRF-Protection: 1`; Origin nếu có phải nằm trong ALLOWED_ORIGINS. Frontend dùng `credentials: 'include'`. GET hồ sơ/consent cần `Authorization: Bearer <accessToken>`.

| Method | Endpoint | Body / kết quả |
| --- | --- | --- |
| POST | /register | email, password, fullName → requiresVerification và thông báo trung tính |
| POST | /register/verify | email, otp → xác minh, yêu cầu đăng nhập rõ ràng |
| POST | /register/resend | email → gửi lại xác minh |
| POST | /login | email, password → accessToken, expiresIn, user; refresh trong cookie |
| POST | /refresh hoặc /session | Không truyền refresh token trong body; dùng cookie → phiên mới |
| POST | /logout | Cookie hoặc Bearer JWT → thu hồi phiên local và xóa cookie |
| POST | /verify | Bearer JWT → valid, userId UUID; không nhận token trong body |
| POST | /password/forgot | email → gửi hướng dẫn recovery |
| POST | /password/reset | email, otp, newPassword → đổi mật khẩu, thu hồi phiên recovery; không trả phiên đăng nhập |
| GET | /profile | Bearer JWT → id, email, fullName |
| PUT | /profile | Bearer JWT + fullName → hồ sơ đã lưu; email/ID client không được cập nhật |
| PUT | /profile/password | Bearer JWT + currentPassword, newPassword → đổi mật khẩu sau kiểm tra mật khẩu hiện tại |
| GET | /profile/consent | Bearer JWT → granted, updatedAt; chưa có bản ghi → false/null |
| PUT | /profile/consent | Bearer JWT + granted boolean → consent đã lưu |

`GET /health` chỉ là liveness, không khẳng định Supabase/schema đã sẵn sàng. Avatar API cũ trả 410; OAuth, đổi email, xóa tài khoản và xóa dữ liệu CV chưa được triển khai trong nhiệm vụ này.

Email hợp lệ tối đa 254 ký tự, họ tên 1–120 ký tự sau trim, mật khẩu mới 8–128 ký tự. Không normalize email bằng quy tắc Gmail vì có thể thay đổi địa chỉ người dùng. Body tối đa 16 KB. Supabase có thể yêu cầu mật khẩu mạnh hơn hoặc MFA; cấu hình MFA/secure password change có reauthentication chưa thuộc luồng đơn giản này.

Lỗi validation trả 400 kèm details (field, message), thiếu/sai phiên 401, CSRF/Origin 403, giới hạn tần suất 429, Supabase/schema tạm lỗi 503, payload provider không hợp lệ 502. Không trả chi tiết nội bộ provider hoặc log token. Rate limit mặc định 20 yêu cầu/phút/IP cho toàn nhóm auth trong một process; multi-replica cần store chia sẻ.

## Phiên và quyền

Cookie `cviva_refresh`, Path=/auth, HttpOnly, SameSite=lax mặc định, không Domain. Production bắt buộc Secure và ALLOWED_ORIGINS tường minh. Cross-site cần SameSite=none + Secure/HTTPS và allowlist đúng; cookie third-party có thể bị trình duyệt chặn. Cùng origin qua Gateway/proxy là topology ưu tiên.

Refresh đồng thời dùng chung promise trong một process; kết quả giữ tối đa 2 giây cho request sát nhau. Frontend vẫn phải refresh dùng chung và retry tối đa một lần. Nếu token đã rotate nhưng đọc hồ sơ/JWKS tạm lỗi, backend cập nhật cookie mới và trả lỗi; người dùng thử lại. Không cache dữ liệu người dùng ngoài khoảng refresh này. Không đảm bảo điều phối refresh giữa nhiều process.

JWT được kiểm tra JWKS, signature, issuer, audience, exp/iat/sub/session_id và role authenticated. API tài khoản còn gọi Auth `/user` để kiểm tra user hiện tại. Không lấy quyền từ user_metadata. JWT đã phát hành có thể còn hiệu lực tới hết hạn sau logout; chỉ thu hồi refresh của phiên hiện tại. Logout lỗi vẫn xóa cookie phía browser nhưng trả lỗi, không báo thu hồi server thành công.

Hồ sơ được tạo idempotent tại đăng nhập/refresh/đọc hồ sơ sau xác thực; không tạo bảng password. Auth thành công mà lưu hồ sơ lỗi không báo login thành công. Các thao tác dữ liệu dùng JWT người dùng; RLS giới hạn đúng UUID chủ sở hữu. Consent mặc định false, chỉ cập nhật sau yêu cầu rõ ràng; trường timestamp do database cấp.

## Docker

```powershell
docker compose config --quiet
docker compose up --build
```

Compose đọc `.env`, không có database/container Redis. Khi production đặt NODE_ENV=production, COOKIE_SECURE=true và ALLOWED_ORIGINS theo domain HTTPS. Đặt TLS ở reverse proxy. Image chỉ copy package/source, không copy .env hoặc tài liệu cá nhân.

## Kiểm chứng

`npm test` chạy kiểm thử HTTP backend với Supabase giả lập và JWT ký thật qua local JWKS. Không gửi email, tạo tài khoản hoặc thay đổi project Supabase khi chạy test.

Sau migration/cấu hình, dùng tài khoản giả lập kiểm tra đăng ký → OTP → login → hồ sơ/consent → refresh → recovery/change password → logout. Kiểm tra RLS với hai JWT: người A không đọc/sửa/chèn bản ghi của B; anon bị từ chối. Các kiểm tra database/E2E thật phải được chạy riêng trước khi tuyên bố production-ready.

## Demo local (2026-10-03)

Frontend đã tích hợp auth/tài khoản qua proxy. Xem [hướng dẫn demo local](../../../frontend/docs/local-demo.md); dùng npm run doctor để kiểm tra Supabase. Mẫu email tại supabase/email-templates/. Runtime backend đã chạy trên local, nhưng project vẫn thiếu bảng trong schema cache và cấu hình email OTP; chưa kiểm chứng E2E tài khoản thật.



## Admin — 2026-10-19

Migration202610190002_admin.sql sau001: protected role/status, audit và RLS.
API /admin/access, GET /admin/users, PUT /admin/users/{UUID}, /admin/user/{stats,audit}.
JWT, CSRF, quyền trong RPC, expectedVersion và global lock bảo vệ Admin cuối cùng.
Login/refresh/current kiểm blocked. Bootstrap riêng scripts/admin/bootstrap-first-admin.sql
từ root; không API tự cấp quyền. Runbook doc/admin-implementation.md; chưa áp cloud.
