# Sửa luồng PDF service 7 — 2026-10-20

Chẩn đoán runtime: Docker chưa có cv-builder/cv-builder-worker; cloud trả
404/PGRST202 cho cv_builder_operation, cv_builder_purge_status và
advisor_builder_evidence. Advisor chưa có CV_BUILDER_INTERNAL_KEY; bucket xuất
cv-builder-exports chưa tồn tại. Do đó request chưa tới renderer.

Đã tạo bucket private PDF giới hạn6MB qua Storage API, sinh secret kết nối vào
.env Advisor bị ignore (không in/commit), chuẩn bị bundle migration tại
.local/cv-builder/cv-builder-reviewed.sql. Không tự chạy DDL cloud vì phiên chỉ
có Data API secret, không có kết nối quản trị SQL.

Thêm scripts/cv-builder-doctor.py kiểm từng dependency và báo mã an toàn.
Launcher kiểm cả Advisor004, Builder001, key/model và bucket trước rollout;
không dùng biến môi trường Python kế thừa thay file cấu hình được chọn, không
đánh giá LASTEXITCODE cũ sau script PowerShell chuẩn bị env. Giữ stack đang chạy
khi preflight không đạt. Regression kiểm thiếu Advisor004 dù Builder health đạt.

Còn cần áp bundle SQL qua Supabase SQL Editor, rồi chạy launcher. Chưa tuyên bố
cloud E2E hoặc PDF người dùng thật đạt. Không chạy audit toàn repository; phạm vi
kiểm tra là service7 và tích hợp xuất PDF theo yêu cầu người dùng.
