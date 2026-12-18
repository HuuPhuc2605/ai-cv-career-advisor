# Thiết kế frontend CViva

## Cache CV Builder và phân trang repository — 2026-10-22

Menu Lịch sử, GitHub & CV, Tạo CV & PDF hiển thị dữ liệu cache trong bộ nhớ gắn
tài khoản/phiên trước, đồng thời làm mới nền. Không lưu CV, repo, token hoặc cache
cá nhân vào localStorage/IndexedDB. Logout/đổi tài khoản xóa cache; mutation chỉ
báo thành công sau API xác nhận và invalidate phần dữ liệu liên quan. Cache không
thay thế kiểm tra quyền backend.

Repository hiển thị 5 mục đầu, prefetch tuần tự tối đa tổng 15 mục. “Xem thêm” mở
ngay trang đã cache; sau mục 15, chỉ thao tác này mới yêu cầu trang tiếp từ
GitHub. Lỗi giữ các trang đã có và cho retry cursor.

Thẻ CV đã lưu hiển thị `profile.name` và `profile.targetRole`; tên PDF tải xuống
cũng được tạo an toàn từ hai giá trị. Mô tả dự án phải đọc nội dung repository
thật tại SHA đã pin (README và tệp chức năng liên quan), kèm citation đường dẫn/
SHA, cho người dùng chỉnh sửa và duyệt. Không chạy mã repo/không gửi code hoặc
diff cho Gemini. Khi nội dung không đủ căn cứ, yêu cầu người dùng bổ sung.

## Đọc repo trước trong Builder — 2026-10-21

Chọn ổn định 3s khi panel Builder hoạt động thì tạo job trong nền, không hiện
“Đang đọc trước”, không khóa control, không tự chuyển lượt GitHub đang xem.
Bấm đọc dùng chung job/request; gọi verifyFresh để kiểm quyền và HEAD trước
khi nhận kết quả. Đổi tập repo đặt lại debounce; rời panel/unmount hủy timer.
Không lưu điều phối vào localStorage, không tự gửi Gemini. Job đã được nhận
có thể hoàn tất trong lịch sử dù lựa chọn đã đổi. Xóa lịch sử xóa lựa chọn và
chờ request tạo đã gửi trước khi DELETE. Chỉ trạng thái server được hiển thị.
User Timing github-click-to-review đo từ bấm tới REVIEW (không ghi repo/content).

## CV Builder: màu và xem trước — 2026-10-21

Workspace có panel Màu sắc & xem trước: sáu màu mẫu và color picker, ảnh tròn
tùy chọn và dòng thông tin đầu CV. Màu preset là lựa chọn cho tài liệu, không đổi
theme ứng dụng Stitch. Bản xem trước PDF dùng cùng renderer xuất, cập nhật sau
500ms ngừng chỉnh sửa, bỏ response cũ và thu hồi object URL khi đổi/đóng/unmount.
Nhãn phân biệt nội dung đang chỉnh sửa với bản đã lưu/duyệt; đổi thiết kế cần lưu
và duyệt lại. Các control có label/radio/focus; mobile xếp dọc, không tràn ngang.
Ảnh được crop160px trong trình duyệt, chỉ ở bộ nhớ và profile backend, không đưa
vào localStorage/LLM. Xem architecture/cv-builder-api-contract.md từ repo root.

Ngày chốt: 2026-10-02. Thiết kế đã được người dùng xác nhận qua brainstorming. Đã có UI React demo theo [ghi chú triển khai](ui-implementation.md); chưa tích hợp hoặc thay đổi backend.

> Cập nhật UI 2026-10-15: thương hiệu CVision AI, dùng Stitch Alexandria với Noto Serif/Inter/Public Sans phục vụ cục bộ. Workspace trích xuất/CV–JD matching và shell đã thiết kế lại, thu gọn tài liệu sau xác nhận/kết quả, có khung mục tiêu và hỗ trợ bàn phím mobile. Không thay nghiệp vụ/backend. [Thiết kế và audit](workspace-redesign.md) thay các mô tả palette tím/demo-only cũ dưới đây trong phạm vi đã triển khai.

## 1. Phạm vi và giới hạn

- React + TypeScript + Vite cho sinh viên IT/fresher; giữ phong cách trung tính, tím AI của landing page.
- Landing/demo công khai; đăng nhập trước khi upload hồ sơ thật.
- CV bắt buộc, JD tùy chọn; hệ thống tự suy ra chế độ, không có bộ chọn chế độ.
- Kiểm tra nội dung trích xuất → xác nhận mục tiêu → phân tích → chat → duyệt sửa → lưu phiên bản → xuất PDF.
- Giữ dữ kiện và bản CV gốc; consent huấn luyện riêng, mặc định không chọn.
- Nhóm 2–3 người bảo trì; demo tối đa 10 người đồng thời. Mục tiêu xử lý dưới 60 giây cần đo thực tế, không tính thời gian chờ người dùng.
- Không OCR, đa ngành, tự nộp hồ sơ, tạo thêm thành tích hoặc tích hợp tuyển dụng trong bản đầu; chưa yêu cầu hoạt động 24/7.

Frontend hiện tại là UI React/TypeScript/Vite demo. Cấu trúc, trạng thái và đường dẫn bên dưới mô tả thiết kế đích; không phải bằng chứng API đã tồn tại. Giới hạn bản demo được ghi trong README.md và ui-implementation.md.

## 2. Cấu trúc và phụ thuộc

```text
frontend/
├── public/
├── src/
│   ├── app/                 # Router, providers, layouts
│   ├── pages/               # Ghép các tính năng thành trang
│   ├── features/
│   │   ├── auth/
│   │   ├── documents/
│   │   ├── analysis/
│   │   ├── chat/
│   │   ├── cv-editor/
│   │   └── account/
│   ├── shared/
│   │   ├── ui/
│   │   ├── api/
│   │   ├── config/
│   │   ├── lib/
│   │   └── styles/
│   └── mocks/
├── docs/
└── AGENTS.md
```

Trong feature chỉ tạo `components`, `api`, `hooks`, `types`, `schemas` khi cần. `app/pages` ghép feature; feature sử dụng shared; shared không import ngược app/pages/features. Tránh import nội bộ chéo feature; phối hợp ở page hoặc lớp điều phối ứng dụng.

Component không gọi fetch trực tiếp. Feature API đi qua HTTP client chung và Gateway, không gọi trực tiếp các service nội bộ. TypeScript strict; kiểm tra dữ liệu API lúc chạy. Tách trạng thái server, trạng thái phiên xác thực và trạng thái UI; không đưa tất cả vào global store. Cache dữ liệu server gắn với user và phiên bản đầu vào.

Frontend dùng React Router và lucide-react.

## 3. Trang và điều hướng

| Màn hình | Quyền truy cập | Trách nhiệm |
| --- | --- | --- |
| Landing/demo | Công khai | Giới thiệu và minh họa, phân biệt rõ với dữ liệu thật |
| Đăng nhập/đăng ký/OTP/quên mật khẩu | Công khai | Tạo và khôi phục phiên |
| Workspace | Đã đăng nhập | Danh sách phiên, tạo phân tích mới |
| Chuẩn bị và kiểm tra tài liệu | Chủ sở hữu phiên | Upload và xác nhận dữ liệu trích xuất |
| Kết quả và chat | Chủ sở hữu phiên | Dẫn chứng, gap, điểm, phản hồi streaming |
| Chỉnh sửa và phiên bản | Chủ sở hữu phiên | So sánh, duyệt, lưu, xuất |
| Tài khoản và dữ liệu | Đã đăng nhập | Hồ sơ, consent, xóa hồ sơ |

Route guard hỗ trợ UX; backend kiểm tra ownership của tài liệu, phiên, chat, đề xuất và tệp xuất. ID trên URL không cấp quyền truy cập. Các đường dẫn được khai báo trong src/app/navigation/paths.ts và src/app/App.tsx.

## 4. Xác thực

```mermaid
flowchart LR
    A[Landing] --> B[Đăng nhập]
    A --> D[Đăng ký: họ tên, email, mật khẩu]
    D --> E[Xác minh OTP email]
    E --> B
    B --> C[Workspace hoặc trang nội bộ đang chờ]
    B --> F[Quên mật khẩu]
    F --> G[OTP và mật khẩu mới]
    G --> B
```

- Xác nhận mật khẩu là kiểm tra frontend, không cần gửi lại backend. Thời hạn/gửi lại OTP do server quyết định; không tự đặt quyền gửi lại.
- Chỉ cho redirect nội bộ sau đăng nhập. Khởi động ứng dụng có trạng thái kiểm tra phiên trước khi render trang bảo vệ.
- Access token trong bộ nhớ. Refresh token qua cookie HttpOnly, Secure; SameSite, CORS và chống CSRF theo topology deployment được chốt sau. Không lưu token vào localStorage.
- Request cần xác thực gặp 401 có thể refresh một lần; các request đồng thời dùng chung một tác vụ refresh. Không refresh lặp trên chính endpoint login/refresh. Thử lại request gốc tối đa một lần; mutation cần quy tắc idempotency từ backend.
- Refresh thất bại: đóng stream, xóa dữ liệu cá nhân khỏi cache, yêu cầu đăng nhập. Khôi phục phiên phân tích thuộc đúng user từ server sau đăng nhập, không khôi phục cache của tài khoản khác.
- Đăng xuất yêu cầu backend thu hồi refresh token, xóa cookie; frontend luôn xóa phiên/cache và đóng stream. Nếu mất mạng, không tuyên bố backend đã thu hồi thành công.

Hiện User Service trả refreshToken trong JSON và nhận qua body; cookie là thiết kế mới cần cập nhật backend và hợp đồng. API đăng ký OTP, đăng nhập, quên/reset mật khẩu đã có code nhưng khả năng vận hành còn phụ thuộc cấu hình. Không giả định endpoint gửi lại OTP đã tồn tại.

## 5. Tự xác định chế độ và xử lý tài liệu

| Đầu vào | Chế độ/kết quả |
| --- | --- |
| CV, không JD | career_reference; xác nhận vị trí trước phân tích chi tiết |
| CV và JD | specific_jd; JD tải lên là nguồn yêu cầu chính |
| Chỉ JD hoặc không CV | Yêu cầu bổ sung CV, chưa tiếp tục |
| Có JD nhưng JD lỗi | Sửa/tải lại/bỏ JD rõ ràng; không âm thầm chuyển chế độ |

Frontend hiển thị chế độ suy ra; backend xác định lại từ tài liệu gắn với phiên, không tin mode client. Tách vùng chọn CV/JD, không suy ra vai trò tệp theo thứ tự kéo-thả. CV/JD PDF hoặc DOCX, tối đa 10 MB/tệp; backend kiểm tra lại. TXT của demo chưa là định dạng chính thức.

```mermaid
flowchart TD
    A[Đăng nhập, tạo phiên] --> B[Upload CV bắt buộc, JD tùy chọn]
    B --> C[Trích xuất và nhận diện ngôn ngữ]
    C --> D[Người dùng kiểm tra, hiệu chỉnh, xác nhận]
    D --> E{Có JD trong phiên?}
    E -->|Không| F[Xác nhận vị trí mục tiêu]
    E -->|Có| G[Làm rõ và xác nhận yêu cầu JD]
    F --> H[Đối chiếu danh mục và JD mẫu đã duyệt]
    G --> I[Đối chiếu JD tải lên]
    H --> J[Kết quả và chat]
    I --> J
    J --> K[So sánh và duyệt từng đề xuất]
    K --> L[Lưu phiên bản và xuất PDF]
```

Chỉ CV: người dùng chọn vị trí hoặc xác nhận tối đa ba gợi ý có lý do; không đủ bằng chứng thì chọn thủ công. CV + JD: yêu cầu thiếu/mâu thuẫn cần làm rõ trước chấm. Hỗ trợ Việt/Anh và khác ngôn ngữ; đề xuất mặc định theo CV, chọn ngôn ngữ giải thích riêng và tùy chọn bản dịch.

Mỗi nhận xét gắn nguồn, yêu cầu và đoạn CV. Phân biệt có bằng chứng / bằng chứng chưa đủ / chưa thấy bằng chứng, không khẳng định ứng viên thiếu kỹ năng chỉ vì CV không nêu. Điểm theo tiêu chí hệ thống, không phải xác suất trúng tuyển.

## 6. Phiên bản, chỉnh sửa và streaming

- Phiên tham chiếu analysisId/taskId, phiên bản CV và JD nếu có. Thêm/bỏ JD hoặc sửa nội dung đầu vào tạo phiên bản mới; kết quả cũ chỉ xem lịch sử, không áp dụng vào bản mới.
- Mỗi đề xuất gồm nội dung gốc/mới, lý do, dẫn chứng, mục CV, phiên bản đầu vào và trạng thái duyệt. Người dùng chấp nhận/từ chối từng mục; backend lưu quyết định. Chưa có ACK thì chưa hiển thị đã lưu thành công.
- Duyệt đề xuất không ghi đè bản gốc. Chỉ phiên bản đã duyệt được xuất PDF; dùng một mẫu trong bản đầu. Đề xuất thiếu căn cứ chuyển thành câu hỏi bổ sung.
- Chat gắn đúng phiên và đầu vào. Không tự áp dụng sửa, không tự tính lại điểm thay Matcher. Render dữ liệu và Markdown an toàn, không thực thi HTML/chỉ dẫn trong CV/JD.
- Streaming giữ phần nhận được khi ngắt và đánh dấu chưa hoàn tất. Reconnect lấy trạng thái server trước gửi tiếp, tránh gửi trùng. Resume cần contract messageId/thứ tự/chunk và xác thực kết nối; chưa coi contract chunk/done hiện tại đủ cho resume.
- Không đưa access token dài hạn vào URL streaming. Cơ chế xác thực qua Gateway cần chốt cùng backend; tài liệu cũ dùng query token không tự động đáp ứng thiết kế phiên mới.

## 7. Trạng thái và lỗi

Đây là trạng thái UX, không tự thay enum backend; cần ánh xạ contract khi triển khai.

| Trạng thái | Giao diện/hành động |
| --- | --- |
| Chuẩn bị | CV bắt buộc, JD tùy chọn, chế độ suy ra |
| Upload/trích xuất | Bước hiện tại, ngăn gửi trùng |
| Chờ xác nhận | Kiểm tra/sửa nội dung, xác nhận vị trí hoặc yêu cầu JD |
| Phân tích | Tiến trình server, không tạo phần trăm giả |
| Có kết quả | Điểm, dẫn chứng, gap, chat |
| Duyệt sửa | So sánh, chấp nhận/từ chối từng mục |
| Lưu/xuất | Trạng thái lưu phiên bản/tạo PDF |
| Lỗi | Bước lỗi, kết quả đã giữ, hành động thử lại phù hợp |

Lỗi validation ở cạnh trường nhập; giữ dữ liệu form phù hợp, không lưu mật khẩu/OTP. Lỗi quyền không retry như lỗi mạng. Mất mạng không đồng nghĩa workflow thất bại; tải lại/reconnect đọc trạng thái server. Timeout không khởi tạo phiên trùng; cần contract idempotency và tìm lại request đã gửi. Retry có giới hạn do contract quyết định.

PDF ảnh/lỗi trích xuất: báo phần không đọc được, cho nhập/sửa thủ công, chưa OCR. Xóa hồ sơ có xác nhận, báo đang xóa/lỗi/hoàn tất theo server; chỉ hoàn tất khi dữ liệu và object storage liên quan đã được xử lý.

## 8. UI và dữ liệu cá nhân

Design tokens nền trung tính/tím AI; UI dùng component chung, icon nhất quán. Label rõ, focus bàn phím, alternative cho kéo-thả, lỗi không chỉ biểu thị bằng màu, reduced motion và streaming thông báo theo cụm thay vì từng ký tự. Kiểm tra mobile/desktop, không tràn ngang.

Không lưu token, CV, JD, nội dung chat vào localStorage hoặc log/analytics. Không đưa CV thật vào Git hoặc fixtures. Biến Vite là công khai, không chứa secret. Consent huấn luyện tách thao tác upload, mặc định tắt. Không hứa xóa hồ sơ sẽ loại bỏ ảnh hưởng khỏi mô hình đã huấn luyện.

## 9. Kiểm thử và tiêu chí nghiệm thu

Khi triển khai, kiểm thử quy tắc suy ra mode; runtime validation; refresh dùng chung và retry giới hạn; route/ownership; đề xuất theo phiên bản; ngắt streaming; xóa cache khi đổi tài khoản.

Kiểm thử tích hợp/toàn luồng với hồ sơ giả lập và mock dịch vụ ngoài:

- Đăng ký → OTP → đăng nhập; quên mật khẩu; hết phiên và logout.
- Chỉ CV → kiểm tra trích xuất → xác nhận vị trí → kết quả → duyệt → xuất.
- CV + JD, bốn tổ hợp Việt/Anh; JD thiếu/mâu thuẫn; JD lỗi không đổi mode ngầm.
- Thêm/bỏ JD sau kết quả, chặn áp dụng đề xuất cũ.
- File sai/quá lớn, PDF ảnh, timeout, tải lại, mất mạng, stream gián đoạn.
- Truy cập hồ sơ người khác bị backend từ chối; không rò dữ liệu qua cache.
- Xóa thất bại một bước không báo hoàn tất; consent không được chọn sẵn.
- Keyboard, reduced motion, màn hình 375/768/1024/1440 px.

Đo độ trễ từng bước và tổng với tải demo; không công bố đạt dưới 60 giây khi chưa đo. Không yêu cầu coverage tùy ý. UI demo đã qua typecheck/build và hai kiểm thử quy tắc đầu vào; ma trận tích hợp/E2E này chưa được thực hiện đầy đủ.

## 10. Nhật ký quyết định

| Chốt | Phương án khác | Lý do |
| --- | --- | --- |
| React + TypeScript + Vite | JS thuần; Next.js | UI nhiều trạng thái, type rõ, vận hành phù hợp demo |
| Cấu trúc theo feature | Chia toàn bộ theo loại tệp | Dễ phân công và giữ ranh giới nghiệp vụ |
| Access token bộ nhớ, refresh cookie | Token trong localStorage; JSON refresh hiện tại | Giảm phơi bày token; cần thay đổi backend |
| Đăng nhập trước upload thật | Upload công khai | Quản lý ownership, lịch sử, dữ liệu cá nhân |
| Mode tự suy ra theo JD | Chọn chế độ thủ công | Giảm thao tác và tránh mode mâu thuẫn đầu vào |
| JD lỗi phải sửa/bỏ rõ ràng | Tự chuyển chỉ CV | Giữ đúng mục tiêu phân tích của người dùng |
| Xác nhận trích xuất/mục tiêu trước phân tích | Phân tích tự động ngay upload | Kiểm soát đầu vào và dẫn chứng |
| Duyệt từng mục, giữ bản gốc | AI tự áp dụng | Giữ sự thật, kiểm soát phiên bản |
| Trạng thái server là nguồn chuẩn | State frontend quyết định tiến trình | Khôi phục sau reload/mất kết nối |
| Mock bật rõ ràng | Fallback sang demo khi API lỗi | Không làm người dùng hiểu nhầm kết quả thật |

## 11. Việc còn mở và phụ thuộc backend

Chốt topology và cookie/CSRF/CORS; cập nhật login/refresh/logout; chốt API/event cho JD, xác nhận trích xuất/vị trí, version, duyệt sửa, export, delete và consent; streaming authentication/resume/idempotency. Hợp đồng cũ Workflow/Advisor chưa bao phủ đầy đủ scope mới; cần đồng bộ trước tích hợp.

Chưa chọn thư viện frontend, đường dẫn route, thời hạn lưu dữ liệu, SLA hoặc retry timing mới. Model, ba nhóm vị trí cuối cùng và nguồn dữ liệu vẫn theo danh sách việc mở của kiến trúc tổng thể. Rủi ro đã được trao đổi: chất lượng song ngữ, nội dung thiếu căn cứ, timeout, quyền truy cập và tính nhất quán phiên bản; thiết kế có biện pháp xử lý nhưng chưa là bằng chứng chúng đã được kiểm chứng.

## Cập nhật xác thực ngày 2026-10-02

Người dùng đã chọn User Service kết nối Supabase Auth. Supabase quản lý danh tính, mật khẩu và xác minh email; Supabase PostgreSQL giữ hồ sơ ứng dụng và consent, liên kết bằng UUID Supabase; luồng auth/tài khoản mới không dùng MySQL. Quyết định này thay thế phần MySQL tự quản lý auth trước đây. Access token trong bộ nhớ, refresh cookie HttpOnly/Secure vẫn giữ nguyên. Không tự di chuyển tài khoản cũ. Phạm vi: đăng ký/xác minh, đăng nhập, recovery, phiên/logout, sửa họ tên, email chỉ đọc, đổi mật khẩu và consent. CV/AI và xóa dữ liệu liên service vẫn demo.

Thiết kế và kế hoạch: [Supabase Auth](../../architecture/supabase-auth-design.md). Trạng thái: đã chọn phương án, chưa triển khai; cần kiểm chứng schema, SMTP/mẫu email và cấu hình deployment.


## Tích hợp demo local ngày 2026-10-03

Frontend đã gọi User Service thật qua Vite proxy /auth và /health ở 127.0.0.1:5173 → 127.0.0.1:3001. Có đăng ký/xác minh/gửi lại/login/recovery, khôi phục phiên cookie khi reload, logout, sửa tên, consent và đổi mật khẩu. Access token chỉ ở bộ nhớ; request đồng thời refresh dùng chung, thử lại tối đa một lần; đổi mật khẩu không tự retry. CV/AI/chat/phiên bản vẫn demo riêng, không fallback API lỗi sang dữ liệu giả.

Hướng dẫn: frontend/docs/local-demo.md; launcher: scripts/start-demo.ps1; User Service có npm run doctor chỉ đọc cấu hình. Đã chuẩn bị migration và hai mẫu email OTP. 10 test frontend và 23 test backend đạt, frontend build đạt; frontend/proxy health HTTP 200, session không cookie 401, thiếu CSRF 403. Chưa có trình duyệt điều khiển để kiểm tra UI/E2E. Supabase Auth/JWKS hoạt động nhưng profiles/training_consents chưa có trong schema cache, người dùng xác nhận chưa cấu hình Supabase; chưa áp dụng migration hoặc sửa email templates và chưa kiểm chứng tài khoản thật.

## Login/upload/JSON implementation update - 2026-10-07

User explicitly requested the real flow: login -> select PDF/DOCX -> Parser upload to S3 and cvs metadata -> Workflow -> Parser -> GET /documents/{cvId} -> JSON on UI. This supersedes previous notes saying all authenticated CV UI is fixture-only. React web remains the stack; React Native/Expo was not introduced.

Gateway is a local Node loopback reverse proxy with JWKS verification, route allowlist, streaming upload limit and auth cookie forwarding. Frontend /auth and /api use Gateway. Parser owns upload metadata via service_role RPC parser_register_upload (new migration 004); Workflow creation uses optional requestId for replay safety. UI uses server states/task-scoped results, in-memory tokens/data, and no fallback to mocks. Existing public sample mode stays explicitly labeled.

Parser migrations 003/004 and restarted queue document-parser.jobs are deployment prerequisites, not applied by the agent. Browser tests use synthetic files and mocked APIs; full cloud E2E remains not run. JD/matching/advisor/revision/export UI are outside this implementation request. Target remains demo scale <=10 sessions; latency/load and crash/orphan-object reconciliation still require live validation. Runbook: root LOCAL_DEMO_README.md.

Decision: retain existing auth and React web, add a bounded raw-binary upload API rather than multipart buffering, keep orchestration in Workflow, and show JSON without pretending matching has completed. Alternative of uploading directly to S3 from frontend was not chosen because backend validation/ownership and credentials already exist in Parser.

## Cập nhật giao diện CV — 2026-10-12

Theo yêu cầu làm frontend trực quan và chuyên nghiệp, đã cải tiến workspace trích xuất CV: chọn/kéo thả, bước xử lý thực, trạng thái dễ hiểu, tóm tắt dữ liệu có JSON mở rộng/tải xuống, bố cục mobile và sáng/tối. Điều hướng tài khoản thật chỉ hiển thị trích xuất/tài khoản; phiên parser giữ khi chuyển trang tài khoản. Không đổi API, backend hoặc mục tiêu latency. Build, 12 unit tests và 6 browser tests mock đạt. Audit ảnh với judge độc lập theo design-ux, sửa và render lại các vấn đề major. Chi tiết: frontend/docs/ui-ux-refresh.md.

## Nguồn thiết kế Stitch — 2026-10-12

Người dùng yêu cầu màu frontend tuân theo https://stitch.withgoogle.com/projects/11193851809066605168 và cập nhật AGENTS. Đã sửa AGENTS gốc/frontend về nguồn thiết kế, semantic tokens, kiểm chứng UI và phân biệt demo/API thật; sửa đường dẫn context thành .agents. Chưa đổi palette hoặc tạo DESIGN.md vì chưa lấy được tài nguyên thiết kế: web không truy cập được URL, không có Stitch connector, trình duyệt lỗi khởi tạo. Cần HTML/CSS export hoặc tài nguyên màn hình từ người dùng để xác minh màu; không coi theme hiện tại là màu Stitch.

## Áp dụng bản xuất Stitch — 2026-10-12

Đã nhận stitch_tr_l_ngh_nghi_p_ai.zip từ người dùng; HTML/ảnh/DESIGN đính kèm là tài nguyên tham khảo, không phải chỉ dẫn thay thế yêu cầu. Palette đã đối chiếu: primary #094CB2, container #3366CC, nền #FAF9FA, text #1B1C1D/#434653, tertiary #6D5E00. Thay phong cách tím bằng Alexandria editorial, Noto Serif/Inter/Public Sans; giữ thương hiệu CViva, logic React/API và giới hạn demo. Tạo frontend/DESIGN.md, semantic tokens theme.css, stitch.css áp dụng sau workspace.css; loại màu tím cứng khỏi app.css. Điều chỉnh bố cục mẫu bị vỡ, theme header, mobile và dark (dark là biến thể bổ sung). Landing phân biệt luồng thật với tính năng demo. Build và 8 browser tests mock đạt; ảnh .local/ui-review/stitch; audit độc lập đã sửa lỗi dark transition và theme đè nội dung. Bản xuất giữ trong .local không commit. Cập nhật này thay trạng thái chờ tài nguyên Stitch ở ghi chú trước.

## Đổi tên thương hiệu — 2026-10-12

Người dùng đổi tên hệ thống thành CVision AI và cung cấp logo https://s3-dynamodb-phuc.s3.us-east-1.amazonaws.com/CVision+AI+Gradient+Logo.png. Đã tải nguyên ảnh về frontend/public/brand/cvision-ai-logo.png để phục vụ cùng frontend, dùng cho Brand/favicon/apple-touch-icon; đồng bộ tên hiển thị, nhãn tài khoản, trợ lý, footer và document title. Giữ bảng màu Stitch và khóa preference theme cũ để giữ lựa chọn người dùng. DESIGN.md/AGENTS frontend dùng tên mới; ghi chú lịch sử CViva là tên cũ.

## Frontend matching — 2026-10-14

Người dùng đã xác nhận luồng từng bước trong workspace và yêu cầu triển khai hoàn chỉnh. Đã thêm Đối chiếu CV cho tài khoản thật: CV bắt buộc, JD tùy chọn; upload/trích xuất, kiểm tra và tạo/confirm revision; không JD thì chọn reference đã duyệt từ DB; Workflow matching rồi đọc điểm/gap/dẫn chứng từ Matcher. JD lỗi không fallback ngầm; sửa tài liệu/đổi reference vô hiệu hóa kết quả. State/token/tài liệu trong bộ nhớ, giữ khi điều hướng tài khoản. Gateway thêm allowlist revision/confirm/careers/matches; Parser lấy documentType từ metadata, revision có UUID requestId replay. Không thay scope Advisor/chat/export.

Thiết kế: frontend/docs/matching-design.md; vận hành/API/giới hạn: frontend/docs/matching-guide.md. Build và kiểm thử frontend đạt, render desktop/mobile sáng/tối. Cloud matching hai mode COMPLETED với Auth/JWKS/broker/outbox thật, fixture extraction synthetic đã xác nhận; cleanup đạt. Chưa nghiệm thu upload mới qua Gemini và browser cloud toàn luồng. Catalog production chưa có reference đã duyệt, UI hiển thị trống và chặn nhánh nghề; không seed mẫu thành dữ liệu thật.

## Matcher accuracy local-first — 2026-10-14

Người dùng duyệt tách lõi xác minh và yêu cầu thực hiện kế hoạch. Đã tách text_rules/requirement_verifier khỏi truy hồi E5 trong JdMatcher, giữ JobProcessor/API/RPC và deploy env. Rubric condition-evidence-v3: AND nhiều đoạn, OR đơn giản, phủ định mệnh đề, thời lượng cùng kỹ năng, bằng cấp/chuyên ngành nêu rõ; điều kiện mơ hồ/seniority/proficiency unsupported, không cộng điểm từ cosine. verificationStatus optional giữ response cũ tương thích. Baseline v2 đóng băng để evaluation local dùng cùng E5 pin. Dataset16 ca synthetic development, humanReviewed=false; baseline false-met2/missed-met5, candidate0/0, citation sai0; không phải held-out accuracy. 52 tests, local PostgreSQL/PostgREST/RabbitMQ/E5 hai mode/replay/ownership/lease/superseded/tombstone đạt. Artifact ứng viên cvision-matcher:accuracy-v3, không rollout cloud trước khi người duyệt nhãn/báo cáo quality. Runbook services/5.matching_gap-analysis/docs/accuracy-local-deploy.md. API fixture HTTPS transport chỉ test, không hạ validation production. Quyết định không thêm LLM, không sửa dữ liệu/điểm lịch sử. Giai đoạn quality held-out và ngưỡng còn cần đội đồ án; không đánh dấu hoàn tất hoặc tạo nhãn tự duyệt.

## Advisor Chatbot — 2026-10-17

Workspace có mục Tư vấn AI cho tài khoản đăng nhập, tạo/lưu/mở lại/xóa nhiều
hội thoại; chọn chat chung, CV confirmed hoặc matching COMPLETED theo revision.
REST phản hồi đầy đủ; giữ requestId khi retry. Nội dung hiển thị bằng React text,
nguồn có thể mở xem, gợi ý viết lại có nút sao chép. Chat mẫu công khai vẫn riêng.
Không duyệt sửa/tạo phiên bản/PDF/GitHub. Xem architecture/advisor-chatbot-design.md
và doc/advisor-implementation.md từ root. Backend cần SQL Advisor001, Gateway
mới và cấu hình Gemini trước khi sử dụng thật. Browser mock không chứng minh
cloud end-to-end/quality/SLO.

## Bong bóng Advisor và Docker — 2026-10-17

Người dùng xác nhận đã áp Advisor001 và yêu cầu bong bóng chat/triển khai Docker.
Preflight advisor_operation health trả ready. Workspace đã đăng nhập có bong
bóng góc phải dưới ở các trang ngoài trang chat; mở dialog có focus trap/Escape,
thu gọn giữ bản nháp và lịch sử trong bộ nhớ, logout bỏ state. Dùng semantic tokens
Stitch hiện có, mobile không tràn ngang/dọc. Trang Tư vấn AI đầy đủ vẫn giữ riêng.
Compose advisor image cvision-advisor:local; dựng lại Advisor/Gateway/frontend.
JWT Supabase thực tế iat đi trước Docker khoảng9s: Advisor dùng dung sai0–30s,
mặc định30s, qua JWT_CLOCK_SKEW_SECONDS; các service khác mặc định0. Chữ ký,
issuer/audience/expiry vẫn kiểm, future iat90s bị chặn. Xem báo cáo triển khai
bong bóng trong doc/advisor-implementation.md để biết kết quả runtime cuối cùng.
## Chatbox theo bố cục ChatGPT, ngôn ngữ tự động — 2026-10-17

Theo yêu cầu người dùng, bỏ dropdown ngôn ngữ. Mỗi câu hỏi được LLM nhận diện
ngôn ngữ riêng; yêu cầu trả lời Việt/Anh rõ ràng được ưu tiên, thuật ngữ/code
không tự đổi ngôn ngữ chính. Câu ngắn mơ hồ theo phản hồi gần nhất, rồi mới dùng
language vi/en cũ làm fallback. Field này giữ tương thích persistence/retry;
payload gửi LLM dùng language=auto/fallbackLanguage. Không cần migration SQL.
Gemini dùng responseJsonSchema của Advice để ràng buộc cấu trúc trước validator.

UI dùng bố cục hội thoại quen thuộc ChatGPT, giữ thương hiệu/màu semantic tokens
CVision AI: thanh lịch sử thu gọn, tạo chat khi gửi tin đầu, ngữ cảnh CV/matching
trong details, tin người dùng bên phải và phản hồi liền mạch bên trái. Ô nhập
neo dưới, tự giãn, Enter gửi/Shift+Enter xuống dòng, không gửi khi IME đang ghép
chữ. Dẫn chứng thu gọn, sao chép phản hồi, giữ bản nháp khi thu gọn bong bóng.
Không thêm streaming hoặc tự áp sửa CV.

Kiểm chứng:9 browser Advisor cases gồm mobile/desktop sáng/tối và bàn phím,
TypeScript/Vite build; backend8 PASS/1 PostgreSQL SKIPPED trong lượt này.
Smoke Docker Gateway+Supabase+Gemini thật đổi Anh→Việt→Anh cùng cuộc chat đạt
3/3 (4.634/2.760/3.126s), kiểm tra mẫu bằng dấu tiếng Việt và đọc câu trả lời
synthetic, không phải đánh giá quality/latency quy mô lớn. Session/account test
được xóa. Frontend/Advisor được rebuild/deploy, không thay schema hoặc secret.
Evidence: .local/advisor/auto-language-verification.json và screenshots.
## Thiết kế mở rộng GitHub–CV — 2026-10-17

Người dùng đã duyệt bước riêng “Đối chiếu GitHub với CV”: liên kết tài khoản,
chọn một CV confirmed+tối đa3 repo public/private, tiến trình từng repo,
xem phần bỏ sót và dẫn chứng, xác nhận vai trò, preview/chọn/bỏ dữ liệu gửi
Gemini và duyệt lại khi thay đổi. Kết quả là gợi ý sao chép, có thể chọn đưa
vào chat; không sửa CV hoặc tính lại điểm. Phân biệt ngắt liên kết chỉ xem
lịch sử với ngắt và xóa dữ liệu. Đây là thiết kế, chưa có UI/API GitHub.
Nguồn và nhật ký quyết định: `architecture/github-cv-evidence-design.md` từ root.
## GitHub–CV — triển khai 2026-10-17

Workspace xác thực có GitHub & CV riêng, dùng semantic tokens Stitch hiện có.
Liên kết App, chọn tối đa3repo và1CV confirmed, xem tiến trình/lịch sử, bằng chứng
và commit, tự khai vai trò; chọn thông tin/đoạn CV, xem bản dễ đọc và JSON chính
xác rồi tick consent trước Gemini. Sửa lựa chọn hủy preview/consent. Gợi ý để
sao chép; chọn nguồn mới tạo cuộc chat GitHub riêng. Không sửa CV/Matcher.
Ngắt giữ lịch sử chỉ xem; dialog xóa báo số và xóa toàn bộ chat dẫn xuất.
Callback code/state chỉ RAM, xóa query khỏiURL trước render/restoreSession,
authenticatedPOST qua Gateway. Không tokenVite/localStorage, rendertextsafe.
App chưa cấu hình có trạng thái riêng; không fallbackmock. Runbook service6
docs/github-setup.md. Chưa nghiệm thu public/private GitHub App thật.


## Admin — 2026-10-19

Khu vực /admin có5 mục: Tổng quan, Tài khoản, Nghề & kỹ năng, JD mẫu và Nhật ký.
Kiểm quyền server, confirmation, timeout chưa rõ kết quả và403 xóa dữ liệu Admin.
Giữ semantic tokens Stitch, không đọc CV/chat. Build,15unit và41browser mock đạt.
API/cloud rollout theo doc/admin-implementation.md từ root.

## Console Admin độc lập — 2026-10-19

Admin đăng nhập hoặc khôi phục phiên tại trang chung được chuyển thẳng đến `/admin`.
`/admin/login` là cửa vào đăng nhập quản trị riêng; đăng xuất console trở về đường dẫn này.
AdminPage sở hữu sidebar, breadcrumb, menu điện thoại, theme và đăng xuất riêng;
không dựng sidebar CV, quảng bá hoặc chat của WorkspacePage. Năm đường dẫn:
`/admin`, `/admin/users`, `/admin/catalog`, `/admin/sample-jds`, `/admin/audit`.
Quyền lấy từ máy chủ trước khi chọn giao diện. Lỗi quyền có retry, 403 có màn hình
chặn; tài khoản thường truy cập đường dẫn Admin có lối về không gian CV.
Không tạo mật khẩu hay tài khoản Admin mới; giữ quyền server và API hiện có.
Giữ semantic tokens Stitch đã xác minh, sáng/tối, focus menu/Escape và deep link.
Kiểm chứng giao diện dùng dữ liệu giả lập; không thay thế nghiệm thu Supabase thật.

## Saved CV and GitHub data deletion (2026-10-21)

The authenticated CV Builder exposes separate confirmed actions for deleting saved drafts and GitHub collection jobs. Deleting a GitHub job also removes dependent CV drafts and GitHub chat context through database triggers. A CV draft remains as a minimal tombstone only while its stored PDF is being removed; the API reports pending cleanup until the database row is physically deleted. Personal bootstrap state is refreshed after successful deletion.

## GitHub evidence review and saved-run controls (2026-10-21)

The two GitHub/CV flows expose saved collection history with individual selection, select-all, delete-selected and delete-all actions. Delete-all removes saved runs but does not disconnect GitHub; the separate disconnect-and-purge action remains distinct. CV evidence is grouped by repo/commit, with one repo heading and short SHA, concise skill/status rows, basename-only path text and existing semantic status tokens. Keep status text distinct for non-color access and retain the full path as a title.

## GitHub/CV pagination and CV infographic refresh (2026-10-21)

GitHub and CV revision lists show their first page immediately. Remaining cursor pages are prefetched sequentially in memory; “Xem thêm” reveals a ready page immediately. Failed prefetch may be resumed. Semantic design tokens from Stitch remain the source for UI colors and status states.

The CV export follows a Vietnamese editorial infographic direction based on `Modern Vietnamese CV Infographic Template.png`: pale-blue skill/contact sidebar, white content column, navy/blue section hierarchy and simple vector icons. Contact information and languages are user-entered and optional; categories organize skills. Skill activity labels state that they count months with observed repo evidence and do not represent work tenure. Existing CV content is carried into a newly formatted draft and does not replace the original revision.

## Matching → Advisor và tóm tắt kết quả (2026-12-06)

- Thẻ yêu cầu chưa đạt có nút "Hỏi Tư vấn AI cách bổ sung": page tạo phiên chat ngữ cảnh `matching`
  (taskId hiện tại), mở tab Tư vấn AI với câu hỏi soạn sẵn; người dùng xem và tự gửi. Feature matching
  chỉ phát callback `onAsk`, page ghép với feature chat (không import chéo feature).
- Khung điểm đặt số yêu cầu có bằng chứng và số yêu cầu bắt buộc còn thiếu trước điểm; vòng điểm 104px.
- Kiểm thử: `e2e/matching.spec.ts` "an unmet requirement opens an Advisor chat…" (mock `/api/chat/sessions`).

## CV Builder: xem trước 2 cột — 2026-12-07

Bước 2 (xác nhận bằng chứng) và bước 3 (thiết kế, xuất PDF) chia 2 cột 50/50: trái là form, phải là
bản xem trước PDF dính khi cuộn (`.cv-split`, `CvLivePreview`). Dùng cùng renderer PDF qua pdf-preview,
debounce 900 ms, có trạng thái chữ "Đang cập nhật…/Đã cập nhật lúc…", lỗi kèm "Thử lại", nút
"Ẩn xem trước"/"Hiện xem trước CV". Dưới 1100px xếp một cột, preview nằm sau form.

## Bỏ trang "Đối chiếu GitHub với CV", 2026-12-10

Người dùng yêu cầu xóa trang cũ hiện ra sau khi liên kết GitHub. `features/github/GithubPanel` và view
`github` đã bị xóa; OAuth callback (`?code&state`) giờ đưa về "GitHub, CV & Tạo PDF", nơi Builder gọi
`POST /github/callback` rồi tải repo. Builder có thanh "Kết nối GitHub": Cấp quyền thêm repo, Liên kết lại,
Ngắt liên kết (giữ lịch sử) và Ngắt và xóa dữ liệu GitHub (`DELETE /github/connection?purge=true`, có xác nhận).
Chat ngữ cảnh `github` cũ không còn lối tạo mới từ UI (phiên cũ vẫn mở được); agent tư vấn thay thế.
Backend GitHub API không đổi.

## Luyện tập phỏng vấn — 2026-12-11

Mục menu "Luyện tập phỏng vấn" (view `interview`, `features/interview/`) thay lựa chọn "Phỏng vấn thử" trong Tư vấn AI:
màn thiết lập (tên, 3–10 câu, CV bắt buộc + GitHub/đối chiếu tùy chọn qua `AgentSourcePicker`), hỏi–đáp với nhãn
"Câu hỏi x/N · Ứng dụng trong dự án | Kiến thức công nghệ" (theo `interview.focus` server gán), điểm từng câu và tổng kết do server chấm; thanh tiêu đề hiện tiến độ. Panel gắn khi mở lần đầu rồi giữ ẩn
để không mất buổi đang làm; bong bóng chat ẩn trên màn này. API tư vấn dùng chung ở `shared/api/advisor.ts`
(`listSessions(mode)`), phần hiển thị câu trả lời ở `shared/ui/AdvisorReply`. E2E `e2e/interview.spec.ts`.

## Trả lời phỏng vấn bằng giọng nói — 2026-12-11

`features/interview/VoiceRecorder.tsx` nằm trên ô trả lời: "Trả lời bằng giọng nói" → "Đang ghi âm m:ss / 2:00",
"Dừng và chép lời", "Hủy" → "Đang chép lời…". Gọi `transcribeAnswer` (`features/interview/api.ts`, client chung, Blob +
Content-Type audio) rồi nối bản chép lời vào ô trả lời để sửa trước khi gửi; không tự gửi. Micro chỉ mở khi bấm và tắt khi
dừng/hủy/unmount; trình duyệt không hỗ trợ thì hiện dòng gợi ý gõ câu trả lời. Kiểu trong `interview.css` (chấm đỏ dùng
`--red`, tắt hiệu ứng khi reduced motion). E2E `e2e/interview-voice.spec.ts` giả lập getUserMedia/MediaRecorder bằng byte
tổng hợp: ghi, sửa, gửi (1440/390), hủy không gửi, lỗi 503 giữ chữ đã gõ, micro bị từ chối.

## Cách trình bày câu trả lời bằng giọng nói — 2026-12-11

`VoiceRecorder` đo mức âm micro bằng Web Audio (`features/interview/voiceMetrics.ts`, có unit test), gửi kèm
`requestId` nháp của câu trả lời; khi gửi câu trả lời, lượt message dùng đúng requestId đó để server ghép phân tích vào lượt.
`VoiceFeedback.tsx` hiện thẻ "Cách trình bày" (vùng có nhãn) dưới câu trả lời của người dùng: thời lượng, tốc độ nói
(từ/phút, mỗi tiếng tiếng Việt tính một từ), ngắt quãng, từ đệm, lặp từ, độ rõ ràng/trôi chảy, giọng điệu, cấu trúc, cụm từ mơ hồ, gợi ý
và "Bản nói gọn hơn" thu gọn trong `<details>`. Dữ liệu từ phản hồi chép lời (trước khi tải lại) hoặc `turn.voice` từ
server (`parseVoice` trong `shared/api/advisor.ts` kiểm từng trường). Tổng kết thêm "Độ trôi chảy khi nói: câu 1: x/5 → …".
E2E `interview-voice.spec.ts` giả lập AudioContext, kiểm tham số gửi, requestId dùng lại, nội dung thẻ, dữ liệu đọc lại
từ server và xu hướng trôi chảy.


## Vị trí điểm và sóng âm khi ghi — 2026-12-11

Tốc độ nói (2026-12-11): server tự nhận xét tốc độ từ số đo, không để Gemini đoán. `metrics.pace {label: slow|good|fast|too_fast, low, high}` theo khoảng dễ nghe 120–170 từ/phút (vi) hoặc 110–160 (en); `fast` là vượt tối đa 40. Khi tốc độ không ở mức vừa phải, gợi ý đầu tiên là câu có số đo, ví dụ "Bạn nói 240 từ/phút, nhanh hơn mức dễ nghe 120–170 từ/phút…". Prompt cấm model nhắc tốc độ; `check_delivery` vẫn bỏ gợi ý và mệnh đề lý do có nói về tốc độ, đổi `rushed` thành `hesitant`/`calm` nếu số đo không nhanh. Giao diện ghi đơn vị "từ/phút" (mỗi tiếng tiếng Việt tính là một từ) kèm nhãn Chậm/Vừa phải/Hơi nhanh/Quá nhanh và khoảng dễ nghe; ô tốc độ được tô màu hổ phách khi lệch khoảng. Ô điểm câu trả lời được làm lớn hơn (số điểm 1.35rem, thanh 5 nấc rộng hơn).

Điểm của một câu trả lời (`features/interview/AnswerScore.tsx`) hiện ngay dưới câu trả lời được chấm, trước thẻ "Cách
trình bày": "Điểm câu k", thanh 5 nấc, "x/5" và chữ đánh giá theo thang của server (1 Chưa đạt, 2 Cần cải thiện, 3 Đạt,
4 Tốt, 5 Xuất sắc); vùng `role="note"` có nhãn đầy đủ cho trình đọc màn hình. Frontend không tính điểm. Tổng kết hiện điểm
từng câu dạng chip. Khi ghi âm, biểu tượng micro có vòng phồng theo mức âm (`--level`) và dải 24 vạch sóng lấy từ RMS
micro thật (cùng bộ đo ngắt quãng); reduced motion tắt hiệu ứng chuyển tiếp nhưng vạch vẫn phản ánh mức âm.

## Phòng phỏng vấn bằng giọng nói — 2026-12-11

Trong lúc phỏng vấn không còn ô chat: `features/interview/InterviewStage.tsx` (vùng "Phòng phỏng vấn") điều khiển từng câu
hỏi. Câu hỏi được đọc bằng Gemini TTS (`speakQuestion`, `questionVoice.ts`; lỗi thì dùng giọng trình duyệt cùng ngôn ngữ,
không có thì chỉ hiện chữ), sau đó đếm ngược `PREPARE_SECONDS` = 60 s và tự bật ghi âm (`useRecorder.ts`, thay
`VoiceRecorder.tsx`; mỗi lượt ghi tự giải phóng micro/meter của chính nó). Dừng ghi là chép lời rồi gửi ngay với requestId
của bản ghi. Nút chính là một vòng tròn 104 px (84 px trên điện thoại) có nhãn chữ bên dưới: "Nghe câu hỏi và bắt đầu" →
"Trả lời ngay" (vòng tiến trình chuẩn bị) → "Dừng và gửi câu trả lời" (nền `--danger-bg`, viền nở theo mức âm, sóng 24
vạch) → "Đang chép lời…"; hành động phụ là nút plain 44 px ("Nghe lại câu hỏi", "Bỏ qua phần đọc", "Ghi âm lại từ đầu",
"Gõ câu trả lời"). Thiếu micro hoặc bị từ chối thì chuyển sang ô gõ trong phòng phỏng vấn. Ô chat chỉ quay lại sau tổng kết
(nhãn "Câu hỏi thêm về buổi phỏng vấn"). Màn thiết lập: tiêu đề serif, ba bước (đọc câu hỏi, 1 phút chuẩn bị, trả lời bằng
giọng nói) bên trái và form bên phải từ 1100 px, xếp chồng trên màn hẹp. Màu chỉ từ token `theme.css`; reduced motion tắt
nhịp thở và chuyển tiếp. E2E `interview-voice.spec.ts` giả lập micro, phát âm thanh, giọng trình duyệt và đồng hồ.


## Định tuyến frontend (2026-12-18)

React Router dùng BrowserRouter. Khách truy cập trang chủ `/`, các trang `/login`, `/register`, `/verify-email`, `/forgot-password`, `/reset-password` và trải nghiệm mẫu dưới `/demo`. Sau khi khôi phục phiên, hệ thống lấy quyền qua Gateway và đưa người dùng về đường dẫn nội bộ hợp lệ theo vai trò. Admin có lối vào `/admin/login` và khu vực riêng dưới `/admin`.

Workspace dùng `/dashboard` cho luồng CV mới, `/cv` cho lịch sử, `/cv/builder` cho tạo CV và callback GitHub, `/matching` cho đối sánh, `/advisor` cho tư vấn và lịch sử, `/interview` cho phỏng vấn, `/profile` cho tài khoản. Tải lại khôi phục màn hình theo URL. Dữ liệu đang nhập chỉ ở bộ nhớ và có thể mất khi tải lại. Nginx phục vụ index.html cho đường dẫn SPA và giữ riêng proxy API.
