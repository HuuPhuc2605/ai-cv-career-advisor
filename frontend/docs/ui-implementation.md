# UI triển khai từ thiết kế frontend

Ngày: 2026-10-02. React + TypeScript + Vite đã được tạo; đây là UI demo, chưa tích hợp backend.

## Hướng thị giác

Áp dụng ui-ux-pro-max: AI-native UI, nền trung tính, tím #743EE8, font Inter với fallback Segoe UI. Bố cục dùng panel trắng, đường viền nhẹ, sidebar workspace và các bước tài liệu → kiểm tra → kết quả. Lucide SVG nhất quán, focus bàn phím, input có label, reduced motion. Chỉ light theme trong bản này.

## Màn hình

| Màn hình | Tương tác đã triển khai |
| --- | --- |
| Landing | CTA đến xác thực hoặc demo, tính năng, các bước làm việc |
| Xác thực | Form login/register/OTP/forgot/reset, hiện/ẩn mật khẩu, kiểm tra xác nhận mật khẩu; chưa gửi request |
| Workspace | Điều hướng sidebar, menu mobile, phiên mẫu, reset/thoát demo |
| Tài liệu | Drop/input riêng CV/JD, validation, bỏ tệp, mode suy ra từ JD; JD lỗi vẫn giữ vai trò JD |
| Kiểm tra | Nội dung mẫu có thể sửa, checkbox xác nhận, vị trí bắt buộc khi chỉ CV |
| Phân tích | Điểm cố định mẫu, ba mức đáp ứng, mở dẫn chứng |
| Chat | Form/chip câu hỏi, streaming, dừng và nhãn phản hồi chưa hoàn tất |
| Chỉnh sửa | So sánh, duyệt/giữ nguyên/hoàn tác từng mục; lưu trạng thái mẫu, in PDF mẫu |
| Tài khoản | Consent mặc định tắt, xác nhận xóa dữ liệu demo |

Khi thay tài liệu từ kết quả, tăng phiên bản và bỏ khả năng áp dụng đề xuất cũ. Kết quả cố định dùng fixtures, không dùng tệp người dùng hoặc nội dung mẫu sửa để tính toán. Tất cả trạng thái chỉ ở bộ nhớ, chưa có router/deep link hoặc lịch sử nhiều phiên. Form xác thực không cấp phiên thật; mở demo là hành động công khai riêng.

## Kiểm chứng

- `npm run typecheck`: đạt.
- `npm test`: 2 ca đạt, kiểm tra chế độ theo JD và validation định dạng/dung lượng.
- `npm run build`: đạt.
- Trình duyệt điều khiển không khả dụng trong phiên làm việc; chưa kiểm chứng trực quan và tương tác E2E. CSS có breakpoint cho mobile/tablet/desktop, cần review thực tế tại 375/768/1024/1440 px trước tích hợp sản phẩm.

## Phần chưa triển khai

API client thật, runtime validation payload server, session/cookie refresh, ownership, trích xuất, timeout/retry server, resume streaming, ACK duyệt/lưu, xuất PDF backend, xóa server và consent thực. Các trạng thái này vẫn theo frontend-design.md và cần hợp đồng backend trước triển khai.

Không thay đổi backend, schema hoặc dữ liệu SQL trong nhiệm vụ này.

## C?p nh?t light/dark v? hover

N?n t?m nh? trong hero/workspace, hover tr?n CTA/th? t?nh n?ng/v?ng upload; ch? ?p d?ng hi?u ?ng di chuy?n v?i chu?t ch?nh x?c v? t?t khi reduced motion. FAQ d?ng details/summary h? tr? b?n ph?m. Theme kh?i t?o theo preference ?? l?u ho?c h? ?i?u h?nh, gi? qua ?i?u h??ng; PDF m?u v?n in n?n tr?ng. Build/typecheck ?? ??t; ki?m tra tr?c quan tr?nh duy?t v?n ch?a th?c hi?n.

## Tích hợp demo local ngày 2026-10-03

Frontend đã gọi User Service thật qua Vite proxy /auth và /health ở 127.0.0.1:5173 → 127.0.0.1:3001. Có đăng ký/xác minh/gửi lại/login/recovery, khôi phục phiên cookie khi reload, logout, sửa tên, consent và đổi mật khẩu. Access token chỉ ở bộ nhớ; request đồng thời refresh dùng chung, thử lại tối đa một lần; đổi mật khẩu không tự retry. CV/AI/chat/phiên bản vẫn demo riêng, không fallback API lỗi sang dữ liệu giả.

Hướng dẫn: frontend/docs/local-demo.md; launcher: scripts/start-demo.ps1; User Service có npm run doctor chỉ đọc cấu hình. Đã chuẩn bị migration và hai mẫu email OTP. 10 test frontend và 23 test backend đạt, frontend build đạt; frontend/proxy health HTTP 200, session không cookie 401, thiếu CSRF 403. Chưa có trình duyệt điều khiển để kiểm tra UI/E2E. Supabase Auth/JWKS hoạt động nhưng profiles/training_consents chưa có trong schema cache, người dùng xác nhận chưa cấu hình Supabase; chưa áp dụng migration hoặc sửa email templates và chưa kiểm chứng tài khoản thật.
