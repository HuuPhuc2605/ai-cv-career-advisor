# Xem trước và chọn màu CV — 2026-10-21

Thiết kế theo ảnh người dùng: ảnh tròn, header tên/vị trí/pill thông tin học tập,
sidebar liên hệ/kỹ năng/ngoại ngữ, khung giới thiệu, rail/timeline kinh nghiệm/học
vấn, các mục dự án có tile và màu công nghệ, thành tích và footer. Không in các
hướng dẫn/placeholder trong ảnh mẫu vào nội dung thật. Ngày tháng và mức ngoại
ngữ chỉ được trình bày khi nguồn đã cung cấp, không tự suy diễn.

Panel giao diện cho chọn sáu màu hoặc màu HEX tùy chỉnh, thêm/xóa ảnh và dòng
thông tin đầu CV. Noto Sans Regular/Bold Unicode, icon vector nội bộ. Chữ/icon
có màu đủ đậm; nền/đường kẻ cùng hue với tint nhạt. Preset của tài liệu không thay
theme ứng dụng. Noto Sans Bold từ notofonts/noto-fonts, cùng giấy phép SIL OFL
trong assets; SHA256 c976e4b1b99edc88775377fcc21692ca4bfa46b6d6ca6522bfda505b28ff9d6a.

## Tính nhất quán và quyền dữ liệu

Profile mới tương thích draft cũ bằng defaults. Màu/ảnh/headline lưu cùng JSON
profile; save tăng version, bỏ approval. Approve/hash/export đọc đúng profile
đã lưu. Không migration. Ảnh/color không gửi Gemini, không tải ảnh/font bên ngoài
khi render. Ảnh chỉ PNG/JPEG đã decode/verify, <=512px và24KB; frontend crop160px.

Endpoint PDF preview read-only có JWT/owner/citation validation và kiểm version
trước và sau render. Khi source GitHub tạm không khả dụng, preview được dựng từ
snapshot draft đã owner-bind; generate/approve/export vẫn bắt buộc source fence
hiện tại. Không lưu object, tạo revision, job hay
approve. Frontend debounce500ms, bỏ phản hồi cũ khi đổi dữ liệu, revoke blob URL
khi thay thế/đóng/unmount; không localStorage dữ liệu CV. Preview là nội dung
đang chỉnh sửa, chưa phải bản đã duyệt.

PDF download vẫn owner/approval/version fenced và có thể dùng snapshot draft khi
GitHub tạm unavailable; không đổi quyền truy cập hoặc nội dung gốc. Một trường hợp
Platypus từ chối split sát padding được xử lý bằng giảm spacing hợp lý cho CV
vừa trang, hoặc lùi điểm split một dòng cho tài liệu dài; không cắt text/co font.

## Kiểm chứng

Kết quả cuối: 53 backend PASS/14 PostgreSQL SKIP (chưa có DSN test riêng),
18 frontend unit PASS, 8 Gateway PASS, TypeScript/Vite build PASS. Bốn browser
cases PASS; sau sửa CSS picker, chạy lại desktop sáng/mobile tối đều PASS (2/2).
Đã rebuild/recreate Builder API/worker, Gateway và frontend; cả bốn healthy.
Chưa thực hiện browser end-to-end với tài khoản/CV cá nhân hoặc benchmark cloud.

- Backend: màu/ảnh sai bị từ chối, ảnh/color không vào payload provider, theme
  chạy đồng thời không lẫn màu, preview không mutation, version/source đổi bị
  chặn, citation kiểm tra và nhiều trường hợp phân trang sát mép A4.
- Gateway: route POST allowlist/auth, GET bị chặn, binary PDF giữ nguyên.
- Browser: bốn ca desktop/mobile, sáng/tối; chọn màu, đổi màu đang preview,
  upload ảnh synthetic, lưu màu qua read lại, rồi approve/export/download.
- Preview synthetic xanh lam/xanh ngọc ở `.local/pdf-layout/`; bản đủ nội dung
  vẫn một trang A4. Không dùng CV cá nhân hoặc chạy LLM/cloud storage để thử mẫu.

Đổi thiết kế: chọn màu/ảnh → xem trước → lưu thay đổi → duyệt lại → tạo PDF A4.
Tệp PDF cũ giữ nguyên. Không tự chạy lại job với dữ liệu người dùng.
