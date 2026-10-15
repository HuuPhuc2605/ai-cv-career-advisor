# Workspace CVision AI — 2026-10-15

Thiết kế và implementation theo yêu cầu giao diện chuyên nghiệp, dễ dùng và thân thiện. Áp dụng frontend-design, frontend-developer, design-ux. Phạm vi: shell đăng nhập, workspace trích xuất, CV/JD matching và kết quả; giữ API, ownership, xác nhận/revision, cơ chế chống gửi lặp và phân biệt demo. Không triển khai Advisor hoặc thay cách tính điểm.

## Định hướng và hệ thống

**Alexandria — không gian biên tập hồ sơ.** Nhiệm vụ chính: chọn CV/JD → kiểm tra → xác nhận → đối chiếu → đọc mức đáp ứng và dẫn chứng. Dấu hiệu nhận diện là tiêu đề serif hai dòng với dòng xanh, hai cột tài liệu và khung mục tiêu có checklist. Màn kết quả ưu tiên nội dung phân tích; tài liệu đã xác nhận được thu gọn.

Đánh giá thiết kế DFII định tính trước triển khai: impact4 + context5 + feasibility4 + performance4 − consistency risk2 = **15**. Đây là đánh giá hướng thiết kế, không phải số đo chất lượng người dùng.

- Giữ palette và font từ `../DESIGN.md`: Noto Serif cho tiêu đề, Inter cho nội dung, Public Sans cho metadata; xanh Stitch dành cho hành động, nền trung tính và semantic tokens sẵn có. Không đổi sang font/palette khác theo gợi ý chung của skill.
- Nhịp khoảng cách 4/8/12/16/24/32px; card tài liệu có viền nhẹ, nền phân tầng và icon vai trò. Các điều khiển chính tối thiểu44px; motion dùng transition nhẹ, hỗ trợ reduced motion.
- Font đã đóng gói WOFF2 Latin/Latin Extended/Việt trong `public/fonts`, kèm OFL. Loại runtime `@import` Google Fonts: fontcheck trước có0 loaded, sau có đủ3 family. Khắc phục chữ Việt tách dấu do fallback, không thay nguồn thiết kế. Tổng font khoảng435KB; browser chỉ tải các subset cần thiết. Preload hai subset tiêu đề Latin/Việt.
- Không thêm package. CSS `refinement.css` áp dụng sau các style hiện có, giới hạn shell chính bằng `.connected-workspace`; không sửa màu ngoài semantic tokens. Landing/login giữ bố cục, nhận cùng font cục bộ.

## Luồng và trạng thái

CV và JD có icon riêng, nhãn bắt buộc/tùy chọn, chọn/đổi/bỏ tệp và trạng thái xử lý. Phần kiểm tra đi ngay dưới tài liệu tương ứng. Sau xác nhận, editor khép lại nhưng có lối xem/sửa rõ ràng. Khung mục tiêu desktop đi theo cuộn; mobile nằm sau tài liệu và checklist, không che nội dung.

Khi kết quả về: thu gọn toàn bộ phần chuẩn bị, focus/cuộn tới kết quả. Có thể mở lại tài liệu hoặc tạo lượt mới cạnh kết quả. Điểm dùng dữ liệu backend; vòng điểm, ba nhóm đếm có thể bấm để lọc, select lọc và tối đa5 yêu cầu ban đầu. Không cắt dữ liệu score/revision. Đầu vào lỗi không tự bỏ JD; mục tiêu chỉ gọi JD đã xác nhận khi `jd.confirmed` đúng.

Drawer mobile dùng inert khi đóng, dialog khi mở, khóa cuộn nền, giữ focus trong menu, Escape đóng và trả focus về nút mở. Khi menu mở, nội dung nền inert. Các lựa chọn và thông tin phiên vẫn giữ khi điều hướng như trước.

## Kiểm chứng và audit độc lập

Ảnh synthetic và trace thực hiện bằng Playwright: `.local/ui-review/workspace-before` và `.local/ui-review/workspace-redesign`. Kích thước1440/390px; home, initial, selected, processing, review, ready, result, result-dark, error-dark. Chụp sau `document.fonts.ready`, không animation và cuộn đầu trang để tránh artifact các phần tử fixed. API mock rõ ràng; ảnh không chứng minh backend latency hoặc cloud E2E.

Judge độc lập không viết code đã xem ảnh trước/sau, đánh giá Nielsen10 và add-ons. Sau vòng sửa, không còn blocker/major quan sát được. Đã sửa placeholder dài theo minor cuối; các card dẫn chứng có thể lặp đoạn gốc, vẫn giữ giới hạn5 và bộ lọc.

| Heuristic | Finding ban đầu / bản cuối | Severity và xử lý |
| --- | --- | --- |
| 1 Trạng thái | Có spinner, status, stepper, badge/checklist thật | PASS trong trace |
| 2 Quy ước thực tế | CV/JD, PDF/DOCX và chọn tệp rõ vai trò | PASS |
| 3 Quyền kiểm soát | Sửa tài liệu và tạo lượt mới cạnh kết quả | Minor đã sửa |
| 4 Nhất quán | JD lỗi từng bị mô tả như đã xác nhận | Major đã sửa và re-audit |
| 5 Ngăn lỗi | Khóa matching khi thiếu confirm; invalid.txt bị chặn | PASS trong browser |
| 6 Nhận biết | Checklist sát CTA, nhãn rõ, helper tại chỗ | PASS |
| 7 Hiệu quả | Toàn editor/upload từng đẩy kết quả sâu | Major đã sửa: collapse editor/preparation |
| 8 Tối giản | Ưu tiên score/gap khi hoàn tất | Major đã sửa; lặp evidence là minor chấp nhận |
| 9 Khôi phục lỗi | Lỗi tệp cạnh đổi tệp; mục tiêu chưa nhận là confirmed | Major đã sửa |
| 10 Trợ giúp | Bỏ banner lặp, giữ disclosure Gemini sát tài liệu | PASS |
| Overflow | Không tràn ngang/không bị sidebar che ở390px | PASS sau render mới |
| Fitts | Extract cạnh tệp, confirm cạnh nội dung, focus kết quả | PASS |
| Progressive disclosure | Mở thêm khi cần, kết quả5 yêu cầu | PASS |

Kiểm chứng: `npm run build` PASS; `npm test` **15 passed**; Playwright trên preview bản build **18 passed (17,7s)**. Sau rút placeholder và thêm assertions font/tab trap/Escape, hai ca trace desktop/mobile chạy lại **2 passed (9,8s)**. Hai ca này tiếp tục PASS trên Docker cổng8080, API mock; container frontend healthy. Container frontend được build/cập nhật riêng, không restart backend. Font Unicode NFC đã kiểm tra; bộ font self-host loaded đủ3 family. Thời gian backend không được suy từ ảnh; không đo lại Gemini trong nhiệm vụ UI.
