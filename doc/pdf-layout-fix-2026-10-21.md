# Icon và bố cục PDF A4 — 2026-10-21

Mẫu đã chỉnh trực tiếp trong renderer ReportLab và cập nhật API/worker Docker local.

- Hướng thiết kế: editorial kỹ thuật xanh, tham chiếu ảnh thứ hai của người dùng.
  Sidebar liên hệ/kỹ năng/ngoại ngữ rõ cấp bậc; cột chính tập trung hồ sơ và dự án.
- Icon vector in sắc nét, mỗi loại nội dung có hình riêng; tiêu đề Việt/Anh đều được
  phân loại. Liên hệ có icon riêng cho điện thoại/email/địa chỉ/repo/LinkedIn/web.
- Noto Sans đóng gói hỗ trợ tiếng Việt; body 10.5–11pt, heading 12pt, tên 27pt.
  Giữ bảng màu PDF hiện có, đường phân cách dùng màu pale của cùng bảng màu.
- Nền sidebar kéo hết chiều cao vùng in; frame A4 rộng đúng kích thước hai cột.
  Đo chiều cao trước khi tăng spacing, tối đa 28pt; nội dung dài tự phân trang.
  Không bịa thông tin, thêm hướng dẫn mẫu hoặc kéo giãn chữ để lấp CV ngắn.
- Gộp heading các dự án liên tiếp; giữ đầy đủ nội dung từng dự án và dự án tự khai
  tách biệt với repo. Dữ liệu HTML/URL vẫn escape, không tải tài nguyên bên ngoài.

RDLC chưa được thêm: renderer Python hiện tại đáp ứng thay đổi này mà không cần
một runtime báo cáo mới. Không thay contract/schema/revision/hash hoặc quyền tải PDF.

## Kiểm chứng

`python -m pytest -q -p no:cacheprovider services/7.cv-builder-service/tests`
với PYTHONPATH gồm packages và thư mục service: **31 passed, 14 skipped**.
Các ca PostgreSQL được bỏ qua vì không có BUILDER_TEST_DSN riêng.

Đã render và xem ảnh hai fixture synthetic (CV đủ nội dung và CV ngắn), mỗi bản
một trang. Kiểm URL dài, chữ Việt, HTML dạng text, nội dung 150 dòng, sidebar 90
kỹ năng, toàn bộ ký tự trong biên A4, nền kéo tới cuối mọi trang, nhóm dự án và
giữ dự án tự khai. Chưa dùng CV cá nhân hoặc gọi provider/storage cloud.

Tạo lại bản mẫu local (cần pypdfium2 riêng cho ảnh preview, không phải runtime):

```powershell
$env:PYTHONPATH = "$PWD\sevices\7.cv-builder-service"
python services/7.cv-builder-service/scripts/preview_pdf.py .local/pdf-layout
```

PDF/PNG nằm ở `.local/pdf-layout/`, không commit dữ liệu cá nhân.
PDF đã xuất trước đó không tự đổi; tải lại giao diện và tạo lượt PDF mới từ bản đã duyệt.
