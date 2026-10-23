# Triển khai Admin

Mục tiêu: khu vực quản trị thật theo architecture/admin-design.md đã được người dùng duyệt.

- [x] Chốt review độc lập, đối chiếu schema/API và ghi quyết định.
- [x] User: migration quyền/khóa/audit atomic, RPC và API Admin, bootstrap có hướng dẫn; kiểm tra user không tự nâng quyền.
- [x] Kiểm trạng thái trực tuyến tại Gateway và service trực tiếp; token của tài khoản khóa bị chặn, lỗi dependency fail closed.
- [x] Matcher: tạo/sửa nháp nghề/kỹ năng/quan hệ/JD mẫu, duyệt/xuất bản/ngừng có phiên bản và audit; giữ nguồn lịch sử.
- [x] Thống kê metadata theo owner và dashboard chịu lỗi từng service; nhật ký chỉ đọc, phân trang.
- [x] Frontend `/admin`: 5 mục, kiểm quyền server, form/confirmation/phân trang và trạng thái lỗi bằng semantic tokens.
- [x] Đồng bộ contract, ngữ cảnh, kiến trúc, runbook migration/bootstrap/deploy.
- [x] Kiểm chứng cuối: PostgreSQL transactions/concurrency, backend regression, frontend typecheck/build và browser desktop/mobile sáng/tối; ghi rõ phần chưa live/cloud.


Kết quả: doc/admin-implementation.md. Đã hoàn tất code và kiểm chứng local; migration, bootstrap và rollout cloud là các bước vận hành chưa thực hiện.
