# Sửa luồng PDF service 7 — 2026-10-20

## Mất Spring/JUnit sau chọn repo

Root cause: prepare chỉ lấy implementation/contribution; frontend có cùng bộ
lọc tại restore, selectSkills và summary. Do đó chọn mine cho Spring/JUnit level
technology vẫn bị loại im lặng, JSON chỉ còn Java. Đã mở bộ lọc cho technology
mine/partial, giữ level và thêm verification=user_confirmed,
implementationVerified=false. Prompt chỉ cho liệt kê skill tự xác nhận, không
biến dependency thành công việc triển khai. Unsure/notmine vẫn không gửi. Đổi
promptVersion2 để invalidate preview cũ, cần consent mới đúng payload đầy đủ.
Regression gồm Java+Spring+JUnit giữ cả3 và frontend technology→chọn role→save→
preview→generate→approve→PDF. Không đổi migration/nguồn GitHub hoặc dữ liệu người dùng.

## Kỹ năng đã chọn và nhãn phiên bản

Kỹ năng được chọn ở mục2 trước đây chỉ nằm trong selections; mục3 không có section
tương ứng cho đến khi model tạo. UI nay đồng bộ section confirmed-github-selection
với lựa chọn/vai trò và hiển thị danh sách kỹ năng đủ điều kiện tại mục3. Mine/partial
với implementation/contribution mới được đưa vào; unsure/notmine/technology-only
vẫn không tự thành kỹ năng đã thực hiện. Lưu gửi đồng thời selections và sections.
Worker bổ sung kỹ năng đủ điều kiện mà model không cite hoặc không nhắc tên,
giữ nguồn github:* và chạy lại validator trước commit. Không cần migration.

version trong SQL là CAS counter, tăng khi save/finish; nó không phải số CV phát
hành. UI đổi thành “bản nháp hiện tại” và “Duyệt CV hiện tại”, không trình bày
counter kỹ thuật1→2→3 như ba bản CV. CAS/hash/approval/PDF binding vẫn nguyên.
16backend tests PASS, có ca model bỏ skill nhưng skill vẫn có trong PDF;4browser
cases PASS gồm chọn vai trò→skill hiện mục3→save→AI→approve→download.

## Sửa lỗi biên soạn lặp sau rollout

Cloud hiện đã có migration và API/worker healthy. Sáu job thực tế FAILED ngay
lần claim đầu với PROCESSING_UNAVAILABLE. Tái hiện bằng hồ sơ giả lập: Gemini
trả400 INVALID_ARGUMENT với Document.model_json_schema() đầy đủ; cùng model/key
trả200 khi dùng schema cấu trúc đơn giản. Không phải lỗi hết hạn liên kết GitHub.

Generator nay inline $ref và gửi tập con type/properties/items/required/enum,
vẫn giữ Pydantic constraints, dẫn chứng và kiểm số ở backend. Không đổi model,
không bỏ validation hoặc fallback sang CV giả. Worker log stage/type/status an toàn
thay vì nuốt toàn bộ thông tin lỗi; không ghi nội dung CV/provider/secret.

UI trước đây adopt() luôn xóa preview/consent kể cả khi version không đổi và job
FAILED, khiến mỗi retry phải đi lại bước xem dữ liệu AI. Nay chỉ xóa khi đổi
draft/version; sửa input vẫn vô hiệu consent. Chỉ hiển thị job mới nhất mỗi loại
để các lỗi lịch sử không lấp phần duyệt/xuất; không xóa lịch sử backend.

Kiểm chứng:15 backend tests PASS (PostgreSQL thật),4 browser desktop/mobile
sáng/tối PASS gồm generate FAILED→retry giữ preview/consent→approve→export
FAILED→retry→download. Synthetic pipeline với PostgreSQL local cô lập, Gemini
thật và Supabase private Storage thật trả download200/PDF17069bytes/4sections;
GitHub/identity fixture, không phải kiểm chứng tài khoản thật trong browser.
Object giả lập đã dọn. Đã rebuild/rollout Builder API/worker và frontend; không
thêm migration. Người dùng mở lại hồ sơ đã lưu, xem preview/consent một lần rồi
biên soạn lại; job cũ vẫn FAILED, không tự gửi lại dữ liệu người dùng tới AI.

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
