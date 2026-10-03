# Thiết kế và quy tắc UI CViva

Bản tổng hợp ngày 2026-10-02. Áp dụng cho `frontend/`. Đây là các quyết định đã chốt, không yêu cầu xác nhận lại khi triển khai trong phạm vi này.

## 1. Mục tiêu và phạm vi

Nền tảng AI Chat hỗ trợ phân tích, đối chiếu và viết lại CV cho sinh viên IT, intern/fresher. Hỗ trợ CV/JD tiếng Việt, tiếng Anh và đối chiếu khác ngôn ngữ. Giữ dữ kiện, bản gốc và quyền duyệt của người dùng.

Stack: React + TypeScript + Vite, tổ chức theo feature. Bản hiện tại là UI demo; xác thực, AI và dữ liệu server chưa được tích hợp. Không OCR, đa ngành, tự nộp hồ sơ hoặc tự tạo kinh nghiệm/thành tích trong bản đầu.

## 2. Ngôn ngữ thiết kế

- Hiện đại, tối giản; nền trung tính với tím AI làm điểm nhấn.
- Dùng semantic tokens cho nền, panel, chữ, border, trạng thái, accent và focus; không rải màu tùy ý trong component.
- Font Inter, fallback Segoe UI/sans-serif. Phân cấp rõ tiêu đề, nội dung, nhãn và chú thích; ưu tiên khả năng đọc tiếng Việt.
- Lucide SVG thống nhất; icon trang trí ẩn khỏi accessibility tree, nút chỉ có icon phải có tên truy cập.
- Panel bo góc, border nhẹ và shadow tiết chế. Khoảng cách theo nhịp 4/8 px, giữ khoảng trắng có chủ đích.
- CTA chính: “Tối ưu CV ngay”; hành động phụ có mức nhấn thấp hơn.

### Tokens tham chiếu từ code hiện tại

| Vai trò | Light | Dark |
| --- | --- | --- |
| Nền trang | #F8F9FC | #14121B |
| Panel | #FFFFFF | #1D1927 |
| Chữ chính | #262334 | #EFEDF6 |
| Chữ phụ | #6C687B | #B2ADC4 |
| Border | #E7E4ED | #363044 |
| Accent chữ/icon | #743EE8 | #A78BFA |
| Nền accent | #F4F0FC | #2B233D |
| Nút CTA | #743EE8 + chữ trắng | #743EE8 + chữ trắng |

Đối chiếu `frontend/src/shared/styles/app.css` và `theme.css` khi sửa theme; bảng này không thay thế việc đo tương phản của toàn giao diện.

## 3. Light/dark và chuyển động

- Toggle có trên landing, xác thực và workspace; hiện ở góc phải dưới với biểu tượng mặt trời/mặt trăng, nhãn và aria-pressed.
- Khởi tạo theo preference đã lưu, nếu chưa chọn thì theo hệ điều hành. Duy trì qua điều hướng và tải lại.
- Chỉ lưu preference `cviva-theme` vào localStorage; không lưu token, CV, JD, chat hoặc dữ liệu cá nhân.
- Nếu storage bị chặn, toggle vẫn hoạt động trong bộ nhớ. Theme tối áp dụng cho toàn bộ panel, form, tooltip/nhãn và trạng thái.
- Bản in/PDF mẫu dùng nền trắng, không in toggle.
- Hover nhẹ: nâng CTA/thẻ tính năng, đổi border vùng upload, dịch icon mũi tên, nhấn bước hướng dẫn. Không thay đổi kích thước gây nhảy bố cục.
- Hiệu ứng hover chuyển động chỉ dành cho thiết bị có hover và con trỏ chính xác; hành động vẫn dùng được bằng click/tap/bàn phím.
- Tắt animation và chuyển động khi prefers-reduced-motion. Không dùng hiệu ứng để che chậm xử lý hoặc giả tiến trình.

## 4. Màn hình và bố cục

| Màn hình | Nội dung và hành động |
| --- | --- |
| Landing | Hero, CTA, giới thiệu CV bắt buộc/JD tùy chọn, feature cards, tên nền tảng mục tiêu, quy trình, FAQ, CTA cuối |
| Xác thực | Đăng nhập, đăng ký, OTP, quên/reset mật khẩu; label rõ, hiện/ẩn mật khẩu, lỗi gần trường |
| Workspace | Sidebar tổng quan/phân tích/phiên bản/tài khoản, breadcrumb, tạo phiên, trạng thái rỗng có hành động |
| Tài liệu | Hai vùng chọn/drop riêng CV và JD, tên tệp, bỏ/thay tệp, validation, chế độ suy ra |
| Kiểm tra | Nội dung trích xuất có thể hiệu chỉnh, ngôn ngữ, xác nhận nội dung/vị trí/yêu cầu JD |
| Kết quả | Điểm có giải thích, ba mức đáp ứng kỹ năng, dẫn chứng mở rộng; khung chat cạnh kết quả trên màn hình lớn |
| Chỉnh sửa | CV gốc và đề xuất song song; lý do/dẫn chứng từng mục; duyệt/giữ nguyên/hoàn tác; lưu và xuất |
| Phiên bản | Phân biệt bản gốc, đầu vào và bản đã duyệt, đúng phiên bản tài liệu |
| Tài khoản | Hồ sơ, consent huấn luyện riêng mặc định tắt, xác nhận xóa dữ liệu |

Bổ sung chiều sâu bằng nền tím nhẹ, sơ đồ các bước, FAQ và nội dung hướng dẫn tại trạng thái rỗng. Không tạo số người dùng, testimonial, chứng nhận, tích hợp hoặc thành tích giả để lấp khoảng trống. Tên nền tảng tuyển dụng hiện chỉ minh họa, chưa kết nối tài khoản.

## 5. Luồng xác thực đích

Đăng ký họ tên/email/mật khẩu → OTP email → đăng nhập → workspace hoặc trang nội bộ đang chờ. Quên mật khẩu → OTP + mật khẩu mới → đăng nhập.

Landing/demo công khai; upload thật cần đăng nhập. Backend kiểm tra quyền sở hữu, route guard chỉ hỗ trợ UX. Access token trong bộ nhớ, refresh cookie HttpOnly/Secure; SameSite/CSRF/CORS cần chốt theo deployment. Không giả định backend JSON refresh hiện tại đã hỗ trợ cookie.

Refresh dùng chung cho request đồng thời, request gốc thử lại tối đa một lần; không lặp refresh trên login/refresh. Logout/đổi tài khoản đóng stream và xóa cache cá nhân. Chỉ redirect nội bộ; thời hạn/gửi lại OTP do server quyết định.

## 6. Chế độ CV/JD tự động

| Đầu vào | Hành vi |
| --- | --- |
| CV, không JD | career_reference; xác nhận vị trí, đối chiếu danh mục và JD mẫu đã duyệt |
| CV + JD | specific_jd; JD tải lên là nguồn yêu cầu chính |
| Chỉ JD/không CV | Yêu cầu CV trước khi tiếp tục |
| JD lỗi | Sửa/thay/bỏ JD rõ ràng; không tự fallback sang chỉ CV |

Không có bộ chọn chế độ. Frontend hiển thị suy luận; backend xác định lại theo tài liệu phiên. PDF/DOCX tối đa 10 MB/tệp, kiểm tra client và server; không dùng thứ tự kéo tệp để phân vai trò CV/JD. TXT chưa được chốt cho sản phẩm.

```mermaid
flowchart TD
    A[Đăng nhập] --> B[CV bắt buộc, JD tùy chọn]
    B --> C[Trích xuất và nhận diện ngôn ngữ]
    C --> D[Kiểm tra, hiệu chỉnh, xác nhận]
    D --> E{Có JD?}
    E -->|Không| F[Xác nhận vị trí mục tiêu]
    E -->|Có| G[Làm rõ yêu cầu JD]
    F --> H[Phân tích và dẫn chứng]
    G --> H
    H --> I[Chat và đề xuất chỉnh sửa]
    I --> J[Duyệt từng mục]
    J --> K[Lưu phiên bản, xuất PDF]
```

Chỉ CV: có thể chọn vị trí hoặc xác nhận tối đa ba gợi ý có lý do; thiếu căn cứ thì chọn thủ công. JD thiếu/mâu thuẫn cần làm rõ trước chấm. Ngôn ngữ đề xuất mặc định theo CV; giải thích và bản dịch theo lựa chọn đã chốt.

## 7. Kết quả, chat và phiên bản

- Ba mức: có bằng chứng / bằng chứng chưa đủ / chưa thấy bằng chứng. Không suy ra ứng viên không có kỹ năng chỉ vì CV không nêu.
- Điểm phản ánh tiêu chí hệ thống, không phải xác suất được tuyển. Nhận xét gắn đoạn CV, yêu cầu và nguồn.
- Chat streaming có phản hồi chờ, nút dừng và trạng thái chưa hoàn tất khi ngắt; giữ nội dung đã nhận. Không tự áp dụng sửa hoặc tính điểm thay Matcher.
- Reconnect lấy trạng thái server trước khi gửi tiếp; resume cần contract định danh/thứ tự tin nhắn. Không đưa token dài hạn vào URL.
- Duyệt từng đề xuất có nội dung gốc/mới, lý do, dẫn chứng. Chỉ báo đã lưu khi server xác nhận; bản gốc không bị ghi đè.
- Thêm/bỏ JD hoặc sửa đầu vào tạo phiên bản mới; kết quả cũ chỉ xem lịch sử, không áp dụng cho bản mới.
- Xuất phiên bản đã duyệt, một mẫu PDF trong bản đầu.

## 8. Trạng thái, lỗi và quyền riêng tư

Chuẩn bị → upload/trích xuất → chờ xác nhận → phân tích → kết quả → duyệt → lưu/xuất. Hiển thị bước thật từ server, không tạo phần trăm giả. Trạng thái UX cần ánh xạ contract backend.

Lỗi gần trường, giữ dữ liệu từng bước; mất mạng khác lỗi xử lý. Reload lấy trạng thái server; timeout không tạo phiên trùng, retry có giới hạn và idempotency. PDF ảnh/lỗi trích xuất có hướng dẫn nhập/sửa thủ công, chưa OCR.

Xóa hồ sơ cần xác nhận; chỉ hoàn tất khi server xác nhận xử lý dữ liệu/tệp liên quan. Consent huấn luyện riêng, mặc định không chọn; không hứa xóa ảnh hưởng khỏi mô hình đã train. Render CV/JD/chat an toàn, không thực thi HTML/chỉ dẫn trong dữ liệu; không commit secret hoặc CV thật.

## 9. Cấu trúc và rule frontend

```text
frontend/src/
├── app/           # Điều phối, router/providers/layout khi triển khai
├── pages/         # Ghép tính năng thành trang
├── features/      # auth, documents, analysis, chat, cv-editor, account
├── shared/
│   ├── ui/        # Component dùng chung, Brand, ThemeToggle
│   ├── styles/    # Tokens, responsive, theme
│   ├── lib/       # Quy tắc/hàm dùng chung
│   ├── api/       # HTTP/stream client khi tích hợp
│   └── config/    # Cấu hình công khai khi cần
└── mocks/         # Fixtures giả lập, ghi nhãn rõ
```

Chỉ tạo thư mục có nội dung. Shared không phụ thuộc ngược feature/page/app; tránh import nội bộ chéo feature. TypeScript strict; component PascalCase, hook/hàm camelCase, ESM, 2 khoảng trắng. Component không gọi fetch trực tiếp; API qua client chung/Gateway. Kiểm tra payload lúc chạy, tách server state/session/UI state, cache theo user/phiên bản. Không fallback mock khi API thật lỗi. Router/deep link và API client thật chưa được triển khai trong demo.

## 10. Responsive, accessibility và kiểm chứng

- Kiểm tra 375/768/1024/1440 px; tránh tràn ngang, chuyển sidebar sang menu mobile và cột so sánh/chat sang bố cục dọc.
- Focus rõ, label thật, keyboard và chọn tệp thay kéo-thả, trạng thái không chỉ dùng màu. Streaming thông báo theo cụm, tránh đọc từng ký tự.
- Chữ thường tương phản tối thiểu 4.5:1; kiểm tra light/dark riêng. Nút toggle không che nội dung/focus, giữ khoảng trống cuối trang.
- Chạy typecheck/build và kiểm thử phù hợp thay đổi; mock ngoài, hồ sơ giả lập. Kiểm thử mode, auth/refresh, ownership, version/duyệt, timeout/reload, streaming và xóa.
- Quy mô demo 10 người đồng thời, mục tiêu dưới 60 giây cần đo; không coi là kết quả đã đạt.

## 11. Hiện trạng và việc còn mở

Đã có landing, form auth demo, workspace, upload metadata, kiểm tra nội dung mẫu, kết quả cố định, chat theo chủ đề, duyệt mẫu, in PDF mẫu, consent/xóa demo, light/dark, hover và FAQ. Typecheck/build và 2 kiểm thử quy tắc đầu vào đã đạt ở lần triển khai trước; chưa kiểm chứng trực quan/E2E đầy đủ.

Chưa có auth/cookie thật, upload/trích xuất thật, AI, server persistence, ownership thực, resume stream, export PDF backend hoặc xóa/consent server. Demo mất dữ liệu khi reload; lưu và xuất chỉ minh họa. Lucide đã được dùng; router/cache/form/validation library và route cụ thể còn mở.

Cần đồng bộ contract Gateway/User/Workflow/Parser/Matcher/Advisor, cookie/CSRF/CORS và phiên bản/idempotency trước tích hợp. Không xem schema khái niệm hoặc tài liệu này là bằng chứng API đã chạy.

## 12. Tài liệu nguồn

- [Rule frontend](../../frontend/AGENTS.md).
- [Thiết kế frontend](../../frontend/docs/frontend-design.md).
- [Ghi chú triển khai UI](../../frontend/docs/ui-implementation.md).
- [Cách chạy và giới hạn demo](../../frontend/README.md).
- [Ngữ cảnh dự án](../learning/cv-jd-agent-context.md).
- [Kiến trúc CV/JD](../../architecture/cv-jd-agent-design.md).

Một số đoạn cập nhật theme trong README/ghi chú UI cũ bị lỗi ký tự và còn câu light-only. Bản tổng hợp này đối chiếu thêm ThemeToggle.tsx/theme.css để ghi đúng hiện trạng light/dark; không sao chép các đoạn lỗi.

## Tích hợp demo local ngày 2026-10-03

Frontend đã gọi User Service thật qua Vite proxy /auth và /health ở 127.0.0.1:5173 → 127.0.0.1:3001. Có đăng ký/xác minh/gửi lại/login/recovery, khôi phục phiên cookie khi reload, logout, sửa tên, consent và đổi mật khẩu. Access token chỉ ở bộ nhớ; request đồng thời refresh dùng chung, thử lại tối đa một lần; đổi mật khẩu không tự retry. CV/AI/chat/phiên bản vẫn demo riêng, không fallback API lỗi sang dữ liệu giả.

Hướng dẫn: frontend/docs/local-demo.md; launcher: scripts/start-demo.ps1; User Service có npm run doctor chỉ đọc cấu hình. Đã chuẩn bị migration và hai mẫu email OTP. 10 test frontend và 23 test backend đạt, frontend build đạt; frontend/proxy health HTTP 200, session không cookie 401, thiếu CSRF 403. Chưa có trình duyệt điều khiển để kiểm tra UI/E2E. Supabase Auth/JWKS hoạt động nhưng profiles/training_consents chưa có trong schema cache, người dùng xác nhận chưa cấu hình Supabase; chưa áp dụng migration hoặc sửa email templates và chưa kiểm chứng tài khoản thật.
