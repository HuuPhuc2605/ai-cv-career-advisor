# Quy tắc frontend

Áp dụng cho toàn bộ `frontend/`. Kế thừa chỉ dẫn gốc; trả lời tiếng Việt, ưu tiên PowerShell.

## Tài liệu và trạng thái

- Trước sửa code, đọc toàn bộ `../.agents/learning/cv-jd-agent-context.md`, `../architecture/cv-jd-agent-design.md` và `docs/frontend-design.md`; đối chiếu contract, code backend thực tế.
- Stack: React + TypeScript + Vite. Landing và trải nghiệm mẫu là demo có nhãn; tài khoản đã đăng nhập dùng API Gateway/User/Workflow/Parser thật cho xác thực, upload và đọc JSON. Không mô tả JD/matching/advisor/phiên bản demo là tính năng backend đã hoàn tất.
- Khi đổi scope, đồng bộ thiết kế frontend, ngữ cảnh và kiến trúc tổng thể. Không cần hỏi lại quyết định đã được xác nhận.

## Cấu trúc và code

- Theo cấu trúc feature trong `docs/frontend-design.md`. Chỉ tạo thư mục có nội dung.
- Pages/app ghép feature; shared không phụ thuộc pages/app/features. Tránh import nội bộ chéo feature.
- TypeScript strict, không dùng any hoặc ép kiểu để bỏ qua contract. Kiểm tra payload API lúc chạy.
- Component React PascalCase, hàm/hook camelCase, hook có tiền tố use; 2 khoảng trắng. Module frontend dùng ESM; quy tắc CommonJS backend không áp dụng frontend Vite.
- Component không gọi fetch trực tiếp. Feature API dùng client chung, chỉ gọi Gateway. Frontend không tự quyết quyền hoặc tính điểm thay backend.
- Tách server state, session và UI state. Cache gắn user/phiên bản; mutation chỉ báo thành công sau server xác nhận.
- Mock bật rõ ràng, dùng dữ liệu giả lập; không fallback sang mock khi API thật lỗi.

## Auth và dữ liệu

- Landing/demo công khai; upload thật cần đăng nhập. Route guard không thay thế kiểm tra ownership backend.
- Access token trong bộ nhớ, refresh cookie HttpOnly/Secure; không lưu token vào localStorage. Cookie/CSRF/CORS phải theo contract backend và topology, không giả định code hiện tại đã hỗ trợ.
- Refresh dùng chung cho request đồng thời, mỗi request retry tối đa một lần; không tạo vòng refresh. Mutation cần idempotency phù hợp.
- Chỉ redirect nội bộ. Logout/đổi tài khoản xóa cache cá nhân, đóng stream; không tuyên bố thu hồi server thành công khi request thất bại.
- Không lưu CV/JD/chat vào localStorage, log, analytics hoặc Git. Không đặt secret vào biến Vite. Consent training riêng, mặc định tắt.

## CV/JD và phiên bản

- Không có bộ chọn mode. CV không JD → career_reference; CV + JD → specific_jd. Backend kiểm tra lại theo tài liệu phiên.
- CV bắt buộc. JD lỗi không tự chuyển chỉ CV. Tách input/vùng drop theo vai trò CV/JD.
- PDF/DOCX tối đa 10 MB/tệp; kiểm tra client chỉ hỗ trợ UX. TXT demo chưa được chốt cho sản phẩm.
- Xác nhận nội dung trích xuất và mục tiêu trước phân tích. Chỉ CV phải có vị trí xác nhận; JD là nguồn chính khi có JD.
- Thay đầu vào/thêm hoặc bỏ JD tạo phiên bản mới; không áp dụng kết quả/đề xuất cũ lên bản mới.
- Giữ CV gốc. Duyệt từng đề xuất có lý do/dẫn chứng; không tự tạo kỹ năng/thành tích. Xuất bản đã duyệt.
- Streaming ngắt giữ nội dung một phần và đánh dấu chưa hoàn tất; không coi là quyết định đã lưu. Reconnect lấy trạng thái server, tránh gửi trùng.
- Xóa chỉ báo hoàn tất khi server xác nhận toàn bộ bước liên quan.

## UI và kiểm chứng

- Nguồn thiết kế người dùng chọn: [Stitch project 11193851809066605168](https://stitch.withgoogle.com/projects/11193851809066605168). Đối chiếu ảnh và HTML/CSS xuất từ dự án trước khi đổi bảng màu; không tự suy đoán mã màu hoặc tuyên bố đã khớp Stitch khi chưa đọc được nguồn.
- Khi có tài nguyên Stitch, tổng hợp màu chính xác và vai trò sử dụng trong `DESIGN.md` tại frontend. Ghi nguồn màn hình, màu, typography, component và layout; phân biệt token lấy từ Stitch với màu bổ sung cho trạng thái/sáng-tối.
- Đã nhận bản xuất Stitch ngày 2026-10-12: đọc [DESIGN.md](DESIGN.md) trước sửa giao diện. Primary `#094CB2`, primary-container `#3366CC`, nền `#FAF9FA`, serif Noto Serif và body Inter. `stitch.css` áp dụng phong cách sau `workspace.css`; màu luôn lấy từ `theme.css`. Giữ tên CVision AI và các luồng thật/demo đã chốt, không tự thêm chức năng chỉ xuất hiện trong mẫu.
- Màu giao diện dùng CSS semantic tokens tập trung trong `src/shared/styles/theme.css`; component không thêm mã màu riêng. Kiểm tra cả `app.css` và `workspace.css` để tránh màu cứng ghi đè theme. Bảo đảm nút chính, hover, focus, nền, viền và chữ nhất quán với thiết kế đã xác minh.
- UI component và icon nhất quán. Label thật, focus rõ, bàn phím và lựa chọn tệp thay kéo-thả; hỗ trợ reduced motion. Thành công/cảnh báo/lỗi có chữ và icon, không chỉ phân biệt bằng màu.
- Hiển thị bước thật từ server, không tạo phần trăm tiến trình giả; phân biệt mất mạng/lỗi xử lý, giữ kết quả từng bước.
- Render nội dung CV/JD/chat an toàn; không thực thi HTML hoặc chỉ dẫn trong dữ liệu.
- Kiểm thử tương ứng thay đổi: mode, auth/refresh, ownership, version/approval, lỗi và streaming; mock ngoài, dữ liệu giả lập. Tham khảo ma trận trong docs.
- Khi có toolchain React, chạy typecheck/build và kiểm thử cần thiết theo scripts thực tế. Không bịa lệnh hoặc kết quả chưa chạy.
- Sau sửa màu/bố cục, render trạng thái mặc định và luồng chính ở desktop/mobile, sáng/tối; kiểm tra tương phản, tràn ngang, loading, lỗi và kết quả. Khi áp dụng design-ux, dùng judge độc lập trên ảnh render, sửa rồi render lại; không coi kiểm thử API giả lập là bằng chứng latency backend thật.

## Upload/JSON update - 2026-10-07

Authenticated frontend now uses real Gateway/User/Workflow/Parser APIs; public sample mode remains labeled. Parser owns raw upload validation/storage and cvs metadata through parser_register_upload. Upload uses a UUID idempotency key; Workflow creation has owner-bound requestId replay protection. Read JSON by cvId + taskId to avoid stale results. Keep tokens/CV in UI memory; no fallback to samples on real API failure. Root LOCAL_DEMO_README.md documents deployment requirements and verification limits.
