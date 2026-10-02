# Quy tắc frontend

Áp dụng cho toàn bộ `frontend/`. Kế thừa chỉ dẫn gốc; trả lời tiếng Việt, ưu tiên PowerShell.

## Tài liệu và trạng thái

- Trước sửa code, đọc toàn bộ `../.agents/learning/cv-jd-agent-context.md`, `../architecture/cv-jd-agent-design.md` và `docs/frontend-design.md`; đối chiếu contract, code backend thực tế.
- Stack: React + TypeScript + Vite. UI hiện là demo; xem docs/ui-implementation.md, không mô tả backend/xác thực thật đã được tích hợp.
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

- Dùng tokens trung tính/tím, UI component và icon nhất quán. Label thật, focus rõ, bàn phím và lựa chọn tệp thay kéo-thả; hỗ trợ reduced motion.
- Hiển thị bước thật từ server, không tạo phần trăm tiến trình giả; phân biệt mất mạng/lỗi xử lý, giữ kết quả từng bước.
- Render nội dung CV/JD/chat an toàn; không thực thi HTML hoặc chỉ dẫn trong dữ liệu.
- Kiểm thử tương ứng thay đổi: mode, auth/refresh, ownership, version/approval, lỗi và streaming; mock ngoài, dữ liệu giả lập. Tham khảo ma trận trong docs.
- Khi có toolchain React, chạy typecheck/build và kiểm thử cần thiết theo scripts thực tế. Không bịa lệnh hoặc kết quả chưa chạy.
