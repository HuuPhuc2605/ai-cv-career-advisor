# Thiết kế web phân tích và chỉnh sửa CV bằng AI

## Bổ sung scope CV Builder — 2026-10-22

CV Builder nhận diện draft theo tên + vị trí mục tiêu, đọc nội dung repository
GitHub thật tại SHA đã pin để tạo mô tả dự án có citation cho người dùng duyệt,
và dùng cache bộ nhớ gắn tài khoản cho các menu Lịch sử, GitHub & CV, Tạo CV &
PDF. Repo list tải 5 mục đầu, prefetch tối đa 15, các trang sau chỉ tải theo
yêu cầu người dùng. Không cache quyền; không chạy mã repo hoặc gửi code/diff cho
Gemini; nội dung chưa đủ căn cứ cần người dùng bổ sung. Chi tiết hợp đồng và ranh
giới lưu trữ tại [CV Builder](cv-builder-design.md) và
[REST contract](cv-builder-api-contract.md). Thiết kế chưa triển khai.

> 2026-10-21: Builder đọc trước âm thầm sau 3s lựa chọn repo ổn định, theo yêu cầu
> người dùng. Bấm sớm dùng chung job; nhận kết quả kiểm lại quyền/connection/HEAD.
> HEAD đổi thì thu thập mới; không tự gửi Gemini. Giữ job bền vững/lịch sử hiện có,
> bỏ refresh bootstrap sau tạo job. Mục tiêu warm click-to-REVIEW <3s chưa là
> cam kết latency mạng thật. Xem github-silent-prefetch-plan.md ở root.

> 2026-10-21: Nếu compact status RPC chưa được áp dụng, việc xác nhận job chuẩn bị
> phải dùng owner-bound GitHub job read hiện hữu; activation không được phụ thuộc
> migration compact poll. Giữ kiểm connection/HEAD/deletion trước khi nhận.

> CV Builder 2026-10-21: xem trước và chọn màu toàn CV, ảnh tròn tùy chọn, dòng
> thông tin đầu CV theo ảnh mẫu người dùng. Thiết kế lưu cùng profile/version;
> thay đổi cần lưu/duyệt lại. POST /cv-builder/drafts/{id}/pdf-preview dùng renderer
> xuất thật và kiểm owner/source/CAS trước/sau; không ghi DB/object hoặc tự approve.
> Ảnh/màu chỉ dùng tại Builder, loại khỏi Gemini. Xem doc/cv-appearance-preview.md.

> PDF Builder cập nhật 2026-10-21 theo ảnh người dùng: icon riêng theo nội dung,
> nền sidebar kéo hết vùng in A4, chữ 10.5–11pt và khoảng cách đo theo nội dung;
> dự án liên tiếp cùng nhóm dùng một heading, nội dung dài tự phân trang.
> Giữ ReportLab/Noto Sans, không thêm RDLC và không đổi dữ liệu đã duyệt.
> Chi tiết: `doc/pdf-layout-fix-2026-10-21.md`.

> Builder giữ mọi kỹ năng repo được chọn với role mine/partial, kể cả technology,
> theo phản hồi người dùng 2026-10-20. Technology được phân biệt tự xác nhận,
> không phải bằng chứng triển khai; không suy mức thành thạo/số năm/thành tích.

> Cập nhật Builder sau rollout 2026-10-20: migration đã sẵn sàng, sửa Gemini400
> bằng schema cấu trúc inline và giữ validation backend; UI không bắt duyệt dữ
> liệu lại khi retry cùng version. API/worker/frontend đã cập nhật. Synthetic
> PG local + Gemini thật + private Storage thật tải PDF200, chưa authenticated
> browser E2E dữ liệu người dùng. Chi tiết doc/cv-builder-pdf-fix.md.

> Trạng thái Builder 2026-10-20: code và kiểm thử local đã có; cloud thiếu
> Advisor004/Builder001 RPC, chưa rollout API/worker. Bucket private và key kết nối
> đã chuẩn bị; xem [chẩn đoán PDF](../doc/cv-builder-pdf-fix.md). Cần áp bundle SQL
> trước khởi động, không coi tính năng PDF đã hoạt động trên cloud.

## Cập nhật phạm vi CV Builder — 2026-10-20

Người dùng đã xác nhận thêm service độc lập `services/7.cv-builder-service/`:
đối chiếu kỹ năng GitHub với CV, xác nhận đóng góp, thu thập thông tin thiếu,
biên soạn/chỉnh sửa/duyệt CV, lưu phiên bản và xuất PDF. Có hai luồng: bổ sung
CV đã có và tạo mới từ repo khi chưa có CV. Bộ đọc GitHub tạm giữ tại Advisor;
Parser giữ tài liệu gốc/revision trích xuất; Builder sở hữu bản nháp, phiên bản
CV biên soạn và metadata PDF, thay ownership Advisor ở thiết kế ban đầu bên dưới.
Hệ thống đích có bảy service; runtime chưa được thay đổi bởi nhiệm vụ lập kế hoạch.
Quy tắc CV bắt buộc vẫn áp dụng matching, không áp dụng đầu vào tạo CV mới;
Builder không tự đổi score hoặc tự tạo Parser revision.
Phần dữ liệu, duyệt phiên bản và xuất PDF đã được người dùng duyệt;
stack/renderer, hợp đồng kỹ thuật và tiêu chí nghiệm thu còn cần hoàn thiện.
Tham chiếu [thiết kế](cv-builder-design.md);
[kế hoạch](../github-cv-builder-plan.md). Không coi scope đã duyệt là đã có code,
migration hoặc nghiệm thu. Các ràng buộc lịch sử sáu service/không xuất PDF từ
GitHub được thay thế cho giai đoạn Builder; chat hiện tại giữ hợp đồng runtime.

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

Giữ sáu service trong `services/`; `frontend/` cho giao diện, bổ sung `research/` cho dữ liệu, huấn luyện và đánh giá. Chưa cần service agent hoặc huấn luyện riêng.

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

Cập nhật 2026-12-06: benchmark có hai người gán nhãn độc lập, κ và phân xử, nằm ở `services/5.matching_gap-analysis/benchmark/` và `scripts/bench/`. Đo riêng phân loại ba nhãn và truy xuất dòng dẫn chứng (Recall@k/MRR), vì `met` ở rubric v3 do luật quyết định còn E5 chỉ truy xuất. Fine-tune E5-small là bước sau, so trên cùng tập test. Chi tiết: `services/5.matching_gap-analysis/docs/benchmark-plan.md`.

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
- Parser: ghi chú cũ về `build_pipeline()` là ảnh chụp trước triển khai wiring. Rà soát 2026-10-07 xác nhận đã nối dependency thực tế, chỉ ném RuntimeError khi thiếu config; schema CV vẫn thiếu dự án, ngôn ngữ, dẫn chứng và chưa có JD riêng. Xem cập nhật Service 4 cuối tài liệu.
- `frontend/` hiện có landing HTML/CSS/JS demo. Thiết kế React + TypeScript + Vite, rule và luồng được chốt tại `frontend/docs/frontend-design.md` và `frontend/AGENTS.md`; chưa chuyển đổi code hoặc tích hợp backend.
- Tài liệu cũ chủ yếu hướng tới career recommendation; còn đường dẫn `services/` khác thư mục thực tế `services/` và giả định PostgreSQL cho auth.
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

Người dùng đã chọn User Service kết nối Supabase Auth. Supabase quản lý danh tính, mật khẩu và xác minh email; Supabase PostgreSQL giữ hồ sơ ứng dụng và consent, liên kết bằng UUID Supabase; luồng auth/tài khoản mới không dùng MySQL. Quyết định này thay thế phần MySQL tự quản lý auth trước đây. Access token trong bộ nhớ, refresh cookie HttpOnly/Secure vẫn giữ nguyên. Không tự di chuyển tài khoản cũ. Phạm vi: đăng ký/xác minh, đăng nhập, recovery, phiên/logout, sửa họ tên, email chỉ đọc, đổi mật khẩu và consent. CV/AI và xóa dữ liệu liên service vẫn demo.

Thiết kế và kế hoạch: [Supabase Auth](supabase-auth-design.md). Trạng thái: đã chọn phương án, chưa triển khai; cần kiểm chứng schema, SMTP/mẫu email và cấu hình deployment.


## User Service Supabase — triển khai backend ngày 2026-10-02

`services/3.user-service` đã chuyển auth và tài khoản sang Supabase Auth/PostgreSQL, bỏ MySQL/Redis/OTP-JWT tự quản lý và AWS avatar. Đã có đăng ký/xác minh/gửi lại, login, recovery, đổi mật khẩu, refresh/session qua cookie HttpOnly, logout local, hồ sơ và consent dùng UUID/RLS. API yêu cầu header chống CSRF và Origin allowlist; refresh token không trả trong JSON. Frontend chưa tích hợp.

Migration và hướng dẫn: [User Service Supabase](../services/3.user-service/docs/supabase-setup.md). 23 kiểm thử backend mock/JWKS ký thật đạt; health 200 và Compose config hợp lệ. JWKS project thực tế là ES256. Kiểm tra chỉ đọc profiles/training_consents trả PGRST205: chưa sẵn sàng trong schema cache. Chưa áp dụng migration, cấu hình email OTP hoặc chạy E2E trên Supabase thật. Docker daemon chưa chạy nên chưa build/run image. Không tự di chuyển hoặc xóa database cũ.

## Tích hợp demo local ngày 2026-10-03

Frontend đã gọi User Service thật qua Vite proxy /auth và /health ở 127.0.0.1:5173 → 127.0.0.1:3001. Có đăng ký/xác minh/gửi lại/login/recovery, khôi phục phiên cookie khi reload, logout, sửa tên, consent và đổi mật khẩu. Access token chỉ ở bộ nhớ; request đồng thời refresh dùng chung, thử lại tối đa một lần; đổi mật khẩu không tự retry. CV/AI/chat/phiên bản vẫn demo riêng, không fallback API lỗi sang dữ liệu giả.

Hướng dẫn: frontend/docs/local-demo.md; launcher: scripts/start-demo.ps1; User Service có npm run doctor chỉ đọc cấu hình. Đã chuẩn bị migration và hai mẫu email OTP. 10 test frontend và 23 test backend đạt, frontend build đạt; frontend/proxy health HTTP 200, session không cookie 401, thiếu CSRF 403. Chưa có trình duyệt điều khiển để kiểm tra UI/E2E. Supabase Auth/JWKS hoạt động nhưng profiles/training_consents chưa có trong schema cache, người dùng xác nhận chưa cấu hình Supabase; chưa áp dụng migration hoặc sửa email templates và chưa kiểm chứng tài khoản thật.

## Workflow Supabase PostgreSQL ? 2026-10-06

Ng??i d?ng y?u c?u Service 2 d?ng PostgreSQL tr?n Supabase qua JDBC/JPA. C?u h?nh d?ng SPRING_DATASOURCE_URL/USERNAME/PASSWORD; URL/API publishable key kh?ng thay th?ng tin database. Spring ??c .env nh? Java properties khi ch?y t? th? m?c service. Flyway m?c ??nh t?t, Hibernate validate ?? tr?nh t? s?a schema cloud khi th? k?t n?i. Auth health HTTP 200; REST root HTTP 401; ch?a th? ???c PostgreSQL do thi?u ba bi?n datasource. JWT/JWKS v? ownership kh?ng ??i trong nhi?m v? n?y. H??ng d?n: services/2.workflow-orchestrator/architecture/supabase-database-setup.md.

## Workflow Supabase Data API update - 2026-10-06

The user requires Supabase Data API with a backend secret key instead of JDBC and authorizes creating four tables mapped from the current JPA entities. Prepared migration: services/2.workflow-orchestrator/supabase/migrations/202610060001_create_workflow_tables.sql (atomic fresh install, timestamptz, RLS, service_role grants). NOT applied remotely: Data API returns 401 Invalid API key; no authenticated management connection is available. Java repositories still use JPA; REST/RPC conversion remains outstanding. This supersedes earlier JDBC deployment notes.

## Workflow HTTP persistence implemented - 2026-10-06

Service 2 now uses Supabase PostgREST repositories and a Java HttpClient with backend secret key (apikey header). JDBC/JPA runtime and datasource/Flyway configuration were removed. Entity classes are DTOs. workflow_create RPC persists workflow plus INIT history atomically; workflow_transition locks/validates state and writes transition history in one transaction, including matching+gap completion. RPC migration is prepared but not applied to cloud. Independent retry metadata/notification requests do not share a local DB transaction; no outbox is introduced. Java 17 build/tests pass. Live probes still return HTTP 401 Invalid API key. Incoming JWT remains HMAC; API controllers and matching consumer are still missing. This supersedes earlier notes saying REST/RPC persistence was outstanding. Setup: services/2.workflow-orchestrator/architecture/supabase-database-setup.md.

## Workflow primary key update - 2026-10-06

User requested workflows.id instead of workflows.task_id. PostgREST workflow filters/order/JSON mapping and fresh-install SQL/RPC now use id. API/event taskId remains the correlation identifier, mapped to workflows.id; child tables retain task_id referencing workflows.id. data.sql already defines workflows.id; its other legacy schema differences are not migrated here. No remote DDL was executed. This supersedes earlier workflow primary key task_id decisions.
# Bổ sung kiểm thử Workflow — 2026-10-06

Phạm vi tài liệu được xác nhận: kế hoạch `workflow-service-test-plan.md`, bộ testcase `services/2.workflow-orchestrator/docs/postman-testcases.md`, README và AGENTS của Service2. Kiểm thử phân lớp Supabase RPC, API Java, RabbitMQ và E2E; không coi SQL/HTTP persistence là bằng chứng hệ thống đầy đủ. Backend secret sau khi loại biến trùng đã tạo workflow HTTP thành công theo kết quả người dùng. Transition SQL rollback đã xác nhận, Java/E2E chưa kiểm chứng. Scope này không sửa chức năng Java. Các blocker và dữ liệu môi trường cần người dùng bổ sung được ghi trong testcase; JWT Supabase/ownership và routing contract cần đồng bộ trước E2E.


## Runtime Service2 — 2026-10-07

Đã triển khai controller workflow/admin, Supabase JWT JWKS ES256/RS256 và ownership CV; Redis IAM/TLS dùng AWS profile local hoặc EC2 role, RabbitMQ AMQPS, npm start port8002. Parser dùng DIRECT document_parsing (cấu hình RABBITMQ_EXCHANGE); Matcher DIRECT career_matching với match.requested/career.matched/match.failed. Giữ workflow-exchange TOPIC hiện có.

Migration202610070003 thêm outbox, retry/notification atomic qua trigger và deletion RPC. Chưa áp dụng cloud; health DOWN khi thiếu outbox. Publisher confirm và giao nhận at least once; worker chưa echo attempt nên event muộn cùng state giữa retry còn giới hạn. README và docs/runtime-verification.md là hướng dẫn runtime hiện tại; ghi chú cũ thiếu controller/HMAC đã superseded. E2E sau migration cần CV thử, Parser/Matcher thực sự chạy.

## Service 4 — rà soát và kế hoạch ngày 2026-10-07

Người dùng xác nhận phạm vi hoàn thiện năm component C3, CV/JD Việt–Anh, PDF/DOCX tối đa 10 MB, demo 10 phiên, mục tiêu dưới 60 giây cần đo; retry hữu hạn, quyền dữ liệu, revision/dẫn chứng và xóa, chưa OCR/matching/agent tư vấn trong Parser. Đã chuẩn bị thiết kế, kế hoạch ở root, AGENTS service, rule và testcase. Đây là nhiệm vụ tài liệu: chưa sửa runtime, migration hoặc cấu hình cloud.

Code hiện đã có build_pipeline wiring, SQLAlchemy/PostgreSQL, consumer/Celery/storage/Gemini; 10 mock tests đạt trong lượt audit. Chưa có JD/revision/source, idempotency/outbox bền vững, auth internal, deletion; retry internal trả 501. Default DIRECT workflow-exchange lệch Workflow TOPIC workflow-exchange và DIRECT document_parsing; phải hòa giải config. Normalizer hiện bỏ unknown skills, cache hash thiếu owner/version và không lưu result cho task mới. Audit không xác minh lại DB/cloud.

Hướng kế hoạch: hoàn thiện pipeline hiện có; giữ SQLAlchemy adapter Parser, không tự áp dụng quyết định Supabase HTTP của Workflow sang Parser. Đề xuất inbox/job/outbox, lease/late ACK/recovery, cache theo owner+version, giữ unmapped skill, envelope attempt/revision và tombstone cleanup. Event/API/schema v2 phải đồng bộ consumer và schema trước rollout; chi tiết kỹ thuật là bản đích chưa triển khai. Workflow cần chờ xác nhận extraction/revision trước matching; Matcher cần dùng đúng input version, không chỉ profile cũ.

Tài liệu: [kế hoạch](../document-parser-completion-plan.md), [audit](../services/4.document_parser-service/architecture/04-document-parser-audit.md), [design](../services/4.document_parser-service/architecture/04-document-parser-design.md), [AGENTS](../services/4.document_parser-service/AGENTS.md), [rule](../.agents/rules/document-parser.md), [testcases](../services/4.document_parser-service/docs/runtime-verification.md). Thay ghi chú cũ về Parser stub; không coi mock PASS/health là E2E hoặc hoàn chỉnh.

## Service 4 — code runtime ngày 2026-10-07

Theo yêu cầu triển khai, đã bổ sung runtime CV tương thích Workflow: DIRECT document_parsing, intake kiểm owner/source/attempt qua cvs/workflows, durable parser_jobs trước ACK, lease/recovery và ngân sách retry DB, result cv_analyses+outbox transaction, publisher confirm. Listener Workflow kiểm attempt cũ. Có file signature/ZIP/bytes limit, DOCX bảng/PDF page sources, CV/JD extraction schema/evidence, giữ unknown skill; chặn HTTP URLs, dùng key hoặc s3://bucket/key. Hash cache không scope owner/version bị tắt.

Có Supabase JWKS JWT cho API tài liệu, internal token fail closed, revision bất biến/xác nhận, deletion tombstone/account lock/cleanup và readiness DB/broker/worker. API retry hiện 409 qua Workflow, thay ghi chú 501. Runtime đọc object đã đăng ký, không upload thêm bản sao. Migration năm bảng Parser chuẩn bị nhưng chưa áp dụng cloud; database probe OperationalError. 34 tests local Parser đạt (SQLite/mock, không phải PostgreSQL concurrency/E2E); Workflow 22 ca, 2 AWS skipped, build đạt; Compose config kiểm tra được. LLM/cloud và 10 phiên chưa đo.

Chưa hoàn tất toàn kế hoạch: JD metadata/Workflow flow riêng, state chờ xác nhận/Gateway/Matcher exact revision, public upload/register và cache theo version. Không coi code CV v1 là scope CV/JD hoàn chỉnh. Hướng dẫn mới: [runtime-implementation](../services/4.document_parser-service/docs/runtime-implementation.md). Không tự chạy migration hoặc đổi secret/schema ngoài nhiệm vụ.

## Service 4 — Supabase Data API đã xác nhận ngày 2026-10-07

Người dùng xác nhận Parser dùng cùng project Supabase và bảng nghiệp vụ với Service 2/3, PostgREST + RPC, được bổ sung bảng parser_* cho reliability/revision. Quyết định này thay thế SQLAlchemy/DSN runtime đã chọn trước đó. Code runtime API/consumer/worker/pipeline đã chuyển sang Supabase adapters; DATABASE_URL không còn bắt buộc. SQLAlchemy store còn làm local reference test, không kết nối cloud trong runtime.

Đã probe chỉ đọc Data API metadata thành công, xác minh cvs/cv_analyses/skills/workflows chung. cv_analyses có status default PENDING; skills không có normalized_name; IDs/user IDs/cv IDs hiện varchar. RPC skill lookup theo name; finish giữ status legacy default, parse state ở parser_jobs, không ghi workflow state. Backend sb_secret_* gửi apikey, không Bearer; RPC SECURITY DEFINER search_path cố định, chỉ service_role execute. Không dùng publishable key thay backend secret.

Migration 001 tạo năm bảng Parser, 002 parser_operation atomic accept/claim/retry/finish/outbox/revision/deletion và quyền execute. Chưa áp dụng cloud. Probe cuối: năm bảng parser_* MISSING, RPC health HTTP404/PGRST202. 48 tests local Parser đạt; hai migration PostgreSQL/PLpgSQL syntax đạt. Docker daemon chưa chạy, chưa kiểm chứng RPC transaction/locking hoặc E2E cloud. Setup hiện tại: [Supabase Parser](../services/4.document_parser-service/docs/supabase-setup.md). Cần review/ap dụng 001+002 trước runtime, không tiếp tục yêu cầu sửa DSN. Scope CV/JD/confirmation/Gateway còn mở như ghi chú trên.

## Login/upload/JSON implementation update - 2026-10-07

User explicitly requested the real flow: login -> select PDF/DOCX -> Parser upload to S3 and cvs metadata -> Workflow -> Parser -> GET /documents/{cvId} -> JSON on UI. This supersedes previous notes saying all authenticated CV UI is fixture-only. React web remains the stack; React Native/Expo was not introduced.

Gateway is a local Node loopback reverse proxy with JWKS verification, route allowlist, streaming upload limit and auth cookie forwarding. Frontend /auth and /api use Gateway. Parser owns upload metadata via service_role RPC parser_register_upload (new migration 004); Workflow creation uses optional requestId for replay safety. UI uses server states/task-scoped results, in-memory tokens/data, and no fallback to mocks. Existing public sample mode stays explicitly labeled.

Parser migrations 003/004 and restarted queue document-parser.jobs are deployment prerequisites, not applied by the agent. Browser tests use synthetic files and mocked APIs; full cloud E2E remains not run. JD/matching/advisor/revision/export UI are outside this implementation request. Target remains demo scale <=10 sessions; latency/load and crash/orphan-object reconciliation still require live validation. Runbook: root LOCAL_DEMO_README.md.

Decision: retain existing auth and React web, add a bounded raw-binary upload API rather than multipart buffering, keep orchestration in Workflow, and show JSON without pretending matching has completed. Alternative of uploading directly to S3 from frontend was not chosen because backend validation/ownership and credentials already exist in Parser.

## Parser latency optimization — 2026-10-12

Người dùng đã duyệt phương án 1 và cho phép triển khai: tối ưu pipeline hiện tại, mục tiêu upload-to-JSON CV 1–2 trang p50 ≤10s/p95 ≤15s, đo riêng 1 và 10 phiên, giữ dẫn chứng/quyền/revision/retry và public JSON. Đã thêm stage timing, provider token/finish metadata, compact citation IDs nội bộ, skill batch RPC với fallback khi 404/PGRST202, optional thinking budget và User Timing phía UI. Giữ unknown skills và atomic finish/outbox; không đổi model hoặc .env thật. Migration 005 chuẩn bị, chưa áp dụng cloud; probe RPC hiện 404/PGRST202. Gemini thực tế dùng gemini-2.5-flash-lite; benchmark synthetic DOCX giảm input khoảng 73%, có HTTP429 khi concurrency/PDF nên chưa chứng minh SLO hoặc chất lượng mọi CV. Cache extraction vẫn có điều kiện theo tỷ lệ parse lại, chưa triển khai. Xem services/4.document_parser-service/docs/latency-optimization.md và parser-latency-optimization.md; kết quả component/mock không phải cloud workflow E2E.
## Parser reliability fix — 2026-10-12

Người dùng xác nhận sửa Parser/Workflow liên quan và yêu cầu JSON hoàn chỉnh dưới15s. Đã dispatch ngay sau durable intake, debounce trong một API process, recovery chỉ lấy active Workflow/attempt/generation với server clock; retry nội bộ commit rồi gửi countdown. GET latest reconcile job cũ khi Workflow terminal có cutoff created_at/updated_at và đọc mới; completed result giữ nguyên. Thiếu RPC005 dùng catalog pagination thay N skill RPC. UI ưu tiên JSON/Parser failure, poll500ms đầu15s, tạo requestId mới sau terminal đã xác nhận, vẫn giữ ID khi lỗi mạng. SDK S3 reuse theo process. Đã chạy lại API/worker và Workflow local.

Quota theo ngày từ Gemini đã xác nhận qua HTTP429/quotaId GenerateRequestsPerDayPerProjectPerModel-FreeTier. Parser reason mới LLM_QUOTA_EXHAUSTED không retry; Workflow ghi history PARSING→RETRYING→FAILED trong một RPC nhưng không commit trạng thái RETRYING riêng; last_error_code PARSER_ERROR tương thích schema. Không đổi model/.env, không tự áp migration. Hai DOCX fixture cloud thành công14,579s/9,516s; PDF quota failure cuối12,343s, Workflow FAILED/retry_count0, không coi là JSON success. 100 Parser tests, 31 Workflow tests (3 skipped), frontend build và4 browser mock tests PASS. SLO mọi CV/PDF/10 phiên chưa chứng minh; cần quota khả dụng. Báo cáo: doc/parser-reliability-fix-report.md. Không dùng DeepAPI trả phí cho việc này; audit logic có giới hạn do companion files thiếu.

## Cập nhật giao diện CV — 2026-10-12

Theo yêu cầu làm frontend trực quan và chuyên nghiệp, đã cải tiến workspace trích xuất CV: chọn/kéo thả, bước xử lý thực, trạng thái dễ hiểu, tóm tắt dữ liệu có JSON mở rộng/tải xuống, bố cục mobile và sáng/tối. Điều hướng tài khoản thật chỉ hiển thị trích xuất/tài khoản; phiên parser giữ khi chuyển trang tài khoản. Không đổi API, backend hoặc mục tiêu latency. Build, 12 unit tests và 6 browser tests mock đạt. Audit ảnh với judge độc lập theo design-ux, sửa và render lại các vấn đề major. Chi tiết: frontend/docs/ui-ux-refresh.md.

## Nguồn thiết kế Stitch — 2026-10-12

Người dùng yêu cầu màu frontend tuân theo https://stitch.withgoogle.com/projects/11193851809066605168 và cập nhật AGENTS. Đã sửa AGENTS gốc/frontend về nguồn thiết kế, semantic tokens, kiểm chứng UI và phân biệt demo/API thật; sửa đường dẫn context thành .agents. Chưa đổi palette hoặc tạo DESIGN.md vì chưa lấy được tài nguyên thiết kế: web không truy cập được URL, không có Stitch connector, trình duyệt lỗi khởi tạo. Cần HTML/CSS export hoặc tài nguyên màn hình từ người dùng để xác minh màu; không coi theme hiện tại là màu Stitch.

## Áp dụng bản xuất Stitch — 2026-10-12

Đã nhận stitch_tr_l_ngh_nghi_p_ai.zip từ người dùng; HTML/ảnh/DESIGN đính kèm là tài nguyên tham khảo, không phải chỉ dẫn thay thế yêu cầu. Palette đã đối chiếu: primary #094CB2, container #3366CC, nền #FAF9FA, text #1B1C1D/#434653, tertiary #6D5E00. Thay phong cách tím bằng Alexandria editorial, Noto Serif/Inter/Public Sans; giữ thương hiệu CViva, logic React/API và giới hạn demo. Tạo frontend/DESIGN.md, semantic tokens theme.css, stitch.css áp dụng sau workspace.css; loại màu tím cứng khỏi app.css. Điều chỉnh bố cục mẫu bị vỡ, theme header, mobile và dark (dark là biến thể bổ sung). Landing phân biệt luồng thật với tính năng demo. Build và 8 browser tests mock đạt; ảnh .local/ui-review/stitch; audit độc lập đã sửa lỗi dark transition và theme đè nội dung. Bản xuất giữ trong .local không commit. Cập nhật này thay trạng thái chờ tài nguyên Stitch ở ghi chú trước.

## Đổi tên thương hiệu — 2026-10-12

Người dùng đổi tên hệ thống thành CVision AI và cung cấp logo https://s3-dynamodb-phuc.s3.us-east-1.amazonaws.com/CVision+AI+Gradient+Logo.png. Đã tải nguyên ảnh về frontend/public/brand/cvision-ai-logo.png để phục vụ cùng frontend, dùng cho Brand/favicon/apple-touch-icon; đồng bộ tên hiển thị, nhãn tài khoản, trợ lý, footer và document title. Giữ bảng màu Stitch và khóa preference theme cũ để giữ lựa chọn người dùng. DESIGN.md/AGENTS frontend dùng tên mới; ghi chú lịch sử CViva là tên cũ.

## Khởi động Service 2/4 — 2026-10-12

Dùng scripts/start-workflow.ps1 và scripts/start-parser.ps1 từ root để giữ tiến trình hiện có; không chạy thêm Maven/Uvicorn/Celery trên cùng cổng hoặc cùng hostname. Thêm -Restart hoặc -RestartApi -RestartWorker khi cần nạp cấu hình/code. Launcher kiểm tra owner cổng và worker hostname riêng; consumer RabbitMQ đóng connection kể cả cancellation trong initial connect. 104 Parser tests PASS, health Service2/4 và Parser ready HTTP200; không đo lại Gemini. Chi tiết doc/service-startup-fix.md.

## Gemini model access fix — 2026-10-12

HTTP404 LLM_UNAVAILABLE đã xác nhận model gemini-2.5-flash-lite không còn khả dụng cho tài khoản mới; GET metadata vẫn200 nên không chứng minh generateContent. Đổi model local/default/example sang gemini-3.1-flash-lite, giữ key/endpoint. HTTP404 reason LLM_MODEL_UNAVAILABLE không retry nội bộ; Workflow permanent failure để ngừng retry nghiệp vụ; UI thông báo dễ hiểu. Synthetic LlmClient schema/evidence PASS15,92s, chưa đạt dưới15s hoặc E2E. Parser105 PASS, Workflow31 PASS/3 SKIPPED. Xem doc/gemini-model-access-fix.md. Không thay quota/billing hoặc gửi CV thật.

## Evidence schema fix — 2026-10-12

Đã tái hiện LLM_RESPONSE_INVALID: model trả STOP nhưng bỏ evidence do provider schema cho phép default []. Sửa CompactExtraction evidence required/min_length1 và provider schema compact/legacy required/minItems1. Giữ exact evidence/source validation và public contract. 107 Parser tests PASS; kiểm chứng Gemini trên tài liệu của lượt lỗi trả2 evidence, validation PASS23 skills. Không lưu/in CV/JSON thô, không sửa Workflow đãfailed, không chứng minh upload E2E hoặc latency dưới15s. Xem doc/parser-evidence-schema-fix.md.

## Parser latency runtime update — 2026-10-12

Tối ưu dispatch qua kênh aio-pika confirmed đang mở, Gemini3 sampling/minimal, model gemini-3.5-flash-lite, worker Windows threads/concurrency1/heartbeat30, catalog metadata snapshot30s và warmup trước readiness. Không cache CV hoặc JSON, giữ schema/evidence/ownership/outbox. Ba lượt core backend upload→JSON với DOCX giả lập đạt12,859s/10,578s/9,687s; không phải HTTP/JWT/UI E2E hoặc p95/10 phiên.111 tests PASS. Xem doc/parser-under-15s.md; cập nhật này thay ghi chú model3.1/solo/no-catalog-cache cũ trong runtime.

## Follow-up 2026-10-12

User UI timings 18s/22s invalidate an end-to-end <15s claim. Skills normalization cold fallback took 3.750/6.343s (14 pages); cache TTL is now 300s, not 30s. UI reduces separate workflow checks to every 5s and shows upload/create/wait durations. New synthetic backend-only results: short 9.547/9.375/8.906s; expanded 12.610/10.844/10.829s. 111 pytest and 8 mocked Playwright tests passed; build passed. JWT/Gateway/browser latency, cold expiry, and concurrent load remain unverified. Missing RPC005 remains unresolved in the cloud. JOB_AGE includes about 14s of local/server clock difference, not a measured queue wait. Full findings: doc/parser-latency-followup.md.

## Matching model decision — 2026-10-12
Người dùng xác nhận E5-small + Docker + CPU, cùng model/image Linux amd64 cho local và EC2. Chi tiết và kế hoạch: architecture/e5-matching-design.md. Service 5 matching, service 6 gợi ý có evidence/duyệt; không coi cosine là phần trăm đáp ứng. Chưa triển khai hoặc benchmark; ngưỡng, EC2 và latency matching còn mở. ADR004 và matcher skill/career hiện có cần mở rộng cho requirement/evidence CV–JD, không chỉ đổi model name.

## Cập nhật Service 5 — 2026-10-14

Phạm vi hai mode đã được người dùng xác nhận. Runtime E5-small CPU/Supabase/RabbitMQ,
revision confirmed/owner/attempt, atomic claim+finish+outbox, recovery và cleanup;
Workflow API /internal/workflows/matches chọn đúng JD/reference, Parser upload JD.
Catalog version đã duyệt có sourceKind và metadata nguồn; kết quả không biến yêu cầu
JD mẫu thành chuẩn chung. Score evidence-v1.1 là baseline, chưa hiệu chỉnh threshold
hoặc chứng minh chất lượng trên tập độc lập. Service6/frontend chưa triển khai thêm.

Local component integration với PostgreSQL/PostgREST/RabbitMQ/E5 thật và fixtures
đã đạt hai mode/replay/owner/race/superseded/deletion. API fixture18005 chỉ kiểm chứng,
không phải endpoint người dùng thật. Cloud thiếu migration, chưa cloud E2E/SLO/EC2.
Chi tiết scope/decision log: ../services/5.matching_gap-analysis/docs/completion-design.md;
runbook: ../services/5.matching_gap-analysis/README.md.

### Kiểm chứng cloud Service5 cuối ngày2026-10-14

Thay trạng thái cloud thiếu migration ở cập nhật cùng ngày: người dùng đã triển khai
SQL. Service5:8005 ready200; hai mode qua Auth/JWKS/Workflow/Supabase/E5/RabbitMQ thật
đạt COMPLETED với fixtures synthetic; không Gemini/frontend/CV thật. Sửa thêm binding
v2 kết quả/failure, giữ routing legacy. Owner/replay/history/outbox confirm đạt, dữ liệu
cloud test đã dọn. Catalog production cần được review riêng. Mẫu12.071s/2.563s và burst
local10 tiny jobs1.491s không phải SLO hoặc evaluation chất lượng/10 phiên upload.

### Docker Service5 đã kiểm chứng2026-10-14

Sau giải phóng ổ C, image Linux amd64 build/run PASS: E5 offline, Python3.12.15,
PyTorch2.14.0+cpu, user matcher, RAM2GB/CPU2, /ready200 và Docker healthy.
Host Matcher tạm dừng để container8006 xử lý độc lập hai ca cloud: CV–JD8.250s,
career_reference6.682s, Workflow COMPLETED, JWT/owner/replay/outbox confirm PASS.
Extraction fixture synthetic, không Gemini/frontend/quality benchmark. Cleanup cloud
PASS, container thử đã dừng/xóa và host8005 khôi phục ready200. Image giữ để dùng
Compose; evidence .local/matcher/docker-cloud-verification.json.

### Docker toàn stack2026-10-14

Theo yêu cầu người dùng, root compose.yaml đóng gói frontend và runtime Service1–5,
Parser worker, Redis nội bộ cho Workflow. Service6 chưa có runtime; không tạo service
giả trong nhiệm vụ Docker. Giữ Supabase/RabbitMQ/S3/Gemini cloud, không migration tự
động; Gateway upstream dùng tên container từ cấu hình tin cậy. Nginx phục vụ static
React và proxy API cùng origin; web publish loopback8080, backend không publishhost.
Đây là HTTP demo local với cookie Secure false, không cấu hình public deployment.
Secrets sinh từ env gốc vào .local/docker/env được gitignore. DOCKER_README.md là
hướng dẫn chung; không thay phạm vi UI matching/advisor hoặc nội dung chấm điểm.

Kiểm chứng: build/launcher PASS,8 container healthy, web/health200 và auth/CSRF/origin
smoke đạt. Auth synthetic account login/session/logout và JWT routing Parser/Workflow
PASS, cleanup account PASS. Gateway4 tests/Parser111 Linux PASS. Chưa Gemini/upload
trong lượt này. Stack test dừng sau xác minh, giữ image/volume và local runtime cũ.

## Frontend matching — 2026-10-14

Người dùng đã xác nhận luồng từng bước trong workspace và yêu cầu triển khai hoàn chỉnh. Đã thêm Đối chiếu CV cho tài khoản thật: CV bắt buộc, JD tùy chọn; upload/trích xuất, kiểm tra và tạo/confirm revision; không JD thì chọn reference đã duyệt từ DB; Workflow matching rồi đọc điểm/gap/dẫn chứng từ Matcher. JD lỗi không fallback ngầm; sửa tài liệu/đổi reference vô hiệu hóa kết quả. State/token/tài liệu trong bộ nhớ, giữ khi điều hướng tài khoản. Gateway thêm allowlist revision/confirm/careers/matches; Parser lấy documentType từ metadata, revision có UUID requestId replay. Không thay scope Advisor/chat/export.

Thiết kế: frontend/docs/matching-design.md; vận hành/API/giới hạn: frontend/docs/matching-guide.md. Build và kiểm thử frontend đạt, render desktop/mobile sáng/tối. Cloud matching hai mode COMPLETED với Auth/JWKS/broker/outbox thật, fixture extraction synthetic đã xác nhận; cleanup đạt. Chưa nghiệm thu upload mới qua Gemini và browser cloud toàn luồng. Catalog production chưa có reference đã duyệt, UI hiển thị trống và chặn nhánh nghề; không seed mẫu thành dữ liệu thật.

## Tiêu chí nghề từ DB — 2026-10-14

Người dùng xác nhận ánh xạ careers → career_skills → skills: ESSENTIAL là bắt buộc, OPTIONAL là tiêu chí bổ sung; không suy ra required_level đang NULL. Đã xuất 83 snapshot ESCO approved vào matcher_catalog_versions theo xác nhận này, giữ source_uri và version bất biến. 925 skills/5322 liên kết nguồn được đọc, không sửa bảng nguồn. scripts/sync_career_catalog.py --approved-by <reviewer> là thao tác vận hành có chủ đích; không chạy tự động khi user mở frontend. Chạy lại dữ liệu không đổi không tạo version; thay đổi tạo version mới. Giữ rubric evidence-v1.1, OPTIONAL vẫn tham gia điểm theo rubric; mandatory gaps chỉ gồm ESSENTIAL chưa đáp ứng. Tối đa 300 yêu cầu/kết quả để không cắt nghề có 116 liên kết. Frontend GET careers hiện có 83 nghề để chọn và match. Không JD thì chọn reference; JD vẫn là nguồn chính khi có JD. Không suy ra năng lực chỉ từ skill label; Matcher cần nguồn CV và bằng chứng. Phương án đọc trực tiếp dữ liệu biến động khi match không dùng vì phá tính ổn định phiên bản. ESCO snapshot phản ánh catalog, không phải một JD hay mức tuyển dụng intern đã được hiệu chỉnh.

## Sửa điểm từ bằng chứng chưa xác minh — 2026-10-14

Người dùng báo tất cả outcome partial nhưng score50. Nguyên nhân rubric cũ cộng0.5 mỗi partial gồm cả semantic relatedness. Rubric verified-evidence-v2 chỉ met nhận1; partial/not_evidenced nhận0, giữ category weights và mẫu số toàn yêu cầu. Partial chỉ giữ dẫn chứng liên quan để kiểm tra, không suy ra đã đáp ứng. Version mới gắn kết quả mới; không ghi đè kết quả lịch sử. UI giải thích quy tắc và cho tạo lượt đối chiếu mới trên revision đã xác nhận. Kiểm thử cosine0.99 với yêu cầu senior/10years vẫn score0; một met/một partial nhận50. Không tuyên bố baseline xác minh được mọi yêu cầu phức tạp.

## Matcher accuracy local-first — 2026-10-14

Người dùng duyệt tách lõi xác minh và yêu cầu thực hiện kế hoạch. Đã tách text_rules/requirement_verifier khỏi truy hồi E5 trong JdMatcher, giữ JobProcessor/API/RPC và deploy env. Rubric condition-evidence-v3: AND nhiều đoạn, OR đơn giản, phủ định mệnh đề, thời lượng cùng kỹ năng, bằng cấp/chuyên ngành nêu rõ; điều kiện mơ hồ/seniority/proficiency unsupported, không cộng điểm từ cosine. verificationStatus optional giữ response cũ tương thích. Baseline v2 đóng băng để evaluation local dùng cùng E5 pin. Dataset16 ca synthetic development, humanReviewed=false; baseline false-met2/missed-met5, candidate0/0, citation sai0; không phải held-out accuracy. 52 tests, local PostgreSQL/PostgREST/RabbitMQ/E5 hai mode/replay/ownership/lease/superseded/tombstone đạt. Artifact ứng viên cvision-matcher:accuracy-v3, không rollout cloud trước khi người duyệt nhãn/báo cáo quality. Runbook services/5.matching_gap-analysis/docs/accuracy-local-deploy.md. API fixture HTTPS transport chỉ test, không hạ validation production. Quyết định không thêm LLM, không sửa dữ liệu/điểm lịch sử. Giai đoạn quality held-out và ngưỡng còn cần đội đồ án; không đánh dấu hoàn tất hoặc tạo nhãn tự duyệt.

## Trích xuất và matching gọn — 2026-10-15

Người dùng xác nhận mục tiêu CV/JD ≤5s, hiển thị ít mục chính khi matching. Schema LLM compact theo vai trò và adapter giữ public JSON/evidence; frontend thu gọn form, nguồn mở khi cần, JD hiện3 yêu cầu và kết quả hiện5 trước khi xem thêm. Giữ toàn bộ dữ liệu cho revision/matching/score. Bốn DOCX synthetic text+Gemini đạt1,609–2,609s; pipeline Docker/cloud upload→JSON CV21,156s/JD8,625s nên target toàn luồng5s CHƯA ĐẠT. Không coi component/mock là E2E.115 Parser tests/build đạt,8 browser cases ghi ok; launcher Windows cần ngắt sau tests. Container local frontend/parser/worker đã cập nhật và healthy. Báo cáo: doc/parser-five-seconds-and-compact-matching.md.

## Lịch sử CV/JD và matching — 2026-10-15

Người dùng đã yêu cầu triển khai cả lịch sử trích xuất và matching. Parser sở hữu tên tệp, extraction job/revision; Matcher sở hữu result, Workflow giữ tiến trình. Một mục Lịch sử hai tab, paging20/tối đa50, đọc exact job/revision và scoreVersion đã lưu, không chạy AI khi xem. Superseded chỉ xem, tiếp tục nạp revision hợp lệ, không tự áp score cũ. Bổ sung migration Parser007/Matcher004 service_role RPC và tên tệp display qua header encode; không ghi chéo owner, không service lịch sử riêng, không xóa lẻ trong bản đầu. SQL local/122 Parser/56 Matcher/5 Gateway/15 frontend tests/build và browser đã kiểm chứng; cloud chờ người dùng áp SQL rồi probe trước deploy. Giữ core model Matcher đang deploy, không rollout candidate accuracy-v3 ngoài phạm vi. Kế hoạch document-matching-history-plan.md; runbook services/4.document_parser-service/docs/history.md; UI frontend/docs/history.md.

## Advisor Chatbot — phạm vi đã chốt ngày 2026-10-17

Cập nhật này thay các mô tả bản đầu về duyệt sửa, lưu CV mới và xuất PDF ở trên:
Advisor bản đầu chỉ tư vấn nghề nghiệp/hướng học, giải thích matching/gap và gợi
ý diễn đạt CV trong chat để tự sao chép. Chưa áp dụng sửa, duyệt đề xuất, tạo
phiên bản CV mới hoặc xuất PDF. CV vẫn bắt buộc cho phân tích, nhưng không bắt
buộc cho chat tư vấn chung. GitHub để giai đoạn sau: đọc repo được cho phép để
tìm bằng chứng kỹ năng, không suy ra thành thạo từ việc công nghệ xuất hiện.

Bắt buộc đăng nhập; nhiều hội thoại lưu/mở lại/xóa được. Ngữ cảnh là tư vấn
chung, CV đã xác nhận hoặc matching gắn đúng CV/JD/catalog version; mở lại giữ
nguồn đã chọn, đổi nguồn tạo chat mới. Pipeline Python/FastAPI, REST phản hồi
đầy đủ sau kiểm tra; chưa cần streaming, agent gọi tool hoặc kho vector.
Advisor chỉ ghi dữ liệu hội thoại; lấy ngữ cảnh qua hợp đồng đọc owner/version
của service sở hữu, không dựa bảng legacy và không tính lại score.

Phân biệt CV, Matcher, thông tin tự khai và lời khuyên; không bịa thành tích,
kiểm tra dẫn chứng, thiếu dữ kiện thì hỏi. Một lượt đang chạy/cuộc, mã yêu cầu
chống trùng, lỗi giữ lịch sử/cho thử lại; nguồn xóa ngừng sử dụng, xóa chat chặn
phản hồi đang chạy ghi lại. Không log CV/chat/token, không training thiếu consent.
Demo tối đa10 người đồng thời, mục tiêu toàn lượt20s cần đo, nhóm tự vận hành,
chưa24/7. Kiểm thử owner/revision/retry/xóa/prompt injection, rubric người duyệt
và LLM thật với dữ liệu giả lập; báo tỷ lệ thành công/p50/p95, chưa có benchmark.

Thiết kế và nhật ký quyết định: `architecture/advisor-chatbot-design.md` (từ root).
Đã duyệt thiết kế, chưa triển khai. Provider/model, schema/API/RPC, giới hạn,
retention/provider privacy và ngưỡng quality còn cần chốt khi lập kế hoạch.
## Advisor — hiện thực ngày 2026-10-17

Đã triển khai service6 FastAPI/pipeline Gemini, REST và Supabase RPC Advisor001:
hội thoại/turn riêng, owner JWT, context general/CV confirmed/matching COMPLETED,
revision/result hash, lease/token, retry/replay, xóa và account tombstone cleanup.
Frontend Tư vấn AI lưu/mở lại/xóa nhiều hội thoại, nguồn dẫn chứng và sao chép;
Gateway allowlist/host8003, Compose/Docker và launcher start-advisor.ps1 đã có.
Không sửa CV/PDF/GitHub/web/training. Hợp đồng/runbook service6 thay tài liệu legacy.

Kiểm chứng:9 pytest gồm PostgreSQL16/đọc contract thật trên fixture/API/claim race,
6 Gateway,15 frontend unit/build,25 browser mock toàn bộ suite (4 Advisor),
Docker Python3.12 8 PASS/1 SKIPPED integration, Compose config đạt.10 lượt
FastAPI TestClient+PostgreSQL local+Gemini thật đạt10/10,median2.104s/p95 mẫu2.509s;
không gồm Gateway/JWT/browser và humanReviewed=false, chưa đạt nghiệm thu SLO/quality.
Cloud preflight chỉ đọc: Parser history/Matcher health OK, advisor_operation
404/PGRST202. Chưa áp SQL001 hoặc deploy stack đang dùng; cần migration trước.
.env Advisor local sinh từ cấu hình Parser đang có, secret bị ignore, không đổi
.env gốc. Báo cáo doc/advisor-implementation.md; runbook
services/6.advisor_chatbot-service/README.md. Chất lượng ngữ nghĩa/retention provider
và authenticated browser cloud toàn luồng còn cần nghiệm thu.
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
## Docker và bong bóng chat — nghiệm thu 2026-10-17

Người dùng đã áp Advisor001; probe RPC health trả ready. Đã thêm bong bóng mở
chat trong workspace ngoài trang Tư vấn AI, dialog native hỗ trợ Escape/focus,
thu gọn giữ bản nháp, giới hạn vừa viewport desktop/mobile sáng/tối.
8 browser tests Advisor PASS (4 bong bóng +4 luồng chat), TypeScript/Vite và build
image frontend/Gateway/Advisor PASS. Backend8 PASS/1 SKIPPED PostgreSQL ở lượt
này,2 shared-backend tests PASS; PostgreSQL đã được kiểm chứng riêng trước đó.

Đã chạy docker compose up -d --no-deps advisor gateway frontend và cập nhật
Advisor sau fix JWT; cả9 service healthy. Docker smoke qua web127.0.0.1:8080:
đăng nhập tài khoản giả lập qua User/Gateway, Supabase JWKS thật, tạo hội thoại,
Gemini thật trả4 block trong2.409s, replay không tạo lượt trùng, history/context
pickers, anonymous/token sai401 và xóa session/account test đều PASS.
Không dùng CV thật; đây là một lượt chat chung, chưa nghiệm thu browser cloud
CV/matching hoặc p95. Thống kê: .local/advisor/docker-live-verification.json;
ảnh: .local/advisor/screenshots/bubble-*.png.

JWT từ Supabase có iat trước đồng hồ Docker khoảng6–9s theo hướng tương lai,
đã tái hiện401 ở backend. Advisor dùng JWT_CLOCK_SKEW_SECONDS mặc định30,
giới hạn0–30; thư viện dùng chung mặc định0 cho service khác. Chữ ký,
issuer/audience/exp vẫn kiểm; test token iat90s tương lai bị chặn. Không sửa
schema cloud thêm, không đổi đồng hồ máy và không restart service ngoài phạm vi.
Cập nhật này thay trạng thái chưa áp migration/chưa deploy ở phần trước.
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
## GitHub–CV — thiết kế mở rộng đã chốt ngày 2026-10-17

Người dùng đã duyệt thiết kế ở `architecture/github-cv-evidence-design.md`
(tính đường dẫn từ root). Tính năng tìm kỹ năng/dự án/đóng góp có bằng chứng
GitHub nhưng CV bỏ sót hoặc chưa rõ. Liên kết tài khoản, chọn tối đa3 repo công
khai/riêng tư và một CV revision confirmed; gắn commit cụ thể, không tự cập nhật.
Kết hợp bằng chứng GitHub với xác nhận vai trò, luôn phân biệt tự khai.

Đã chọn GitHub App quyền đọc/repo được chọn; worker container riêng dùng cùng
code Advisor, đọc GitHub API. Advisor sở hữu link/job/kết quả/duyệt/gợi ý;
Parser vẫn sở hữu CV/revision, Matcher giữ score hiện tại. Có bước đối chiếu
riêng rồi chọn đưa kết quả đã duyệt vào chat. Chỉ gợi ý để sao chép, không sửa
CV, xuất PDF, thêm điểm hoặc tính lại matching. JS/TS, Python, Java trước;
không suy thành thạo/số năm từ dependency, số commit/dòng mã hoặc tuổi repo.

Backend đọc mã nội bộ, không chạy code, không gửi mã/diff cho Gemini. Người
dùng xem đúng thông tin trích xuất và đoạn CV, chọn/bỏ và duyệt trước gửi;
thay dữ liệu phải duyệt lại. Token mã hóa backend, mã tạm phải được dọn.
Ngắt liên kết dừng job/quyền truy cập mới, xóa token; kết quả giữ để xem lịch sử,
không dùng sinh gợi ý/chat mới khi mất quyền. Có lựa chọn ngắt và xóa dữ liệu;
xóa phải dọn cả ngữ cảnh/nội dung dẫn xuất GitHub trong chat và chặn job muộn.

Giả định đã duyệt:demo10 người đồng thời, xử lý nền/retry từng repo, mục tiêu
lượt nhỏ2 phút không gồm chờ người dùng, cần đo; nhóm tự vận hành, chưa24/7.
Test phải bao phủ quyền/thu hồi, payload không code/diff và đúng lần duyệt,
gán đóng góp, CV thiếu/diễn đạt khác/mâu thuẫn, retry/crash/xóa và chất lượng
người duyệt. Giới hạn file/bytes/lịch sử/retention, permission/token cụ thể,
queue/schema/API, công cụ trích xuất/đối chiếu và ngưỡng còn cần chốt khi lập
kế hoạch. Bộ lọc không bảo đảm loại mọi bí mật; thông tin trích xuất vẫn nhạy cảm.

Đây là thiết kế đã duyệt, chưa có implementation, GitHub App, migration,
benchmark hoặc E2E. Ghi chú GitHub ngoài phạm vi trước đây vẫn đúng với runtime
chat hiện hành; tài liệu mới định nghĩa giai đoạn mở rộng. Trước triển khai
cần review độc lập phần quyền/dữ liệu riêng tư theo skill brainstorming.
## GitHub–CV — implementation 2026-10-17

Đã hiện thực tính năng mở rộng Advisor theo architecture/github-cv-evidence-design.md:
GitHub App user-to-server/PKCE/Fernet, durable jobs/worker cùng image, local extraction,
exact approved JSON/hash, gợi ý sao chép và nguồn chat riêng. SQL002 sở hữu bảng
Advisor, đọc CV qua Parser contract; không sửa CV/Matcher/score/PDF. Disconnect,
deletejob/account có generation/lease fencing và xóa toàn bộ derived sessions.
UI GitHub & CV xác thực, semantic tokens hiện có, preview/role/consent/partial/retry.
22Python gồm PostgreSQL16+HTTPGemini mock,6Gateway,15FEunit,14browser vàbuild PASS.
Docker stack10services healthy, worker disabled khi thiếuApp. Chưa có GitHubApp,
chưa áp SQL002 cloud hoặc nghiệm thu public/private/Gemini thật/quality/benchmark.
Người dùng chọn chuẩn bị code và hướng dẫn tạoApp; runbook service6/docs/github-setup.md,
báo cáo doc/github-cv-implementation.md. Đây là cập nhật trạng thái triển khai,
không phải bằng chứng tính năng mới đã được nghiệm thu tích hợp thật.


## Admin — thiết kế và implementation 2026-10-19

Người dùng đã chọn phạm vi A và duyệt tích hợp User/Matcher/Gateway: tài khoản,
quyền/khóa, nghề/kỹ năng/quan hệ, JD mẫu có phiên bản, giám sát metadata và audit.
Thiết kế/review APPROVED: architecture/admin-design.md; API: architecture/admin-api-contract.md;
kế hoạch: admin-management-plan.md; runbook: doc/admin-implementation.md (từ root).
User sở hữu quyền/trạng thái được bảo vệ; global lock kiểm lại actor và Admin hoạt
động cuối cùng, audit cùng giao dịch; bootstrap DBA riêng cho tài khoản verified.
Gateway và direct backend kiểm trạng thái trực tuyến, JWT cũ bị chặn ở request
kế tiếp; không hứa hủy job/subscription đã nhận. Frontend /admin có5 mục, dùng
Stitch semantic tokens, không xem CV/chat hoặc đổi consent. Matcher có
draft→approved→published/withdrawn và snapshot bất biến; quan hệ quản lý theo
phiên bản nguồn, không ghi ngược ESCO import legacy. Ngừng chặn lựa chọn mới,
không fallback bản cũ; pinned workflow/history giữ snapshot. Không đổi model/score.

Kiểm chứng: PostgreSQL16.4 thực7 ca quyền/RLS/last-admin concurrency/audit/withdraw/
pinned workflow/skill disable;25User,7Gateway,35Workflow (3SKIP live),129Parser,
58Matcher,24Advisor (2SKIP opt-in),15frontendunit/build và41browser mock (6Admin) PASS.
Cloud probe chỉ đọc xác nhận schema nguồn; bảng Admin mới404/PGRST205. Chưa áp5SQL,
chưa bootstrap tài khoản thật/chưa deploy runtime mới, chưa cloud E2E/tải/p95.
Bundle .local/admin/admin-reviewed.sql sinh bằng scripts/admin/build-migration-bundle.ps1.
SQL phải sẵn sàng trước rollout vì status gate fail closed. Dockerfile.admin và
scripts/admin/build-matcher-image.ps1 giữ core/model từ image hiện chạy theo SHA-256;
không build Dockerfile chính để rollout candidate v3.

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


## Parser Supabase Storage - 2026-10-19

New CV/JD uploads use private Supabase Storage REST with SUPABASE_URL and
SUPABASE_SECRET_KEY. STORAGE_PROVIDER=supabase, SUPABASE_STORAGE_BUCKET=parser-documents,
STORAGE_TIMEOUT_SECONDS=15. References: supabase://bucket/cv/owner/uploadId/hash.ext.
Legacy S3 objects remain readable/deletable via the lazy S3 adapter; no bulk migration.
Owner/revision/idempotency/tombstone/atomic result-outbox and public API are preserved.
Apply migrations/202610190009_supabase_storage.sql before API/worker rollout.
145 pytest PASS, cloud private bucket and synthetic upload/download/delete PASS.
Host downloads: 0.906/0.547/0.516s; not Docker/UI E2E or a latency guarantee.
Cloud RPC currently lacks Supabase capability; SQL009 and runtime rollout pending.
Runbook: services/4.document_parser-service/docs/supabase-storage.md.

## Parser fast path — 2026-10-19

Mục tiêu được duyệt: p80≤5s cho CV ngắn ít tải, không thêm dịch vụ trả phí;
lượt chậm tiếp tục cùng job. Đã triển khai raw-byte cache private RAM dùng chung
API/worker (TTL120s,64MB), kiểm owner/hash sau claim, fallback storage, deletion
fencing và sweep; capability TTL30s không áp dụng quyền/state. Giữ durable upload,
Workflow/claim/finish/outbox trước công bố JSON. Không cache kết quả AI.
Consumer startup failure tự retry; fork không dùng socket cha; UI giữ cùng job.
153 Parser/15frontend/14browser PASS. Hai DOCX cloud smoke9.733/9.137s, chưa đạt5s;
không phải Gateway/JWT/browser/p80. Docker vẫn S3 do migration009 chưa áp cloud.
Xem doc/parser-five-second-implementation.md; Supabase rollout và nghiệm thu còn mở.

## Parser Supabase rollout — 2026-10-19

Migration009 do người dùng áp đã được probe PASS. Parser .env/Docker env chuyển
STORAGE_PROVIDER=supabase, API/worker recreate healthy; runtime adapter đã xác nhận.
S3 credentials giữ cho lịch sử. Synthetic CV DOCX7.945s/JD DOCX4.922s, JSON và
cleanup PASS; chưa browser/p80. Trạng thái Supabase rollout hoàn tất thay ghi chú
blocked phía trên; mục tiêu đa số CV dưới5s vẫn chưa được chứng minh.

## Mục tiêu performance GitHub/CV — 2026-10-21

Mục tiêu UI cho thao tác chuyển bước là dưới 1 giây. Collection song song hóa các lần đọc độc lập với tối đa 6 luồng, đồng bộ ngân sách GitHub API, worker polling tối đa 500 ms khi rảnh (CV Builder 1 giây khi rảnh) và UI polling 750 ms. Đã bỏ một lượt gọi refresh không cần thiết sau khi collection/draft hoàn tất. Benchmark giả lập 94 request với độ trễ 20 ms/request, 50 tệp, đạt 448 ms; render PDF tổng hợp 8 mục có warm median 13.34 ms. Chưa có phép đo live GitHub/cloud hoặc p95 nên các số này không chứng minh SLO end-to-end dưới 1 giây; provider, DB, storage và mạng ngoài nằm ngoài giới hạn kiểm soát của UI.

## Performance implementation decisions (2026-10-21)

- List GitHub repositories in five-item pages and prefetch one following page after first render. Keep an explicit ?Xem th?m repo? control for progressive display; do not cache authorization or repository pages because GitHub access can be revoked independently of the app connection.
- Reuse the validated repository map when creating a collection job. Repository browsing uses the current owner-bound token and requests only the page being displayed.
- Keep PDF bytes private and streamed by CV Builder. Use a single owner-bound metadata/source RPC before the download, one live GitHub evidence validation, then a version/source recheck after storage IO. Do not mint a storage capability that could remain valid after source deletion/revocation.
- Poll owner-bound compact job states during work; read full results once when a job completes. Record privacy-safe route/stage timing and report nearest-rank p50/p95 from observed logs. Synthetic timings are not production latency evidence.


## End-to-end performance target: GitHub to PDF (2026-10-21)

Target p95 machine processing time is <=30 seconds from accepted GitHub collection request to PDF response, excluding user idle/edit/consent intervals. This is not yet verified: current Docker logs had no route/stage timing records in the last 24 hours. GitHub collection is bounded at 110 seconds and serializes selected repositories; Gemini timeout is 35 seconds, source verification 20 seconds, and storage 15 seconds. These individual limits exceed the end-to-end target. Earlier synthetic measurements (448 ms GitHub fixture, 13.34 ms warm PDF render) do not establish real service latency. Measure queue, each repo, source checks, Gemini, PDF render/upload/download separately and report p50/p95 for at least 30 successful real-repo runs before making an SLO claim. Full audit: `doc/github-cv-builder-performance-audit-2026-10-21.md`.

## PDF delivery and permanent saved-data deletion (2026-10-21)

PDF access remains private and owner-bound. The compact metadata RPC is preferred; older deployments may use owner-scoped job/draft reads plus the database source fence, with matching version/source checks before and after storage IO. A saved CV draft is physically deleted after any queued PDF cleanup finishes; its tombstone remains only while needed to fence late uploads. Deleting a GitHub collection physically removes its job and invokes database triggers to purge dependent saved CVs and GitHub chat sessions. The UI confirms these destructive actions and reports when PDF cleanup is still pending.

## CV Builder pagination and infographic PDF (2026-10-21)

GitHub repositories are returned in five-item cursor pages. The client displays the first page immediately and sequentially prefetches later pages in memory. “Xem thêm” reveals the next ready page without a request wait; failed prefetch can resume from the failed cursor. CV revisions use the same reveal-on-demand pattern over Parser's existing 20-item pages. This cache is session memory only: do not persist private repository names, cursors, or access decisions across sessions, and do not treat it as an authorization cache.

CV Builder exports a two-column A4 infographic with local Noto Sans, semantic navy/blue accents, vector section icons, optional contact fields, grouped skills, user-entered languages, and the usual CV sections. An existing CV revision remains an immutable source; the Builder creates a separate draft and transforms the source segments to the new template. Contact is optional; name and target role remain required. GitHub project blocks state the repository name, URL, and detected technologies, and ask the user to fill in project goal and their role instead of guessing from dependency/file evidence.

The UI may show a qualified skill activity estimate: count distinct YYYY-MM values present in dated references attached to that skill. References are limited to the collector scope of the latest 20 authored commits and up to 10 eligible merged PRs; absence of dates is not zero experience. This metric describes observed repository activity only, not employment tenure, proficiency, or professional experience. Preserve that explanation in the editor and PDF.

Repository names and links are added as local editable sections after generation and excluded from the Gemini request. Manually entered project text remains part of the exact consent preview like other profile fields.

## Dự án nổi bật từ repo — 2026-10-21

CV mới tự thêm mục Dự án nổi bật cho repo có kỹ năng đã được xác nhận mine/partial,
ngay khi chọn vai trò. Nội dung gồm tên repo, mô tả từ các dấu vết triển khai/chức năng
đã đọc, ngôn ngữ, công nghệ/công cụ và URL GitHub hợp lệ. Không suy diễn mục tiêu
sản phẩm, thành tích hoặc phần đóng góp từ dependency. Bản nháp chỉ có technology
nêu rõ công nghệ được ghi nhận và xác nhận, không khẳng định đã triển khai.
Giữ nội dung người dùng đã sửa khi tập citation không đổi; repo-project-* vẫn được
loại khỏi payload Gemini và phải lưu/duyệt trước khi xuất PDF.

## Agent tư vấn tự gọi công cụ (đợt 1), 2026-12-09

Người dùng chốt: làm agent công cụ trước, phỏng vấn thử dựa trên dự án thật là đợt 2; demo dưới 1 tháng; đồng ý bằng
cách chọn nguồn khi tạo phiên; đặt trong tab Tư vấn AI. Thay phạm vi "chưa cần agent gọi tool": phiên chat mới
`context.kind='agent'` với `sources {cvRevisionIds≤3, taskIds≤3, githubJobIds≤2}` (ít nhất 1). Migration
`202612090001_advisor_agent.sql` (`advisor_agent_binding`, nhánh agent trong wrapper `advisor_context`) kiểm tra owner
khi tạo (CV confirmed, matching COMPLETED, GitHub REVIEW/COMPLETED còn kết nối) và đóng băng allowlist
`{kind,sources,consentVersion:1}`; nguồn xóa sau đó được tool báo `source_unavailable`, không hỏng cả phiên.
Gemini function calling chỉ thấy alias cv1/m1/gh1 và ba tool chỉ đọc: `get_cv(source,query?)`,
`get_match_result(source)`, `get_project_evidence(source,repository?)` (README, chức năng, applications, skill+level).
Mỗi tool đọc qua RPC owner-bound sẵn có, tối đa 8.000 ký tự/tool, 24.000/lượt; tối đa 4 bước × 4 lời gọi, giữ 13 s
cho bước trả lời cuối (schema Advice + `validate_reply`, chỉ dẫn khóa nguồn tool đã trả). Lượt agent tối đa 35 s
(lease 40 s), chat thường giữ 18 s. `reply.steps` lưu tool/alias/nhãn/số đoạn, UI hiện "Các bước agent đã làm".
Không ghi dữ liệu, không web, không sửa CV. Người dùng phải áp migration lên Supabase trước khi dùng phiên agent.

## Bỏ trang "Đối chiếu GitHub với CV", 2026-12-10

Người dùng yêu cầu xóa trang cũ hiện ra sau khi liên kết GitHub. `features/github/GithubPanel` và view
`github` đã bị xóa; OAuth callback (`?code&state`) giờ đưa về "GitHub, CV & Tạo PDF", nơi Builder gọi
`POST /github/callback` rồi tải repo. Builder có thanh "Kết nối GitHub": Cấp quyền thêm repo, Liên kết lại,
Ngắt liên kết (giữ lịch sử) và Ngắt và xóa dữ liệu GitHub (`DELETE /github/connection?purge=true`, có xác nhận).
Chat ngữ cảnh `github` cũ không còn lối tạo mới từ UI (phiên cũ vẫn mở được); agent tư vấn thay thế.
Backend GitHub API không đổi.

## Phòng phỏng vấn: AI đọc câu hỏi, 1 phút chuẩn bị, tự ghi âm và tự gửi, 2026-12-11

Người dùng yêu cầu thiết kế lại trang phỏng vấn (theo nguyên tắc taste-skill áp cho màn hình ứng dụng), AI tự đọc câu hỏi
khi bấm bắt đầu, cho 1 phút chuẩn bị rồi ghi âm ngay sau đó, phóng to biểu tượng micro và tắt ô chat khi phỏng vấn. Đã chốt:
giọng đọc là Gemini TTS (dự phòng giọng trình duyệt cùng ngôn ngữ, không có thì chỉ hiện chữ); dừng ghi là tự gửi câu trả lời,
không có bước sửa bản chép lời. Endpoint mới `POST /chat/sessions/{id}/speech {requestId}`: server tự đọc block `question`
của lượt COMPLETED cùng requestId trong phiên interview của chính chủ (không nhận văn bản tự do), bỏ markdown/`[[ ]]`, thêm
"Câu hỏi n."; gọi `GeminiClient.speak` (`ADVISOR_TTS_MODEL`, mặc định `gemini-3.8-flash-lite-tts`, khoảng 3 s cho câu 10 s
theo probe thật; `ADVISOR_TTS_VOICE` mặc định `Kore`; PCM L16 được bọc WAV), trả `{mime:'audio/wav', audio: base64}`. Cache
trong bộ nhớ 32 câu theo (user, phiên, requestId), tối đa 20 lần đọc mới mỗi 10 phút mỗi người, 5xx thử lại một lần, lỗi
thì 503 để trình duyệt dùng giọng dự phòng. Không lưu audio, không migration. Gateway thêm route `speech` (giới hạn 64 KB).
Frontend: `InterviewStage` thay ô chat trong lúc phỏng vấn (ô chat chỉ quay lại sau tổng kết để hỏi thêm). Các bước: đọc
câu hỏi → đếm ngược 60 s (vòng tiến trình quanh nút micro 104 px; "Trả lời ngay", "Nghe lại câu hỏi") → tự bật ghi âm (tối
đa 2 phút, sóng âm, "Dừng và gửi câu trả lời", "Ghi âm lại từ đầu") → chép lời rồi tự gửi với requestId của bản ghi. Câu
hỏi đến trong lúc người dùng đang ở màn hình thì tự đọc; mở lại buổi cũ thì chờ bấm "Nghe câu hỏi và bắt đầu". Quyền micro
được hỏi ngay khi bấm "Bắt đầu phỏng vấn"; bị từ chối hoặc trình duyệt không hỗ trợ thì chuyển sang gõ câu trả lời. Chép lời
lỗi thì không gửi gì, cho "Ghi âm lại" hoặc "Gõ câu trả lời". Màn thiết lập chia hai cột: ba bước của buổi phỏng vấn và form.

## Phân tích cách trình bày câu trả lời bằng giọng nói (đợt 3 của kế hoạch giọng nói), 2026-12-11

Cùng một lần gọi `GeminiClient.transcribe` (model `ADVISOR_AUDIO_MODEL`, để trống thì dùng `ADVISOR_MODEL`) trả `text`
và `delivery`: giọng điệu (confident|calm|hesitant|rushed|monotone + lý do), độ rõ ràng và độ trôi chảy 1–5, cấu trúc
(direct|star|rambling|unclear + ghi chú), cụm từ mơ hồ, 1–4 gợi ý, bản nói gọn hơn. Nhận xét viết theo ngôn ngữ giao
diện; bản nói gọn giữ ngôn ngữ người nói. `app/voice.py` kiểm tra: cụm từ mơ hồ phải có trong bản chép lời, bản nói gọn
có số không xuất hiện trong lời nói thì bị bỏ, sai schema thì `delivery=null` (bản chép lời vẫn trả về). Chỉ số khách
quan: trình duyệt đo bằng Web Audio (`voiceMetrics.ts`, RMS mỗi 50 ms, ngưỡng theo nền ồn, ngắt quãng ≥0,7 s giữa hai
đoạn nói) rồi gửi `durationMs, speakingMs, pauses, longestPauseMs` (đủ cả 4 hoặc không gửi, có giới hạn); server đếm từ
(tiếng Việt là số tiếng), từ đệm theo danh sách vi/en khớp nguyên từ (không đếm "thì", "là", "kiểu", "like"), lặp từ
liền nhau và tốc độ nói. Endpoint nhận thêm `requestId` của lượt trả lời sắp gửi và lưu qua migration
`202612110002_advisor_voice_answers.sql` (bảng `advisor_voice_answers` khóa `(session_id, request_id)`, cascade theo
phiên, RPC `advisor_voice_save`/`advisor_voice_list` kiểm chủ phiên, phiên interview, tối đa 40 dòng mỗi phiên, chỉ
service_role). Không lưu audio. `GET /chat/sessions/{id}` gắn `voice` vào lượt có cùng requestId; chưa áp migration thì
vẫn chép lời và phân tích được nhưng không lưu lại (`saved=false`). Giao diện: thẻ "Cách trình bày" dưới câu trả lời;
tổng kết buổi phỏng vấn thêm "Độ trôi chảy khi nói: câu 1: x/5 → …". Probe thật flash-lite: khoảng 2 s mỗi lần, phân
tích hợp lệ. Người dùng phải áp migration trước khi muốn lưu lại phân tích.

Tốc độ nói (2026-12-11): server tự nhận xét tốc độ từ số đo, không để Gemini đoán. `metrics.pace {label: slow|good|fast|too_fast, low, high}` theo khoảng dễ nghe 120–170 từ/phút (vi) hoặc 110–160 (en); `fast` là vượt tối đa 40. Khi tốc độ không ở mức vừa phải, gợi ý đầu tiên là câu có số đo, ví dụ "Bạn nói 240 từ/phút, nhanh hơn mức dễ nghe 120–170 từ/phút…". Prompt cấm model nhắc tốc độ; `check_delivery` vẫn bỏ gợi ý và mệnh đề lý do có nói về tốc độ, đổi `rushed` thành `hesitant`/`calm` nếu số đo không nhanh. Giao diện ghi đơn vị "từ/phút" (mỗi tiếng tiếng Việt tính là một từ) kèm nhãn Chậm/Vừa phải/Hơi nhanh/Quá nhanh và khoảng dễ nghe; ô tốc độ được tô màu hổ phách khi lệch khoảng. Ô điểm câu trả lời được làm lớn hơn (số điểm 1.35rem, thanh 5 nấc rộng hơn).

## Trả lời phỏng vấn bằng giọng nói (đợt 2 của kế hoạch giọng nói), 2026-12-11

Trong buổi phỏng vấn, nút "Trả lời bằng giọng nói" (`features/interview/VoiceRecorder.tsx`) xin quyền micro khi bấm,
ghi bằng MediaRecorder (webm/opus, dự phòng ogg/mp4, 32 kbps, tối đa 2 phút, có đồng hồ, "Dừng và chép lời", "Hủy"), tắt
micro ngay khi dừng. Audio gửi thô tới `POST /api/chat/sessions/{id}/transcriptions?language=` (Gateway giới hạn riêng 2 MB,
các route chat khác giữ 64 KB). Advisor kiểm MIME/kích thước/chủ phiên/phiên interview/12 lần mỗi 5 phút, gửi inline
cho Gemini (`GeminiClient.transcribe`, `ADVISOR_MODEL` flash-lite đủ dùng theo probe thật; không tự chạy Whisper, không
GPU), không lưu hay log audio, trả `{text}`. Bản chép lời chèn vào ô trả lời để người dùng sửa rồi gửi qua `messages`
như câu gõ, nên chấm điểm và dữ liệu lưu không đổi; không có migration. Dòng đồng ý: "Ghi âm được gửi Google Gemini để
chép lời, không được lưu." Lỗi micro (bị từ chối/không có/đang bận), quá tải và lời trống có thông báo riêng; lỗi không
xóa chữ đã gõ. Đợt 3 đã làm (xem mục trên).

## "Luyện tập phỏng vấn" thành chức năng riêng (đợt 1 của kế hoạch giọng nói), 2026-12-11

Người dùng yêu cầu tách phỏng vấn thử thành mục menu riêng, đợt 2 thêm speech-to-text, đợt 3 phân tích hành văn/giọng
điệu/độ trôi chảy của ghi âm. Đã chốt: STT do Gemini nghe ghi âm (không tự chạy Whisper, không GPU; VM chỉ chuyển tiếp
audio ≤2 MB), không lưu file ghi âm (chỉ chữ + chỉ số), chuyển hẳn phỏng vấn khỏi Tư vấn AI. Đợt 1 đã làm: mục
"Luyện tập phỏng vấn" (`features/interview/InterviewPracticePanel`, view `interview`, gắn khi mở lần đầu rồi giữ ẩn);
Tư vấn AI bỏ lựa chọn "Phỏng vấn thử". API tư vấn chuyển sang `shared/api/advisor.ts` (chat và interview dùng chung,
không import chéo feature); `AdvisorReply`, `AgentSourcePicker` ở `shared/ui`. Danh sách phiên lọc theo
`GET /chat/sessions?mode=chat|interview` qua RPC mới `advisor_list_sessions` (migration
`202612110001_advisor_session_mode.sql`, phải áp trước deploy; nếu chưa áp, API lọc trên một trang cũ). Không đổi
binding, pipeline chấm hay dữ liệu cũ; phiên phỏng vấn cũ hiện ở mục mới. Đợt 2/3 theo kế hoạch: endpoint
`transcriptions`, `ADVISOR_AUDIO_MODEL`, bảng `advisor_voice_answers` (không audio).

## Phỏng vấn thử dựa trên dự án thật (agent đợt 2), 2026-12-10

Người dùng chốt: hỏi–đáp và chấm từng câu; CV bắt buộc, GitHub và kết quả đối chiếu tùy chọn; người dùng chọn 3–10 câu;
xong tự commit/push/deploy. Phỏng vấn là phiên agent có `context.interview {questionCount}` (migration
`202612100001_advisor_interview.sql` thay `advisor_agent_binding`: binding agent thường giữ nguyên, interview cần ≥1 CV,
3..10, đóng băng cùng allowlist). Server (`app/interview.py`) quyết định bước từ các lượt COMPLETED: `ask` (câu 1) →
`evaluate_and_ask` → `evaluate_and_finish` (tổng kết) → sau đó phiên thành chat agent thường. Mỗi lượt vẫn đọc nguồn
bằng 3 tool chỉ đọc; `INTERVIEW_RULES` yêu cầu câu hỏi công nghệ trong CV + câu hỏi về repo thật (chức năng, lý do áp
dụng Redis/RabbitMQ/JWT…, thiết kế, test), một câu hỏi/lượt, block `question` duy nhất ở cuối có dẫn nguồn; skill chỉ
"khai báo" chỉ được hỏi như khái niệm. Schema `InterviewAdvice` thêm `score` 1–5 (null khi chỉ hỏi), kiểm bởi
`check_interview_reply`; reply lưu `interview {step,total,final,questionNumber,answeredQuestion,score,focus}`. Lịch sử phỏng vấn
gửi tối đa 11 lượt/16.000 ký tự. Bước tool sau đã có nguồn mà lỗi/timeout thì trả lời bằng nguồn đã đọc. UI: Ngữ cảnh
"Phỏng vấn thử" (chọn nguồn, số câu, nút "Bắt đầu phỏng vấn"), nhãn "Câu hỏi x/N", "Điểm câu trả lời câu k", "Tổng kết
buổi phỏng vấn" kèm điểm từng câu (frontend không tính điểm trung bình). Người dùng phải áp migration trước khi dùng.
