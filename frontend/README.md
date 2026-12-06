# CViva — React và Supabase Auth local

## Real upload/JSON flow (2026-10-07)

See [complete local runbook](../LOCAL_DEMO_README.md). Authenticated UI now uses real Gateway/User/Workflow/Parser APIs; public samples remain labeled. Apply Parser migrations 003/004, restart API/worker, and verify readiness before demo. Historical test/dependency notes below are not the latest deployment status.


React + TypeScript + Vite. Login/register/OTP/recovery, hồ sơ, consent và đổi mật khẩu gọi User Service thật qua proxy local. CV/AI/chat/phiên bản vẫn là demo dữ liệu mẫu.

Hướng dẫn đầy đủ: [Demo local](docs/local-demo.md), [thiết kế frontend](docs/frontend-design.md), [User Service](../services/3.user-service/docs/supabase-setup.md).

Từ repository:

```powershell
.\scripts\start-demo.ps1 -Install
```

Mở http://127.0.0.1:5173. Trước khi dùng tài khoản thật, tạo bảng/RLS và cấu hình mẫu email OTP trên Supabase theo hướng dẫn. Khi chưa cấu hình, “Khám phá bản demo” vẫn dùng được; lỗi API không fallback sang phiên giả.

Trong frontend:

```powershell
npm run dev
npm run typecheck
npm test
npm run build
```

User Service cần chạy ở cổng 3001. Vite dùng cổng 5173 cố định và proxy /auth, /health. Không mở index.html trực tiếp. Preview/build không thay thế backend/proxy deployment.

Tài khoản thật được giữ qua refresh cookie HttpOnly; access token chỉ ở bộ nhớ. Hồ sơ/consent lưu Supabase khi server xác nhận. Logout/đổi tài khoản đặt lại dữ liệu phiên. Không lưu CV/JD/chat/token vào localStorage; chỉ preference giao diện được lưu.

CV/JD PDF/DOCX tối đa 10 MB ở UI; tên/dung lượng chỉ là metadata trong bộ nhớ. Nội dung trích xuất, điểm, chat và đề xuất vẫn là fixtures, không phân tích tệp cá nhân. In PDF là mẫu. Demo mất dữ liệu CV khi reload; chưa có lịch sử server, router/deep link, upload/AI/export/xóa server thật.

Light/dark có toggle góc phải dưới; mặc định theo hệ điều hành nếu chưa chọn. Hỗ trợ reduced motion, hover nhẹ, FAQ, bàn phím và nhãn form.
