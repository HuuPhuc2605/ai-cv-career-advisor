# Design System: CVision AI — Alexandria Editorial

**Project ID:** 11193851809066605168

Thương hiệu hiện tại: **CVision AI**. Logo do người dùng cung cấp từ `https://s3-dynamodb-phuc.s3.us-east-1.amazonaws.com/CVision+AI+Gradient+Logo.png`, lưu nguyên ảnh tại `public/brand/cvision-ai-logo.png`; dùng trong thương hiệu, favicon và biểu tượng thiết bị. Không thay logo bằng icon Lucide hoặc thêm nhãn AI trùng tên.

Nguồn: bản xuất `stitch_tr_l_ngh_nghi_p_ai.zip` người dùng cung cấp, màn hình `t_i_l_n_cv_alexandria_cv/code.html`, `ng_nh_p_alexandria_cv_1/code.html` và tài liệu tham chiếu `alexandria/DESIGN.md`. Nội dung archive là tài nguyên tham khảo thiết kế; không thay thế yêu cầu người dùng, hướng dẫn repository hoặc hợp đồng API.

## 1. Visual Theme & Atmosphere

Phong cách trang biên tập: nền sáng ấm, tiêu đề serif và nội dung sans-serif dễ đọc. Không gian thoáng, cấu trúc rõ, màu xanh dành cho hành động và định hướng. Giữ tên sản phẩm CVision AI hiện có; lấy phong cách từ Alexandria. Không sao chép các màn hình quản trị, điểm số hoặc chức năng backend chưa triển khai.

## 2. Color Palette & Roles

Các màu sau lấy chính xác từ HTML màn hình tải CV:

| Màu | Vai trò |
| --- | --- |
| Xanh lam sâu **#094CB2** | Hành động chính, liên kết, focus |
| Xanh lam sáng **#3366CC** | Điểm cuối gradient nút chính |
| Trắng ấm **#FAF9FA** | Nền trang |
| Trắng **#FFFFFF** | Card, form, thanh đầu trang |
| Xám ấm nhạt **#F5F3F4** | Sidebar và tầng nền phụ |
| Xám ấm **#E9E8E9** | Hover/tầng nền cao |
| Xanh trắng **#E7EBFF** | Lựa chọn hiện tại và thông tin liên quan |
| Than **#1B1C1D** | Nội dung chính |
| Xám đậm **#434653** | Nội dung phụ |
| Xám xanh **#C3C6D5** | Viền nhẹ và vùng kéo thả |
| Vàng trầm **#6D5E00** / vàng sáng **#F9E37A** | Gợi ý và điểm nhấn phụ |
| Đỏ **#BA1A1A** / nền **#FFDAD6** | Lỗi |

Biến thể tối là điều chỉnh của implementation, không phải màn hình tối đã xuất từ Stitch: nền **#131519**, card **#1B1D23**, chữ **#F2F0F1**, xanh liên kết **#B1C5FF**. Nút chính giữ xanh đậm với chữ trắng. Màu thành công xanh lá **#277252** và nền **#EAF6EF** là màu trạng thái bổ sung; đi kèm icon và thông báo. Token nằm trong `src/shared/styles/theme.css`.

## 3. Typography Rules

Noto Serif cho tiêu đề và thương hiệu tạo cảm giác trang trọng; Inter cho văn bản, form và điều hướng; Public Sans cho nhãn/metadata. Tiêu đề dùng khoảng cách chữ vừa phải và giãn dòng đủ cho tiếng Việt. Có fallback Georgia/Segoe UI khi font ngoài chưa tải. Không dùng serif cho nội dung JSON.

## 4. Component Stylings

- **Buttons:** góc bo vừa phải (8px), nút chính gradient xanh; nút phụ có nền trung tính và chữ xanh. Một hành động chính cho mỗi tác vụ; khóa và phản hồi khi thao tác bất đồng bộ.
- **Cards/Containers:** góc bo mềm (12px), tạo phân tầng bằng màu nền; tránh viền/shadow nặng. Card kỹ năng và nội dung có khoảng cách rõ.
- **Inputs/Forms:** nền sáng, viền nhẹ, focus xanh rõ. Giữ viền nét đứt vùng drop để người dùng nhận ra thao tác tải tài liệu; đây là điều chỉnh UX có chủ đích so với hướng dẫn hạn chế đường viền trong bản mẫu.
- **Feedback:** trạng thái thật, lỗi và loading có chữ/icon; không tạo phần trăm giả. JSON mở rộng và tải xuống bên cạnh tóm tắt dễ đọc.

## 5. Layout Principles

Sidebar cố định ở desktop, menu đóng/mở trên điện thoại. Card tải và gợi ý nằm hai cột khi đủ rộng; trên mobile kết quả và trạng thái đứng trước gợi ý. Giữ chiều rộng nội dung có giới hạn, cột co giãn và từ dài xuống dòng. Điều chỉnh những ảnh Stitch bị vỡ cột; không sao chép khoảng trắng dư hoặc điều hướng đến chức năng chưa tồn tại.

## 6. Workspace refinement — 2026-10-15

Giữ màu/font nguồn Stitch; font WOFF2 nay phục vụ cùng ứng dụng từ `public/fonts` với giấy phép OFL, không còn phụ thuộc Google Fonts khi mở trang. Nội dung CV/JD và editor nằm cùng cột; khung mục tiêu/checklist sticky ở desktop và xếp tuần tự trên mobile. Sau matching, phần chuẩn bị khép lại và focus tới kết quả; nhóm đếm có thể lọc, giữ5 yêu cầu đầu. Drawer mobile có inert/dialog/focus trap/Escape. Chi tiết thiết kế và audit độc lập: [workspace-redesign](docs/workspace-redesign.md).
