# Ngữ cảnh bắt buộc trước khi code

Agent phải đọc toàn bộ tài liệu này trước mỗi nhiệm vụ viết hoặc sửa code trong repository, kể cả khi bắt đầu phiên làm việc mới. Đây là bản tổng hợp phạm vi và quyết định đã được người dùng xác nhận ngày 2026-10-02.

## Cách sử dụng

1. Đọc `AGENTS.md` và tài liệu này trước khi chỉnh sửa mã nguồn.
2. Đọc code, schema thực tế và hợp đồng của service liên quan; các nhận xét hiện trạng bên dưới là ảnh chụp tại thời điểm rà soát, cần kiểm tra lại.
3. Dùng phạm vi đã chốt làm căn cứ triển khai. Các ví dụ, giả định và việc còn mở không phải quyết định đã hoàn tất.
4. Khi tài liệu cũ mâu thuẫn với phạm vi ở đây, đối chiếu code/schema và cập nhật tài liệu trong phạm vi nhiệm vụ; không tự chạy migration hoặc đổi dữ liệu chỉ dựa trên thiết kế.
5. Ưu tiên chỉ dẫn mới nhất của người dùng. Khi scope thay đổi, cập nhật tài liệu này và `architecture/cv-jd-agent-design.md` để tránh hai bản lệch nhau.
6. Thực hiện kiểm tra phù hợp với thay đổi, báo rõ kết quả và phần chưa kiểm chứng. Luôn trả lời bằng tiếng Việt, ưu tiên PowerShell trên Windows.

Bản thiết kế tham chiếu: `architecture/cv-jd-agent-design.md`. Tài liệu này hướng dẫn triển khai nhưng không yêu cầu agent xin xác nhận lại những quyết định đã được người dùng chốt.

---

# Thiết kế web phân tích và chỉnh sửa CV bằng AI

Ngày chốt: 2026-10-02. Trạng thái: thiết kế đã được người dùng xác nhận; chưa triển khai.

## 1. Phạm vi đã xác nhận

- Phục vụ sinh viên IT và người mới tốt nghiệp ứng tuyển intern/fresher.
- Hai chế độ được hệ thống tự xác định theo tài liệu trong phiên, không có bộ chọn: chỉ CV → career_reference, đối chiếu database; CV + JD → specific_jd, đối chiếu JD cụ thể. CV bắt buộc; chỉ JD chưa được tiếp tục.
- Hỗ trợ CV/JD tiếng Việt và tiếng Anh, kể cả khác ngôn ngữ.
- Agent đưa đề xuất theo từng mục, kèm lý do và dẫn chứng; người dùng duyệt trước khi áp dụng.
- Xây web và baseline trước; huấn luyện, đánh giá riêng mô hình so khớp và mô hình chỉnh sửa rồi tích hợp.
- Nhóm 2–3 người, thời gian khoảng 2–3 tháng, laptop chưa có GPU riêng, ưu tiên tài nguyên miễn phí; chưa có dữ liệu huấn luyện.
- Bản đầu không hỗ trợ OCR, đa ngành, tự nộp hồ sơ hoặc tự tạo kinh nghiệm/kỹ năng/thành tích.

## 2. Ràng buộc và giả định

- Quy mô demo tối đa 10 người dùng đồng thời; mục tiêu xử lý dưới 60 giây/lượt cần đo thực tế, không gồm thời gian người dùng xác nhận.
- Nhóm tự vận hành, chưa yêu cầu hoạt động 24/7. Báo lỗi, giữ kết quả từng bước và cho thử lại.
- Lưu CV để xem lại và cho phép xóa. Chỉ dùng cho huấn luyện khi có đồng ý riêng, mặc định chưa chọn, sau khi ẩn danh.
- Huấn luyện được hiểu là tinh chỉnh mô hình có sẵn. Model cụ thể, tài nguyên khả dụng và quy mô dữ liệu chưa được xác minh.
- Một mẫu CV xuất PDF trong phiên bản đầu. Ngôn ngữ đề xuất mặc định theo CV; có thể tạo bản ở ngôn ngữ còn lại và chọn ngôn ngữ giải thích riêng.
- Giới hạn ba nhóm vị trí IT; Frontend, Backend, QA là ví dụ, chưa phải danh sách cuối cùng.

## 3. Luồng sản phẩm

Frontend hiển thị chế độ suy ra, backend xác định và kiểm tra lại. JD lỗi không tự chuyển sang chỉ CV: người dùng sửa, tải lại hoặc bỏ JD rõ ràng. Thêm/bỏ JD hoặc sửa đầu vào sau phân tích tạo phiên bản mới; kết quả cũ không áp dụng cho bản mới. CV/JD chính thức hỗ trợ PDF/DOCX tối đa 10 MB/tệp; TXT trong landing demo chưa là định dạng chính thức.

### Chỉ tải CV — `career_reference`

1. Upload PDF/DOCX và chọn vị trí mục tiêu nếu đã biết.
2. Kiểm tra, hiệu chỉnh nội dung trích xuất.
3. Nếu chưa chọn vị trí, agent đề xuất tối đa ba vị trí kèm lý do. Người dùng xác nhận trước phân tích chi tiết; không đủ bằng chứng thì yêu cầu chọn thủ công.
4. Đối chiếu danh mục nghề nghiệp/kỹ năng và các JD mẫu đã kiểm duyệt.
5. Tách nguồn tiêu chí: danh mục, JD mẫu, bằng chứng CV. Một yêu cầu riêng của JD mẫu không tự trở thành yêu cầu chung của nghề.
6. Duyệt đề xuất, lưu phiên bản và xuất CV.

### Tải CV và JD — `specific_jd`

1. Upload CV và JD; kiểm tra nội dung trích xuất và ngôn ngữ nhận diện.
2. JD tải lên là nguồn yêu cầu chính; danh mục kỹ năng hỗ trợ chuẩn hóa và so khớp song ngữ.
3. Phân loại từng yêu cầu: có bằng chứng, bằng chứng chưa đủ, chưa thấy bằng chứng trong CV.
4. Đưa đề xuất sửa kèm dẫn chứng; thiếu thông tin thì hỏi bổ sung.
5. Người dùng duyệt, lưu phiên bản và xuất CV.

Điểm tổng hợp phản ánh tiêu chí hệ thống, không phải xác suất được tuyển. Bản gốc được giữ; đề xuất chưa duyệt không ghi đè CV.

## 4. Kiến trúc và quyền sở hữu

Giữ sáu service trong `sevices/`; `frontend/` cho giao diện, bổ sung `research/` cho dữ liệu, huấn luyện và đánh giá. Chưa cần service agent hoặc huấn luyện riêng.

| Thành phần | Trách nhiệm và dữ liệu sở hữu ghi |
| --- | --- |
| API Gateway | Xác thực tại biên, kiểm tra quyền truy cập, routing |
| User Service — Supabase | Supabase Auth quản lý danh tính; Supabase PostgreSQL lưu hồ sơ và consent |
| Workflow — PostgreSQL | Phiên phân tích, trạng thái bước, yêu cầu và tiến trình xóa |
| Document Parser — PostgreSQL | CV/JD người dùng, dữ liệu trích xuất và bản hiệu chỉnh |
| Matcher — PostgreSQL | Danh mục nghề/kỹ năng, JD mẫu, kết quả so khớp, khoảng thiếu và dẫn chứng |
| Advisor — PostgreSQL | Agent, đề xuất, trạng thái duyệt, phiên bản CV sau sửa và metadata tệp xuất |
| Object storage | Tệp CV gốc và PDF xuất; thao tác được thực hiện bởi service sở hữu metadata tương ứng |

Mỗi bảng có một chủ sở hữu ghi; tách trạng thái workflow khỏi `cv_analyses`. Liên kết tài khoản Supabase với dữ liệu nghiệp vụ bằng userId UUID; không giả định khóa ngoại xuyên database.

Huấn luyện chạy riêng khỏi request web. Kết quả lưu phiên bản mô hình, schema và quy tắc chấm điểm. Giữ điều phối nghiệp vụ qua Workflow/event; không để agent tùy ý gọi HTTP giữa service.

## 5. Hợp đồng dữ liệu

- Phiên phân tích: mode, userId, analysisId, taskId, phiên bản CV, JD tùy chọn, vị trí mục tiêu và các nguồn tham chiếu.
- `career_reference` bắt buộc vị trí đã xác nhận; `specific_jd` bắt buộc phiên bản JD cụ thể.
- CV/JD: language, schemaVersion, đoạn gốc có sourceId/vị trí và dữ liệu cấu trúc. CV cần dự án, mô tả công việc và thành tích bên cạnh học vấn/kỹ năng.
- JD mẫu: vị trí, cấp độ, ngôn ngữ, nguồn, ngày thu thập, phiên bản và trạng thái kiểm duyệt. Chỉ dùng bản đã duyệt.
- Kết quả match: từng yêu cầu, loại nguồn, mức đáp ứng, dẫn chứng CV, lý do và điểm theo tiêu chí.
- Đề xuất: mục CV, nội dung gốc/mới, lý do, dẫn chứng, ngôn ngữ đích và trạng thái duyệt.

Luồng: trích xuất → chờ người dùng xác nhận nội dung/vị trí → so khớp → đề xuất sửa. Tên event và API chính xác cần chốt khi viết hợp đồng triển khai.

Mỗi kết quả gắn với đúng phiên bản đầu vào. Sửa đầu vào tạo phiên bản mới; không áp dụng kết quả cũ sang bản mới. Xóa hồ sơ được điều phối qua service và object storage, chỉ hoàn tất khi mọi bước thành công.

## 6. Agent và xử lý lỗi

Agent nằm trong Advisor: đọc ngữ cảnh → tạo đề xuất → kiểm tra → trả kết quả. Công cụ có đầu vào/đầu ra xác định; mỗi đề xuất dẫn tới đoạn CV và tiêu chí mục tiêu. Agent không tự áp dụng sửa hoặc đưa CV vào tập huấn luyện.

- PDF dạng ảnh hoặc trích xuất lỗi: báo phần không đọc được, cho nhập/sửa thủ công; chưa OCR.
- JD thiếu/mâu thuẫn: đánh dấu và yêu cầu xác nhận trước khi chấm.
- Đề xuất không có căn cứ: chặn hoặc chuyển thành câu hỏi bổ sung; kiểm tra này không bảo đảm loại bỏ tuyệt đối nội dung bịa.
- Timeout/lỗi tạm thời: giữ kết quả từng bước, retry có giới hạn; lỗi đầu vào yêu cầu người dùng sửa.
- Event trùng: xử lý idempotent để không tạo kết quả lặp.
- Nội dung CV/JD có chỉ dẫn thao túng agent được xử lý như dữ liệu, không phải lệnh.

## 7. Huấn luyện và đánh giá

### Matcher

Dữ liệu là cặp yêu cầu tuyển dụng–đoạn bằng chứng CV, ba nhãn: có bằng chứng đáp ứng; liên quan nhưng chưa đủ; chưa thấy bằng chứng. Nhãn cuối không khẳng định ứng viên không có kỹ năng. Quy tắc minh bạch tính điểm tổng hợp.

### Editor

Dữ liệu gồm đoạn CV gốc, yêu cầu mục tiêu, đề xuất sửa và lý do. Nguồn mục tiêu là JD cụ thể hoặc database. Bao gồm mẫu giữ nguyên và hỏi bổ sung thông tin.

### Tạo dữ liệu

Khởi đầu từ hồ sơ giả lập và nguồn được phép dùng. Nội dung AI tạo cần người kiểm duyệt. Tách train/validation/test theo hồ sơ và nhóm JD tương tự trước khi tạo biến thể/bản dịch. Dữ liệu CV thật không đưa vào Git; kiểm tra consent trước khi đưa vào bộ huấn luyện.

### Đánh giá

| Phạm vi | Tiêu chí |
| --- | --- |
| Matcher | Macro-F1, độ đúng dẫn chứng |
| Editor | Giữ sự thật, phù hợp mục tiêu, rõ ràng; đánh giá có rubric |
| Toàn hệ thống | Hai chế độ; Việt–Việt, Anh–Anh, Việt–Anh, Anh–Việt; độ trễ từng bước và tổng |

Baseline và mô hình tinh chỉnh dùng cùng tập test. Kiểm thử thêm quyền truy cập, duyệt sửa, phiên bản, xóa dữ liệu, event trùng, timeout và prompt injection. Ngưỡng chất lượng cần chốt sau baseline, không tự đặt kết quả kỳ vọng.

## 8. Khoảng cách với repository hiện tại

- Gateway, Workflow, Matcher và Advisor mới có tài liệu thiết kế; chưa có implementation trong lần rà soát.
- User Service có mã Node.js/MySQL; cần luồng consent và quyền hồ sơ.
- Parser có pipeline/tests nhưng `build_pipeline()` trong `app/runtime.py` còn ném RuntimeError; schema CV thiếu dự án, ngôn ngữ và dẫn chứng, chưa có schema JD riêng.
- `frontend/` hiện có landing HTML/CSS/JS demo. Thiết kế React + TypeScript + Vite, rule và luồng được chốt tại `frontend/docs/frontend-design.md` và `frontend/AGENTS.md`; chưa chuyển đổi code hoặc tích hợp backend.
- Tài liệu cũ chủ yếu hướng tới career recommendation; còn đường dẫn `services/` khác thư mục thực tế `sevices/` và giả định PostgreSQL cho auth.
- `database.md` phân hai owner cho `cv_analyses`; cần hòa giải với nguyên tắc một owner và schema thực tế.
- Chưa có khu vực research. Không xem thiết kế này là bằng chứng hệ thống đã chạy được.

## 9. Nhật ký quyết định

| Quyết định | Phương án khác đã cân nhắc | Lý do/ảnh hưởng |
| --- | --- | --- |
| Web + nghiên cứu hai mô hình | Chỉ sản phẩm hoặc chỉ nghiên cứu | Đáp ứng mục tiêu đồ án đã chọn |
| Sinh viên IT/fresher | IT nhiều cấp hoặc đa ngành | Giới hạn dữ liệu và tiêu chí |
| Baseline/web trước, tinh chỉnh sau | Train trước; hai nhánh song song | Demo sớm, có mốc so sánh |
| Hai chế độ CV/database và CV/JD | Chỉ CV/JD | Đáp ứng scope được điều chỉnh |
| Tự xác định mode theo JD | Bộ chọn mode thủ công | Tránh mode mâu thuẫn tài liệu; JD lỗi không fallback ngầm |
| React + TypeScript + Vite theo feature | JS thuần; Next.js | Phù hợp UI nhiều trạng thái, nhóm nhỏ |
| Access token bộ nhớ, refresh cookie HttpOnly/Secure | Refresh JSON hiện tại; localStorage | Đã chốt thiết kế; cần cập nhật backend và contract |
| Database dùng danh mục và JD mẫu | Chỉ một loại nguồn | Kết hợp chuẩn tham chiếu và yêu cầu thực tế |
| Chọn nghề thủ công hoặc xác nhận gợi ý | Chỉ thủ công; tự suy ra hoàn toàn | Người dùng kiểm soát mục tiêu |
| Việt/Anh và khác ngôn ngữ | Ban đầu chỉ tiếng Việt | Người dùng mở rộng scope; tăng kiểm thử/dữ liệu |
| Đề xuất theo ngôn ngữ CV, tùy chọn bản dịch | Một ngôn ngữ cố định | Phù hợp hồ sơ và mục tiêu ứng tuyển |
| Duyệt từng đề xuất | Agent tự sửa hoặc tạo toàn CV | Kiểm soát sự thật và phiên bản |
| Giữ sáu service, research riêng | Tách service agent/huấn luyện | Tận dụng repository, giới hạn vận hành |
| Supabase Auth/PostgreSQL cho tài khoản | Giữ MySQL | Người dùng yêu cầu bỏ MySQL trong auth/tài khoản; nghiệp vụ giữ ownership riêng |
| Một owner mỗi bảng | Chia ghi trạng thái/nội dung cùng bảng | Trách nhiệm rõ, giảm xung đột |
| Lưu/xóa CV, consent riêng cho training | Chỉ phiên; chỉ dữ liệu giả lập | Cho xem lại và bảo vệ quyền người dùng |
| Demo nhỏ, không OCR | Pilot rộng, có OCR | Phù hợp thời gian/tài nguyên |
| Hai nhiệm vụ với đánh giá riêng | Huấn luyện một nhiệm vụ | Chứng minh đóng góp từng mô hình |

## 10. Rủi ro và việc còn mở

Đã trao đổi và chấp nhận cần theo dõi: dữ liệu ít, nhãn không nhất quán, nội dung bịa, chất lượng song ngữ, tài nguyên huấn luyện miễn phí không chắc chắn và độ trễ.

Trước triển khai cần xác định: ba nhóm vị trí; nguồn dữ liệu/quyền sử dụng; model và tài nguyên sau thử nghiệm; quy mô bộ dữ liệu, rubric và ngưỡng chất lượng; API/event và schema chi tiết; phân công nhóm. Cần làm rõ quy trình rút consent, thời hạn lưu trữ và xóa dữ liệu đã xuất sang bộ huấn luyện, không hứa việc xóa hồ sơ sẽ loại ảnh hưởng khỏi mô hình đã train.

Tài liệu này ghi thiết kế đã chốt, chưa sửa schema, code hoặc thay thế các tài liệu kiến trúc cũ. Bước tiếp theo là kế hoạch triển khai và đồng bộ hợp đồng/tài liệu.

## 11. Thiết kế frontend đã chốt

Tham chiếu frontend/docs/frontend-design.md và frontend/AGENTS.md. Landing/demo công khai; đăng nhập trước upload thật. Luồng auth gồm đăng ký OTP, đăng nhập, khôi phục mật khẩu, kiểm tra phiên, refresh dùng chung và logout. Access token trong bộ nhớ, refresh qua cookie HttpOnly/Secure, không localStorage; SameSite/CSRF/CORS cần chốt theo deployment. Backend hiện dùng refreshToken JSON/body, chưa hỗ trợ thiết kế mới. UI lấy trạng thái từ server, giữ kết quả từng bước và phân biệt mất mạng với lỗi xử lý; chat ngắt đánh dấu chưa hoàn tất. Xóa hồ sơ chỉ hoàn tất khi server xác nhận mọi bước. Không tự sửa schema/code backend trong nhiệm vụ tài liệu này.




## Cập nhật xác thực ngày 2026-10-02

Người dùng chọn User Service kết nối Supabase Auth: Supabase sở hữu danh tính, mật khẩu và xác minh email; Supabase PostgreSQL giữ hồ sơ và consent, liên kết bằng UUID Supabase; luồng auth/tài khoản mới không dùng MySQL. Thay thế quyết định MySQL tự quản lý auth trước đây. Giữ access token bộ nhớ và refresh cookie HttpOnly/Secure; không tự di chuyển tài khoản cũ. Phạm vi gồm đăng ký/xác minh, đăng nhập, recovery, phiên/logout, sửa họ tên, email chỉ đọc, đổi mật khẩu và consent. CV/AI và xóa dữ liệu liên service vẫn demo.

Thiết kế và kế hoạch: [Supabase Auth](../../architecture/supabase-auth-design.md). Đã chọn phương án, chưa triển khai; cần kiểm chứng schema, SMTP/mẫu email và deployment.



## User Service Supabase — triển khai backend ngày 2026-10-02

`sevices/3.user-service` đã chuyển auth và tài khoản sang Supabase Auth/PostgreSQL, bỏ MySQL/Redis/OTP-JWT tự quản lý và AWS avatar. Đã có đăng ký/xác minh/gửi lại, login, recovery, đổi mật khẩu, refresh/session qua cookie HttpOnly, logout local, hồ sơ và consent dùng UUID/RLS. API yêu cầu header chống CSRF và Origin allowlist; refresh token không trả trong JSON. Frontend chưa tích hợp.

Migration và hướng dẫn: [User Service Supabase](../../sevices/3.user-service/docs/supabase-setup.md). 23 kiểm thử backend mock/JWKS ký thật đạt; health 200 và Compose config hợp lệ. JWKS project thực tế là ES256. Kiểm tra chỉ đọc profiles/training_consents trả PGRST205: chưa sẵn sàng trong schema cache. Chưa áp dụng migration, cấu hình email OTP hoặc chạy E2E trên Supabase thật. Docker daemon chưa chạy nên chưa build/run image. Không tự di chuyển hoặc xóa database cũ.

## Tích hợp demo local ngày 2026-10-03

Frontend đã gọi User Service thật qua Vite proxy /auth và /health ở 127.0.0.1:5173 → 127.0.0.1:3001. Có đăng ký/xác minh/gửi lại/login/recovery, khôi phục phiên cookie khi reload, logout, sửa tên, consent và đổi mật khẩu. Access token chỉ ở bộ nhớ; request đồng thời refresh dùng chung, thử lại tối đa một lần; đổi mật khẩu không tự retry. CV/AI/chat/phiên bản vẫn demo riêng, không fallback API lỗi sang dữ liệu giả.

Hướng dẫn: frontend/docs/local-demo.md; launcher: scripts/start-demo.ps1; User Service có npm run doctor chỉ đọc cấu hình. Đã chuẩn bị migration và hai mẫu email OTP. 10 test frontend và 23 test backend đạt, frontend build đạt; frontend/proxy health HTTP 200, session không cookie 401, thiếu CSRF 403. Chưa có trình duyệt điều khiển để kiểm tra UI/E2E. Supabase Auth/JWKS hoạt động nhưng profiles/training_consents chưa có trong schema cache, người dùng xác nhận chưa cấu hình Supabase; chưa áp dụng migration hoặc sửa email templates và chưa kiểm chứng tài khoản thật.
