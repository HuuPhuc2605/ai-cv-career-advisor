# CV Builder: FastAPI và ReportLab

## Cập nhật icon và bố cục A4 — 2026-10-21

Theo ảnh tham chiếu thứ hai của người dùng: icon vector riêng theo nội dung
(hồ sơ, cặp tài liệu, mũ tốt nghiệp, code dự án, cúp, hội thoại ngoại ngữ),
và icon nhỏ theo trường liên hệ. Phân loại tiêu đề Việt/Anh, mục chưa nhận diện
dùng icon tài liệu. Giữ Noto Sans đóng gói và bảng màu PDF hiện có.

Nền sidebar thuộc page template, kéo tới lề dưới trên mọi trang. Frame A4 có
padding tường minh; chữ nội dung 10.5–11pt, tiêu đề 12pt, tên 27pt. Đo nội dung
trước khi tăng khoảng cách giữa mục (10–28pt), chỉ mở rộng nếu vẫn vừa một trang.
Nội dung dài phân trang, không co chữ hoặc cắt nội dung. CV quá ngắn vẫn có
khoảng trắng tự nhiên, không thêm thông tin hoặc placeholder để lấp trang.
Các dự án liên tiếp cùng tiêu đề dùng chung heading; giữ từng nội dung đã duyệt.

Giữ ReportLab đang tích hợp; không thêm RDLC/.NET runtime cho thay đổi trình bày.
Luồng revision/approval/private storage không đổi; PDF cũ không tự render lại.
Xem `doc/pdf-layout-fix-2026-10-21.md` và script preview synthetic của service7.

2026-10-20. Quyết định kỹ thuật trong phạm vi triển khai đã được cho phép.

Service7 dùng Python/FastAPI và shared cvision-runtime, Supabase PostgREST/RPC,
API/worker container riêng; polling queue SQL đủ cho demo10 người, chưa thêm broker.
ReportLab4.4.10/Platypus tạo PDF A4 chữ chọn được với font Noto Sans đóng gói.
Engine nhận JSON và escape text, không nhận HTML hay truy cập URL người dùng.

Cân nhắc: Chromium/Playwright HTML-to-PDF có preview CSS thuận tiện nhưng thêm
browser/runtime và tài nguyên mạng cần khóa; WeasyPrint cần các thư viện hệ thống.
ReportLab phù hợp mẫu A4 đơn giản, không cần browser hoặc dịch vụ PDF trả phí.
Tradeoff: preview dùng chính PDF đã render, không tái dùng toàn bộ CSS frontend.

Font tải từ [Noto Fonts](https://github.com/notofonts/noto-fonts/tree/main/hinted/ttf/NotoSans),
file hinted/ttf/NotoSans/NotoSans-Regular.ttf, license SIL OFL1.1 kèm trong app/assets.
SHA256: b85c38ecea8a7cfb39c24e395a4007474fa5a4fc864f6ee33309eb4948d232d5.
Không dùng Arial hệ thống Windows trong artifact phát hành.

Kiểm chứng: test render chữ Việt, nhiều trang, text extraction và chuỗi HTML/URL
hiển thị như văn bản. Test PostgreSQL cho revision/hash/lease/purge và private
download độc lập với renderer. Cloud E2E, latency với provider và human quality
cần migration/quota và lượt nghiệm thu riêng; không suy SLO từ fixture.

Tài liệu: [TTFont Unicode](https://docs.reportlab.com/reportlab/userguide/ch3_fonts/),
[Platypus](https://docs.reportlab.com/reportlab/userguide/ch5_platypus/).

## Modern Vietnamese infographic CV output (2026-10-21)

The Builder keeps a source CV revision immutable and creates a separate draft/PDF. The PDF uses a two-column A4 layout, local Noto Sans and vector icons. Sidebar: optional contact fields, grouped programming languages/frameworks and technology/tools, and user-entered languages. Main column: summary, work experience, education, featured projects, achievements/activities, and preserved source sections. Contact is optional; only name and target role are required.

GitHub-derived project entries state repository name/link and detected skills as factual starter text; user supplies project purpose and their contribution. Skill activity is the count of distinct year-month values in dated references for that skill within collection scope (up to 20 authored commits and 10 eligible merged PRs). It indicates observed repository activity only and must not be presented as employment tenure or professional years. Existing CVs are used as source and reformatted into this template without overwriting their Parser revisions.
