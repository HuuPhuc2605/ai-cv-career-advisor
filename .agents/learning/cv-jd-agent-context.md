# Ngữ cảnh bắt buộc trước khi code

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

## Câu hỏi "bạn đã ứng dụng công nghệ đó trong dự án như thế nào", 2026-12-11

Người dùng yêu cầu thêm loại câu hỏi về cách ứng dụng công nghệ trong dự án. Server (`question_focus` trong
`app/interview.py`) gán `focus` cho từng câu: câu lẻ `applied` (chọn một công nghệ ứng viên thật sự dùng trong một dự án
ở CV hoặc repo GitHub, hỏi luồng cụ thể, lý do chọn, phương án khác, khó khăn và cách kiểm thử; trích dẫn khóa cv:/gh: của
dự án đó), câu chẵn `concept` (kiến thức công nghệ). `payload.interview.focus` gửi cho Gemini; reply lưu thêm
`interview.focus` (lượt cũ không có thì frontend coi là null). Nhãn câu hỏi hiện "Câu hỏi x/N · Ứng dụng trong dự án" hoặc
"· Kiến thức công nghệ". Không cần migration.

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
Sửa sau kiểm tra cloud (2026-12-11): lượt chấm hỏng vì Gemini dẫn lại khóa nguồn của lượt trước/khóa bịa (`Unknown citation` hai lần). Phiên agent giờ bỏ khóa lạ trên block advice/question (`prune_citations`), block fact vẫn kiểm chặt; payload agent có thêm khóa `user:*` để dẫn câu trả lời ứng viên; lỗi kiểm dẫn chứng/timeout có thông báo riêng và log `reason`.

## Bỏ trang "Đối chiếu GitHub với CV", 2026-12-10

Người dùng yêu cầu xóa trang cũ hiện ra sau khi liên kết GitHub. `features/github/GithubPanel` và view
`github` đã bị xóa; OAuth callback (`?code&state`) giờ đưa về "GitHub, CV & Tạo PDF", nơi Builder gọi
`POST /github/callback` rồi tải repo. Builder có thanh "Kết nối GitHub": Cấp quyền thêm repo, Liên kết lại,
Ngắt liên kết (giữ lịch sử) và Ngắt và xóa dữ liệu GitHub (`DELETE /github/connection?purge=true`, có xác nhận).
Chat ngữ cảnh `github` cũ không còn lối tạo mới từ UI (phiên cũ vẫn mở được); agent tư vấn thay thế.
Backend GitHub API không đổi.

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

## Câu có bằng chứng — đợt 3 (testing, Docker/Compose, Socket.IO), 2026-12-08

Người dùng yêu cầu thực hiện đợt 3. `applications` thêm testing (tên tệp test theo runner JUnit/Jest/
Vitest/pytest; không nâng mức), containerization (service trong compose, thư mục có Dockerfile; bỏ dịch
vụ hạ tầng) và realtime (skill mới `socketio`: sự kiện/namespace Socket.IO). Tệp compose được đọc; tệp
test ưu tiên đọc sau tệp chức năng. Câu mẫu "Viết kiểm thử tự động bằng JUnit cho …", "Đóng gói
container cho … bằng Docker", "Áp dụng Socket.IO để cập nhật thời gian thực cho …". Không migration mới,
`promptVersion` giữ 5; repo cần đọc lại. Ba đợt của kế hoạch đã triển khai.

## Câu có bằng chứng — đợt 2 (Redis, JWT/Spring Security, React), 2026-12-08

Người dùng yêu cầu thực hiện đợt 2. `applications` thêm vai trò caching (tên cache/tiền tố key Redis),
authentication (route/controller được bảo vệ; gán cho JWT, nếu không có thì Spring Security; bỏ khu vực
`auth`) và ui (trang React, path react-router). Thêm skill `jwt`, `spring-security`. Chỉ messaging/
database/caching được nâng mức khai báo lên implementation. Câu mẫu "Sử dụng Redis để lưu đệm dữ liệu
cho …", "Áp dụng JWT để xác thực truy cập cho …", "Xây dựng giao diện React cho …". Không migration mới,
`promptVersion` giữ 5; repo cần đọc lại. Đợt 3 (testing, Compose, Socket.IO) chưa làm.

## Câu có bằng chứng cho broker/CSDL — đợt 1, 2026-12-08

Người dùng duyệt kế hoạch mở rộng câu "Xây dựng RESTful API cho …" sang công nghệ khác và chốt đợt 1:
RabbitMQ, Kafka, MySQL, PostgreSQL, MongoDB; broker không tìm được queue/consumer chỉ ghi "sử dụng";
tối đa 5 bullet/repo. Advisor lưu `repo.applications` (tên queue/topic/entity/bảng + tệp bằng chứng,
qua cùng bộ chuẩn hóa tên), nâng CSDL khai báo lên implementation khi có entity/bảng; migration
`202612080001` (phải áp trước deploy) cho RPC project evidence trả `applications`; fence không đổi.
Builder `promptVersion` 5 gửi `application`/`areas` (nhãn) theo fact, kiểm tên thuộc đúng fact, câu
mẫu "Áp dụng RabbitMQ để xử lý bất đồng bộ cho …" / "Thiết kế lưu trữ dữ liệu MySQL cho …". Chi tiết:
`architecture/cv-builder-design.md`. Đợt 2 (Redis, JWT/Security, React) và 3 (testing, Compose,
Socket.IO) chưa triển khai.

## Nhận diện framework và chuẩn hóa chức năng — 2026-12-07 (sửa)

Repo Spring/Express trước đây chỉ đạt mức `technology` vì chỉ tìm lời gọi `alias(`, nên câu
"Xây dựng RESTful API cho …" không được tạo. Advisor giờ coi annotation Spring (`@RestController`,
`@*Mapping`, `@Service`…), `express()`/`Router()`/`router.get(…)`, React hook, mongoose/Redis client,
`@Test`/`describe(` là bằng chứng implementation (import đơn thuần vẫn là technology). Tên chức năng:
các route login/register/refresh/verify/password… gộp thành `auth` (hiển thị "xác thực"/
"authentication"); động từ endpoint (ask, confirm, summary, history, upload…) bị bỏ; route phương
thức Spring được ghép với tiền tố `@RequestMapping` của lớp; xếp hạng ưu tiên mục có cả tệp
controller lẫn route. Repo đã đọc trước bản sửa cần đọc lại để có fact/resource mới.

## CV Builder: chức năng có bằng chứng từ route/controller — 2026-12-07 (bổ sung)

Người dùng mở rộng scope: bullet được nêu chức năng cụ thể (vd. "Xây dựng RESTful API cho
tour, booking, … và quản trị") nhưng chỉ từ bằng chứng trong repo. Advisor đọc tối đa 40 tệp,
ưu tiên README → tệp đã đổi → manifest → tệp route/controller; trích `resources` bằng quy tắc
từ chuỗi route (Spring/Express/FastAPI/Nest/Django) và tên tệp controller/router (không đọc
prose, không suy đoán), mỗi mục ≤3 bằng chứng {path, route}; `httpRoutes` cho phép chữ
"RESTful". Migration `202612070002` thêm `resources` vào RPC project evidence. **Tên chức năng
được gửi cho Gemini** (nhãn, không path/code) chỉ khi repo có fact API ở mức implementation/
contribution; Gemini phải bọc tên trong `[[ ]]`. Builder loại câu có tên ngoài danh sách repo đó,
danh sách sau "cho/for" có mục chưa đánh dấu, "RESTful" không có route HTTP, số hoặc đường dẫn;
câu lỗi dùng câu mẫu. `promptVersion` 4. CV/PDF chỉ có câu sạch (không đường dẫn); bằng chứng
(route/tệp, link GitHub tại SHA) chỉ hiện ở màn duyệt "Bằng chứng trong repo".

## CV Builder: kinh nghiệm công nghệ theo repo — 2026-12-07

Người dùng chọn: Gemini viết câu từ nhãn, đặt trong từng "Dự án nổi bật". Advisor lưu
`locations` (≤5 path + feature cùng tệp) cho mỗi finding và RPC/endpoint mới
`advisor_builder_project_evidence` / `/internal/cv-builder/project-evidence` (migration
`202612070001`); fence `advisor_builder_evidence` không đổi để draft cũ không bị "Source
changed". Payload Builder `promptVersion` 3 thêm `projectUses` theo khóa mờ `repo-N`, chỉ có
skill/level/role/verification/purposes, vẫn không gửi code/diff/path/tên repo. Builder kiểm
từng bullet, dùng câu mẫu khi dòng không hợp lệ, gắn path cục bộ; frontend gộp vào mục dự án.
Chi tiết: `architecture/cv-builder-design.md`, `architecture/cv-builder-api-contract.md`.
Migration Advisor phải áp lên Supabase trước khi deploy; job thu thập cũ chỉ có một path/skill.

## CV Builder: nhãn CV, mô tả repo có nguồn và cache menu — 2026-10-22

Yêu cầu thiết kế mới: CV lưu/hiển thị theo tên và vị trí mục tiêu; dùng
`profile.name` + `profile.targetRole` làm nhãn draft và tên PDF tải xuống đã
chuẩn hóa, không dùng PII làm storage key. Mục dự án phải đọc nội dung GitHub
thật tại SHA đã pin (README và tệp chức năng liên quan), có citation đường dẫn/
SHA để người dùng sửa/duyệt. Không chạy mã hoặc gửi code/diff cho Gemini; không
suy mục đích/vai trò/thành tích nếu thiếu nguồn—yêu cầu người dùng bổ sung.

Menu Lịch sử, GitHub & CV, Tạo CV & PDF dùng cache trình bày trong bộ nhớ gắn
tài khoản/phiên, làm mới nền, xóa khi logout/đổi tài khoản và invalidate sau
mutation thành công. Cache không thay owner/source/approval checks và không lưu
token/CV vào localStorage. Repo list tải 5 mục đầu, prefetch tối đa tổng 15; chỉ
khi người dùng yêu cầu xem quá 15 mới gọi trang GitHub tiếp theo. Cursor lỗi có
thể retry mà vẫn giữ trang đã tải. Thiết kế này chưa triển khai; thay ghi chú cũ
về prefetch mọi trang và mô tả dự án chỉ dựa metadata/dấu vết.

## Đọc trước repo âm thầm — 2026-10-21

Người dùng duyệt cách A: lựa chọn repo ổn định 3 giây trong Builder đang mở thì
tự tạo job thu thập, không thông báo đọc trước/khóa giao diện/tự chọn lượt.
Bấm đọc sớm dùng chung request/job, chưa xong thì tiếp tục chờ như hiện tại.
Nhận lại job kiểm quyền GitHub trực tuyến, connection generation và HEAD; HEAD
đổi tạo lượt mới, không dùng dữ liệu cũ như dữ liệu mới. Giữ owner/deletion fence,
SHA, consent trước Gemini. Không refresh bootstrap/repositories sau create.
Job đã gửi vẫn có thể hoàn tất/lưu lịch sử khi đổi lựa chọn. Bộ nhớ điều phối chỉ
thuộc panel/tài khoản; xóa lịch sử hủy lựa chọn và chờ request tạo đang chạy.
Mục tiêu click-to-REVIEW dưới 3s cho dữ liệu chuẩn bị sẵn, không cam kết lượt lạnh.
Kế hoạch và giới hạn: github-silent-prefetch-plan.md; đo thật SLO còn cần nghiệm thu.

### Fix 503 xác minh lượt đọc trước

Ảnh DevTools cho thấy job tạo nền trả201 rồi activation trả503. Nguyên nhân là
activation cuối gọi `advisor_github_job_status`, migration compact status chưa
có ở runtime này. Chuyển fence cuối sang RPC `advisor_github` action read vốn có,
owner-bound và đã fence account deletion; vẫn kiểm usable/generation trước trả.
Không thêm DDL, không bỏ kiểm HEAD/quyền. Service6: 38 PASS/2 integration SKIP.

## CV: xem trước và chọn màu theo mẫu — 2026-10-21

Người dùng yêu cầu xem trước và chọn màu toàn CV, bố cục ảnh mẫu hai cột với
ảnh tròn, dòng thông tin đầu CV, sidebar liên hệ/kỹ năng/ngoại ngữ và cột nội dung.
Profile thêm accentColor (HEX6), photoData (PNG/JPEG inline nhỏ, tùy chọn),
headlineDetails. Lưu trong profile JSON cùng CAS/hash/revision, đổi thiết kế phải
lưu và duyệt lại; không DDL. Ảnh và màu bị loại khỏi payload Gemini.
POST /cv-builder/drafts/{id}/pdf-preview nhận expectedVersion/profile/selections/
sections, kiểm owner/source/version trước và sau render, trả PDF no-store, không
lưu hoặc tự approve. Frontend dùng đúng renderer xuất, debounce500ms và bỏ phản
hồi cũ; nhãn xem trước ghi rõ nội dung đang chỉnh sửa. Màu sáng được làm đậm cho
chữ/icon; nền là tint cùng màu. Bar ngoại ngữ chỉ theo CEFR/bản ngữ do người dùng
ghi rõ, không suy năng lực. Noto Sans Bold đóng gói, không tải ảnh qua URL.
Chi tiết doc/cv-appearance-preview.md.

## PDF: icon theo nội dung và tận dụng A4 — 2026-10-21

Người dùng yêu cầu sửa icon và khoảng trắng phía dưới PDF theo ảnh infographic
đính kèm. Renderer ReportLab dùng icon vector riêng cho hồ sơ/công việc/học vấn/
dự án/thành tích/ngoại ngữ và từng trường liên hệ. Nền sidebar thuộc page template,
kéo tới lề dưới; frame có padding tường minh, body 10.5–11pt, spacing đo trước khi
mở rộng một trang. Giữ phân trang và chữ Việt chọn được, không tự thêm nội dung
để lấp khoảng trắng. Các dự án cùng nhóm có một heading, vẫn giữ từng dự án.
Không đổi approval/revision/storage và không thêm RDLC/.NET. PDF đã xuất giữ nguyên;
tải lại giao diện rồi tạo lượt PDF mới để nhận mẫu mới. Xem doc/pdf-layout-fix-2026-10-21.md.

## CV Builder: phân trang nền và mẫu infographic — 2026-10-21

Danh sách repo GitHub và CV hiển thị từng trang 5 repo / 20 CV. Sau khi nhận trang đầu,
frontend lần lượt tải trước các trang còn lại trong nền và chỉ thêm vào danh sách khi người
dùng bấm “Xem thêm”. Đây là cache trong bộ nhớ của phiên giao diện; không lưu quyền GitHub
hay danh sách riêng tư bền vững. Nếu API từ chối trang nền, nút thử tải tiếp dùng cursor lỗi.

PDF Builder dùng bố cục infographic hai cột: thông tin liên hệ, kỹ năng theo nhóm và ngoại
ngữ ở cột phụ; giới thiệu, kinh nghiệm, học vấn, dự án, thành tích và các mục nguồn CV ở
cột chính. Contact là tùy chọn; chỉ tên và vị trí mục tiêu bắt buộc. CV được chọn chỉ là
nguồn để tạo một draft mới, không sửa revision CV gốc. Kỹ năng repo giữ citation và vai trò
đã được người dùng xác nhận. Số tháng được ghi rõ là số tháng có dấu vết theo skill, tính từ
các tháng YYYY-MM khác nhau trong tối đa 20 commit và 10 PR được đọc; đây không phải thời
gian làm việc hay số năm kinh nghiệm. Mô tả repo là bản nháp dựa trên tên repo/kỹ năng được
phát hiện, yêu cầu người dùng bổ sung mục tiêu và phần việc thực hiện.

Các quyết định này thay cho ghi chú cũ về việc chỉ cung cấp CV đã xác nhận ở một trang hoặc
không hiển thị bất kỳ ước lượng hoạt động nào; không suy diễn thâm niên nghề nghiệp.

## Builder: technology được người dùng xác nhận — 2026-10-20

Người dùng phản ánh chọn Java/Spring/JUnit nhưng facts chỉ còn Java. Nguyên nhân
lọc level technology trong prepare và ba vị trí frontend. Đã giữ mọi selected
mine/partial với level gốc; technology thêm verification=user_confirmed và
implementationVerified=false, prompt không được nâng thành công việc triển khai.
PromptVersion2 yêu cầu preview/consent mới, không tự gửi lại payload cũ. UI đồng
bộ skill và section, giữ unsure/notmine ngoài CV. Đây là thay đổi quy tắc Builder,
không thay Advisor GitHub/chat hoặc suy level từ dependency.

## Builder: giữ kỹ năng đã chọn — 2026-10-20

UI đồng bộ kỹ năng eligible từ selections vào section mục3; backend giữ lại
skill mà model bỏ sót trước validator/finish. Không thay quy tắc mine/partial và
implementation/contribution. version SQL vẫn CAS counter, UI gọi bản nháp/CV
hiện tại để không đánh đồng lần save với số phiên bản CV phát hành.16backend/
4browser PASS; không migration mới. Chi tiết doc/cv-builder-pdf-fix.md.

## Builder biên soạn/PDF đã sửa sau rollout — 2026-10-20

Runtime hiện có migration và container service7. Nguyên nhân job FAILED liên tiếp:
Gemini400 với Pydantic full schema. Đã gửi schema cấu trúc inline, giữ kiểm tra
Pydantic/dẫn chứng/số ở backend; UI giữ preview/consent nếu draft/version không
đổi, chỉ hiển thị latest job mỗi loại.15backend/4browser PASS, synthetic PG local
+Gemini thật+Storage thật tải PDF200. Đã rollout API/worker/frontend; không tự
retry dữ liệu cá nhân. Xem doc/cv-builder-pdf-fix.md. Ghi chú thiếu migration trước
đây là trạng thái lịch sử, không còn mô tả runtime hiện tại.

## Chẩn đoán PDF Builder — 2026-10-20

Service7 có code/test local nhưng chưa được bật trong Docker. Probe cloud xác nhận
Builder001 và Advisor004 RPC thiếu (404/PGRST202). Đã tạo bucket private
cv-builder-exports/PDF6MB và sinh internal key trong .env Advisor bị ignore.
Chưa áp DDL cloud vì không có SQL management connection. Bundle chuẩn bị bằng
scripts/build-cv-builder-migrations.ps1 tại .local/cv-builder/cv-builder-reviewed.sql;
chạy scripts/cv-builder-doctor.py rồi scripts/start-cv-builder.ps1 sau khi áp SQL.
Chi tiết doc/cv-builder-pdf-fix.md. Không coi local PDF/PG tests là cloud E2E.

## Phạm vi mới đã xác nhận — CV Builder, 2026-10-20

Người dùng đã duyệt service độc lập `services/7.cv-builder-service/`, giữ hai luồng:
(1) CV + repo → đối chiếu kỹ năng → xác nhận → biên soạn/duyệt → PDF;
(2) repo không CV → xác nhận kỹ năng/dự án → bổ sung hồ sơ → biên soạn/duyệt → PDF.
Builder sở hữu đối chiếu/xác nhận, hồ sơ bổ sung, bản nháp, phiên bản CV biên soạn
và metadata tệp xuất; Parser giữ CV gốc/revision, bộ đọc GitHub giữ tại Advisor
giai đoạn đầu. Không ghi chéo bảng, không thay điểm matching. Hệ thống đích bảy
service; CV bắt buộc chỉ trong matching, không trong luồng tạo CV mới.
Phạm vi này thay ràng buộc cũ sáu service và chỉ sao chép gợi ý GitHub, đồng thời
thay ownership phiên bản CV/PDF ban đầu của Advisor. Runtime hiện chưa thay đổi.
Người dùng đã duyệt dữ liệu/bằng chứng/biểu mẫu, snapshot/hash, đổi đầu vào phải
duyệt lại và PDF từ đúng revision approved/private trong bản thiết kế; không hỏi lại.
Thiết kế: `architecture/cv-builder-design.md`; kế hoạch:
`github-cv-builder-plan.md`. Chưa code/migration/test cho Builder. Cần hợp đồng
collection repo-only (hiện JobInput bắt buộc cvRevisionId), snapshot/consent/xóa
dẫn xuất và review quyền trước triển khai. Stack/renderer/SLO cụ thể chưa chốt.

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
| RAG trên kho tri thức nghề nghiệp offline đã duyệt | Fine-tune LLM/scrape CV tự do | Đo được grounding so với baseline; truy xuất không làm model tự học; CV chỉ dùng khi có quyền/consent |
| Benchmark Matcher có người gán nhãn trước, fine-tune E5 sau | Thêm tính năng mới; tự train LLM/agent | Hệ thống đã đủ rộng; thiếu số liệu chất lượng; E5-small fine-tune được trên GPU miễn phí và so sánh được trên cùng tập test |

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

`services/3.user-service` đã chuyển auth và tài khoản sang Supabase Auth/PostgreSQL, bỏ MySQL/Redis/OTP-JWT tự quản lý và AWS avatar. Đã có đăng ký/xác minh/gửi lại, login, recovery, đổi mật khẩu, refresh/session qua cookie HttpOnly, logout local, hồ sơ và consent dùng UUID/RLS. API yêu cầu header chống CSRF và Origin allowlist; refresh token không trả trong JSON. Frontend chưa tích hợp.

Migration và hướng dẫn: [User Service Supabase](../../services/3.user-service/docs/supabase-setup.md). 23 kiểm thử backend mock/JWKS ký thật đạt; health 200 và Compose config hợp lệ. JWKS project thực tế là ES256. Kiểm tra chỉ đọc profiles/training_consents trả PGRST205: chưa sẵn sàng trong schema cache. Chưa áp dụng migration, cấu hình email OTP hoặc chạy E2E trên Supabase thật. Docker daemon chưa chạy nên chưa build/run image. Không tự di chuyển hoặc xóa database cũ.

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

## Workflow verification documentation — 2026-10-06

Người dùng xác nhận scope bộ testcase Postman, luật agent và README Service2; không bổ sung chức năng Java trong nhiệm vụ này. Tài liệu: `services/2.workflow-orchestrator/docs/postman-testcases.md`, README.md, AGENTS.md; kế hoạch root `workflow-service-test-plan.md`. Phân biệt RPC, Java API chưa có controller và event integration. User Service không có README riêng; tham khảo docs/supabase-setup.md.

Cập nhật thay các ghi chú401 cũ: nguyên nhân đã tìm là biến SUPABASE_SECRET_KEY trùng; người dùng xóa dòng sai và tạo workflow HTTP thành công. Người dùng áp dụng RPC và test transition SQL trong transaction rollback thành công; không chứng minh Java/E2E. Audit trigger legacy từng lỗi search_path/table/column, cần đối chiếu trigger với RPC tránh ghi trùng. Thiếu controllers, matching/DLQ/deletion listeners, JWKS và CV ownership/auth UUID integration; idempotency qua retry và commit→publish là rủi ro cần xử lý. Bộ testcase chưa thực thi trong nhiệm vụ tài liệu này.


## Runtime Service2 — 2026-10-07

Đã triển khai controller workflow/admin, Supabase JWT JWKS ES256/RS256 và ownership CV; Redis IAM/TLS dùng AWS profile local hoặc EC2 role, RabbitMQ AMQPS, npm start port8002. Parser dùng DIRECT document_parsing (cấu hình RABBITMQ_EXCHANGE); Matcher DIRECT career_matching với match.requested/career.matched/match.failed. Giữ workflow-exchange TOPIC hiện có.

Migration202610070003 thêm outbox, retry/notification atomic qua trigger và deletion RPC. Chưa áp dụng cloud; health DOWN khi thiếu outbox. Publisher confirm và giao nhận at least once; worker chưa echo attempt nên event muộn cùng state giữa retry còn giới hạn. README và docs/runtime-verification.md là hướng dẫn runtime hiện tại; ghi chú cũ thiếu controller/HMAC đã superseded. E2E sau migration cần CV thử, Parser/Matcher thực sự chạy.

## Service 4 — rà soát và kế hoạch ngày 2026-10-07

Người dùng xác nhận phạm vi hoàn thiện năm component C3, CV/JD Việt–Anh, PDF/DOCX tối đa 10 MB, demo 10 phiên, mục tiêu dưới 60 giây cần đo; retry hữu hạn, quyền dữ liệu, revision/dẫn chứng và xóa, chưa OCR/matching/agent tư vấn trong Parser. Đã chuẩn bị thiết kế, kế hoạch ở root, AGENTS service, rule và testcase. Đây là nhiệm vụ tài liệu: chưa sửa runtime, migration hoặc cấu hình cloud.

Code hiện đã có build_pipeline wiring, SQLAlchemy/PostgreSQL, consumer/Celery/storage/Gemini; 10 mock tests đạt trong lượt audit. Chưa có JD/revision/source, idempotency/outbox bền vững, auth internal, deletion; retry internal trả 501. Default DIRECT workflow-exchange lệch Workflow TOPIC workflow-exchange và DIRECT document_parsing; phải hòa giải config. Normalizer hiện bỏ unknown skills, cache hash thiếu owner/version và không lưu result cho task mới. Audit không xác minh lại DB/cloud.

Hướng kế hoạch: hoàn thiện pipeline hiện có; giữ SQLAlchemy adapter Parser, không tự áp dụng quyết định Supabase HTTP của Workflow sang Parser. Đề xuất inbox/job/outbox, lease/late ACK/recovery, cache theo owner+version, giữ unmapped skill, envelope attempt/revision và tombstone cleanup. Event/API/schema v2 phải đồng bộ consumer và schema trước rollout; chi tiết kỹ thuật là bản đích chưa triển khai. Workflow cần chờ xác nhận extraction/revision trước matching; Matcher cần dùng đúng input version, không chỉ profile cũ.

Tài liệu: [kế hoạch](../../document-parser-completion-plan.md), [audit](../../services/4.document_parser-service/architecture/04-document-parser-audit.md), [design](../../services/4.document_parser-service/architecture/04-document-parser-design.md), [AGENTS](../../services/4.document_parser-service/AGENTS.md), [rule](../rules/document-parser.md), [testcases](../../services/4.document_parser-service/docs/runtime-verification.md). Thay ghi chú cũ về Parser stub; không coi mock PASS/health là E2E hoặc hoàn chỉnh.

## Service 4 — code runtime ngày 2026-10-07

Theo yêu cầu triển khai, đã bổ sung runtime CV tương thích Workflow: DIRECT document_parsing, intake kiểm owner/source/attempt qua cvs/workflows, durable parser_jobs trước ACK, lease/recovery và ngân sách retry DB, result cv_analyses+outbox transaction, publisher confirm. Listener Workflow kiểm attempt cũ. Có file signature/ZIP/bytes limit, DOCX bảng/PDF page sources, CV/JD extraction schema/evidence, giữ unknown skill; chặn HTTP URLs, dùng key hoặc s3://bucket/key. Hash cache không scope owner/version bị tắt.

Có Supabase JWKS JWT cho API tài liệu, internal token fail closed, revision bất biến/xác nhận, deletion tombstone/account lock/cleanup và readiness DB/broker/worker. API retry hiện 409 qua Workflow, thay ghi chú 501. Runtime đọc object đã đăng ký, không upload thêm bản sao. Migration năm bảng Parser chuẩn bị nhưng chưa áp dụng cloud; database probe OperationalError. 34 tests local Parser đạt (SQLite/mock, không phải PostgreSQL concurrency/E2E); Workflow 22 ca, 2 AWS skipped, build đạt; Compose config kiểm tra được. LLM/cloud và 10 phiên chưa đo.

Chưa hoàn tất toàn kế hoạch: JD metadata/Workflow flow riêng, state chờ xác nhận/Gateway/Matcher exact revision, public upload/register và cache theo version. Không coi code CV v1 là scope CV/JD hoàn chỉnh. Hướng dẫn mới: [runtime-implementation](../../services/4.document_parser-service/docs/runtime-implementation.md). Không tự chạy migration hoặc đổi secret/schema ngoài nhiệm vụ.

## Service 4 — Supabase Data API đã xác nhận ngày 2026-10-07

Người dùng xác nhận Parser dùng cùng project Supabase và bảng nghiệp vụ với Service 2/3, PostgREST + RPC, được bổ sung bảng parser_* cho reliability/revision. Quyết định này thay thế SQLAlchemy/DSN runtime đã chọn trước đó. Code runtime API/consumer/worker/pipeline đã chuyển sang Supabase adapters; DATABASE_URL không còn bắt buộc. SQLAlchemy store còn làm local reference test, không kết nối cloud trong runtime.

Đã probe chỉ đọc Data API metadata thành công, xác minh cvs/cv_analyses/skills/workflows chung. cv_analyses có status default PENDING; skills không có normalized_name; IDs/user IDs/cv IDs hiện varchar. RPC skill lookup theo name; finish giữ status legacy default, parse state ở parser_jobs, không ghi workflow state. Backend sb_secret_* gửi apikey, không Bearer; RPC SECURITY DEFINER search_path cố định, chỉ service_role execute. Không dùng publishable key thay backend secret.

Migration 001 tạo năm bảng Parser, 002 parser_operation atomic accept/claim/retry/finish/outbox/revision/deletion và quyền execute. Chưa áp dụng cloud. Probe cuối: năm bảng parser_* MISSING, RPC health HTTP404/PGRST202. 48 tests local Parser đạt; hai migration PostgreSQL/PLpgSQL syntax đạt. Docker daemon chưa chạy, chưa kiểm chứng RPC transaction/locking hoặc E2E cloud. Setup hiện tại: [Supabase Parser](../../services/4.document_parser-service/docs/supabase-setup.md). Cần review/ap dụng 001+002 trước runtime, không tiếp tục yêu cầu sửa DSN. Scope CV/JD/confirmation/Gateway còn mở như ghi chú trên.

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

## Parser latency runtime update — 2026-10-12

Tối ưu dispatch qua kênh aio-pika confirmed đang mở, Gemini3 sampling/minimal, model gemini-3.5-flash-lite, worker Windows threads/concurrency1/heartbeat30, catalog metadata snapshot30s và warmup trước readiness. Không cache CV hoặc JSON, giữ schema/evidence/ownership/outbox. Ba lượt core backend upload→JSON với DOCX giả lập đạt12,859s/10,578s/9,687s; không phải HTTP/JWT/UI E2E hoặc p95/10 phiên.111 tests PASS. Xem doc/parser-under-15s.md; cập nhật này thay ghi chú model3.1/solo/no-catalog-cache cũ trong runtime.

## Latency follow-up 2026-10-12 (UI measured 18s/22s)

UI SLO <15s remains unverified. Skills fallback cache TTL changed from 30s to 300s; metadata may be up to five minutes old. Missing RPC005 still triggers 14-page cold scans. Frontend checks Workflow separately every 5s while continuing document polling, and exposes upload/create/wait durations. 111 pytest and 8 mocked browser E2E passed, build passed. Synthetic backend-only runs: short DOCX 9.547/9.375/8.906s; expanded DOCX 12.610/10.844/10.829s. These exclude JWT/Gateway/browser. Local clock is about 14.35s ahead of Supabase HTTP Date, so JOB_AGE is not queue latency. See doc/parser-latency-followup.md; no cloud SQL migration was applied. Do not claim a guaranteed UI <15s from these samples.

## Matching model decision — 2026-10-12
Người dùng xác nhận intfloat/multilingual-e5-small + Sentence Transformers/PyTorch CPU + Docker Linux amd64; cùng artifact/image cho local và EC2. Thiết kế và kế hoạch architecture/e5-matching-design.md. Service5 matching/gap/evidence; service6 gợi ý dựa trên sự thật và người dùng duyệt. Existing skill/career matcher cần mở rộng requirements/JD revisions/evidence; chỉ đổi model name chưa đủ. Chưa code/benchmark; không chốt threshold/EC2/SLO matching và không coi cosine là phần trăm đáp ứng.

## Service 5 — triển khai baseline ngày 2026-10-14

Người dùng xác nhận hoàn thiện hai chế độ: CV–JD và CV đối chiếu nghề đã xác nhận;
E5-small CPU, Supabase/RabbitMQ, revision/owner/evidence, retry/idempotency/outbox,
Docker và kiểm thử thật. Service6/frontend ngoài phạm vi; Service2/4 sửa nối hợp đồng.
Runtime mặc định app.main alias app.jd_main, shared cvision-runtime được đóng gói.
Một inference slot/process; artifact pin revision/SHA-256, runtime offline. Catalog
version đã duyệt giữ sourceKind/sourceUri/ngày thu thập; không tự seed cloud.
Workflow có POST /internal/workflows/matches, mode suy ra từ JD/reference, owner-bound
requestId. Parser upload nhận documentType=jd; người dùng tạo/confirm revision trước match.

Kiểm chứng: Matcher36 unit/API PASS; Parser111 PASS; Workflow33 PASS/3 SKIPPED.
PostgreSQL16/PostgREST12/RabbitMQ3 và E5 CPU thật: cả hai mode, replay/owner/claim race,
lease sai, revision superseded, tombstone và Matcher cleanup PASS. Fixtures giả lập;
không phải cloud upload/Gateway/Java end-to-end. API fixture local18005 ready200,
anonymous401/signed synthetic-token result200; không routing người dùng thật tới fixture.
Cloud preflight: matcher_jd_health404/PGRST202; workflow_jd_inputs/matcher_jd_runs404;
cvs chưa đọc được document_type. Chưa áp migration cloud hoặc claim hệ thống cloud hoàn chỉnh.
Score evidence-v1.1 là baseline, threshold.82 chưa hiệu chỉnh; điều kiện phức tạp vẫn
partial nếu thiếu xác minh. Chưa p95/10 phiên/EC2. Runbook: services/5.matching_gap-analysis/README.md.

## Service 5 — kiểm chứng cloud cuối ngày 2026-10-14

Cập nhật này thay trạng thái cloud thiếu migration ở ghi chú triển khai cùng ngày.
Người dùng đã áp gói SQL thành công. Service5:8005 ready200; Workflow đã restart và
bổ sung binding matching.completed/matching.failed bên cạnh legacy career.matched/
match.failed. Hai chế độ đã qua JWT/JWKS Supabase thật, Workflow API/replay, Supabase
inputs/outbox, E5 CPU, RabbitMQ confirm và Java history MATCH_SUCCESS/GAP_SUCCESS tới
COMPLETED, retry_count0; owner khác404/anonymous401. Structured extraction là fixture
đã xác nhận, DOCX/S3 và Auth accounts synthetic; không Gemini/CV thật/frontend.
Mẫu specific_jd12.071s/career_reference2.563s không phải p95/SLO. Cleanup test cloud
PASS; catalog production vẫn cần dữ liệu thật đã duyệt. Local burst10 job tiny warm
1.491s, không thay benchmark 10 phiên upload. Matcher36 unit/API PASS, Parser111 PASS,
Workflow33 PASS/3 SKIPPED. Xem services/5.matching_gap-analysis/docs/runtime-verification.md.

## Service 5 — Docker đã kiểm chứng ngày 2026-10-14

Sau khi người dùng giải phóng C, build/run Linux amd64 PASS với E5 offline,
Python3.12.15/PyTorch2.14.0+cpu, user matcher, RAM2GB/CPU2. Container8006 ready200,
anonymous401 và Docker healthy. Dừng host Matcher trong test để chỉ container xử lý:
specific_jd8.250s/career_reference6.682s, Workflow COMPLETED, JWT/owner/replay và
outbox confirmed PASS. Synthetic confirmed extraction, không Gemini/CV thật/frontend
hoặc p95. Cleanup cloud PASS, container thử dừng/xóa; host8005 khôi phục ready200.
Evidence .local/matcher/docker-cloud-verification.json; image giữ để chạy Compose.

## Docker toàn stack — scope ngày2026-10-14

Người dùng yêu cầu một Docker Compose chạy mọi service. Đóng gói runtime hiện có:
frontend Nginx, Gateway, User, Workflow, Parser API/worker, Matcher và Redis local.
Service6 chưa có code, không dựng placeholder hoặc tự triển khai Advisor trong nhiệm
vụ đóng gói. Supabase/RabbitMQ/S3/Gemini vẫn cloud theo .env hiện có; không SQL tự động.
Gateway nhận upstream host từ cấu hình để dùng Docker DNS; localhost vẫn mặc định
ngoài Docker. HTTP demo chỉ publish web127.0.0.1:8080, origin/cookie đi cùng frontend;
User NODE_ENV development/Secure false trong Compose local. Env Docker sinh ở
.local/docker/env, không sửa/commit .env gốc. Runbook DOCKER_README.md.

Kiểm chứng Docker chung: build và launcher PASS,8 container healthy (worker có
ping đúng hostname). Web/health200, no token/cookie401, bad origin403. Auth account
synthetic: login/HttpOnly cookie/session/logout/JWT routing Parser+Workflow PASS,
account cleanup PASS. Gateway4 tests, Parser111 trong Linux PASS với URL Auth giả.
Không Gemini/upload hoặc Advisor E2E. Stack test đã dừng, image/Redis volume giữ;
local runtime trước đó tiếp tục. Evidence .local/docker/verification.json.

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

Người dùng xác nhận mục tiêu CV/JD ≤5s, hiển thị ít mục chính khi matching. Schema LLM compact theo vai trò và adapter giữ public JSON/evidence; frontend thu gọn form, nguồn mở khi cần, JD hiện3 yêu cầu và kết quả hiện5 trước khi xem thêm. Giữ toàn dữ liệu cho revision/matching/score. Bốn DOCX synthetic text+Gemini đạt1,609–2,609s; pipeline Docker/cloud upload→JSON CV21,156s/JD8,625s nên target toàn luồng5s CHƯA ĐẠT. Không coi component/mock là E2E.115 Parser tests/build đạt,8 browser cases ghi ok; launcher Windows cần ngắt sau tests. Container local frontend/parser/worker đã cập nhật và healthy. Báo cáo: doc/parser-five-seconds-and-compact-matching.md.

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

Đã triển khai Advisor GitHub App OAuth/PKCE, token Fernet8h, SQL002 jobs/lease,
worker riêng cùngimage, thu thập RAM-only JS/TS/Python/Java tại SHA cố định,
preview enum/role/CV exactJSON+hash, consent rồi Gemini, nguồn chat riêng và
xóa/ngắt có fencing/cleanup derivedchat. Frontend GitHub & CV dùng semantic
Stitch tokens, trạng thái App thiếu, partial/retry, duyệt lại khi sửa lựa chọn.
Không gửi code/diff/repo/path/credentials cho Gemini; không sửa CV/Matcher/PDF.
Review độc lập tuần tự kết luận APPROVED, nhật ký trong github-cv-evidence-design.md.
22 Python PASS gồm PostgreSQL16 SQL001+002 và HTTP outbound mock;6 Gateway,
15 frontendunit,14 browser (5GitHub+9chat) vàbuild PASS. Docker Python3.12:
20PASS/2SKIP integration; localDB integration đã chạy riêng. Đã cập nhật
Advisor/worker/Gateway/frontend,10service healthy; worker đang disabled vì
chưaApp. Người dùng yêu cầu chuẩn bị code/hướng dẫn tạo App, không gửi secret.
Chưa ápSQL002 lên cloud/chưaGitHubApp thật, chưapublic/privateE2E/humanquality/
benchmark10users. Runbook services/6.advisor_chatbot-service/docs/github-setup.md;
báo cáo doc/github-cv-implementation.md. Phần này thay trạng thái chưacode
của thiết kế trước, không coi heartbeat là integration readiness.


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

## Parser latency implementation — 2026-10-19

Người dùng duyệt kế hoạch parser-five-second-plan.md: p80≤5s cho CV ngắn ít tải,
không thêm dịch vụ trả phí, lượt chậm tiếp tục cùng job. Đã thêm capability TTL30s
(không cache quyền), raw bytes RAM volume API/worker TTL120s/quota64MB/hash/owner,
deletion fencing, fork-safe clients, consumer supervisor và UX sau5s. Không cache
JSON AI hoặc bỏ claim/finish/outbox.153 Parser/15 frontend/14 browser PASS.
Docker Parser/worker/frontend đã rollout healthy, /ready200; giữ STORAGE_PROVIDER=s3
trong Docker env vì cloud chưa áp migration009. Hai synthetic DOCX cloud smoke
9.733/9.137s; worker2.349/2.242s, download0.005/0.003s. Chưa đạt5s và chưa browser
E2E/p80/20lượt; một startup timeout47.997s cũng được ghi nhận. Không so trực tiếp
với CV21.1s khác đầu vào. Migration009/Supabase rollout và tối ưu tiếp còn mở.
Báo cáo: doc/parser-five-second-implementation.md.

## Parser Supabase rollout — 2026-10-19

Người dùng xác nhận đã áp009; agent probe capability RPC và private bucket PASS.
Đã đổi STORAGE_PROVIDER=supabase trong .env Parser và Docker env, giữ S3 credentials
cho lịch sử; recreate API/worker healthy, runtime SupabaseStorageClient xác nhận.
Synthetic CV DOCX7.945s/JD DOCX4.922s, JSON có dẫn chứng/cleanup PASS; chưa browser
hoặc benchmark p80. Cập nhật này thay trạng thái migration009 bị chặn/S3 runtime.

## Mục tiêu performance GitHub/CV — 2026-10-21

Mục tiêu trải nghiệm là các thao tác chuyển bước phản hồi trong vòng 1 giây. Worker GitHub hiện chạy song song tối đa 6 request đọc commit/PR/blob; ngân sách API vẫn được khóa khi dùng đồng thời. GitHub worker lấy việc mỗi 500 ms; CV Builder worker dùng 500 ms sau khi xử lý việc và 1 giây khi hàng đợi rỗng. Giao diện làm mới trạng thái job mỗi 750 ms và bỏ refresh tổng hợp dư thừa sau khi tạo draft/đọc repo xong. Benchmark giả lập (94 request, mỗi request chờ 20 ms, đọc 50 tệp) mất 448 ms; đây không phải phép đo GitHub thật. Render PDF tổng hợp 8 mục có median 13.34 ms sau lượt đầu. Chưa đo p95 trên GitHub/cloud; full collection, Gemini, DB, tải PDF vẫn phụ thuộc mạng và chưa có cam kết end-to-end dưới 1 giây.

## Performance implementation update (2026-10-21)

GitHub repository listing now pages five repos at a time using an opaque cursor. The first page loads before background prefetch of one following page; a visible ?Xem th?m repo? action reveals each prefetched page and starts the next prefetch. The list endpoint no longer calls `/user` plus a full repository scan twice; create-job permission verification reuses the repository map returned by its verification call. No permission decisions or repository pages are cached, so disconnect/relink and GitHub revocation are not hidden behind a cache TTL.

PDF download now uses one `cv_builder_pdf_metadata` RPC for owner/job/draft/approval/source validation, one live Advisor/GitHub evidence check, private storage download through Builder, then a version/source/owner recheck after IO. Migration `services/7.cv-builder-service/migrations/202610210001_pdf_fast_path.sql` is a rollout prerequisite and has not been applied to cloud. Advisor and Builder poll compact owner-bound job-status RPCs instead of returning full evidence/drafts every 750 ms; the full result is read once after completion. Advisor and Builder log route-template and stage durations without user IDs or document/provider content; `scripts/cv_performance_report.py` summarizes p50/p95. Live repo p50/p95 still require actual GitHub/Gemini/storage traffic after rollout; no end-to-end 30s guarantee is claimed.


## SLO audit: GitHub → completed PDF under 30 seconds (2026-10-21)

The target is machine processing p95 <=30s from accepted GitHub collection request through PDF response, excluding user idle/edit/consent time. Audit found no timing records in the last 24h of current Docker logs, so the target is unverified. Current configured ceilings permit GitHub collection 110s, Gemini 35s, source checks 20s, and storage 15s; GitHub repositories are processed sequentially and permission verification can rescan installations before/after collection. The earlier 448ms GitHub benchmark is synthetic; prior DevTools captures showed approve 3.91s, export 3.57s, PDF download 7.98s but are not a unified or statistically meaningful baseline. Bootstrap cache stores presentation data for 15s and is not an authorization/evidence cache. See `doc/github-cv-builder-performance-audit-2026-10-21.md` for stage breakdown, proposed measurement definition, and rollout/benchmark prerequisites. Do not claim p95 <=30s until at least 30 successful real-repo samples include one- and three-repo runs and correlate API/worker timings.


## SLO performance implementation (2026-10-21)

The accepted machine-processing target is p95 <=30s from accepted GitHub collection through PDF response, excluding user idle/edit/consent time. GitHub now checks installation membership once at collection creation, pins selected repo heads concurrently, collects selected repos concurrently (up to 3), and limits each repo to 2 concurrent API calls (6 total); the shared GitHub client caps collection at 22s, 4s per request, and 360 calls. Immediately before evidence persistence it checks selected immutable repository IDs directly; there is no cross-request permission cache. Builder evidence reads account status and compact evidence in parallel, then checks access to selected repos, avoiding the prior full job read. Builder edit/preview/approve/export use the owner-bound DB source fence; generation and PDF download retain live source checks. PDF worker checks source before render and once after upload, removing one duplicate call. Sources/Gemini/storage timeouts are 5/12/6 seconds; service DB HTTP timeout is 5 seconds. These are fail-fast ceilings, not guarantees that an external provider returns successfully within the SLO.

Queue-age SQL RPCs were added in Advisor 202610210003_queue_age.sql and Builder 202610210002_queue_age.sql; include both with existing required migrations before rollout. Advisor/Builder API and worker stage logs carry the GitHub collection UUID as workflow_id; frontend propagates X-CV-Workflow-ID. scripts/cv_performance_report.py reports route/stage p50/p95 and successful workflow wall-clock p50/p95 from merged overlapping spans. Live p95 remains unverified until deployment and at least 30 successful real GitHub/Gemini/storage runs. Unit/build validation passed; local PostgreSQL integration cases were skipped when dedicated test DSNs were unavailable. No deployment or cloud migrations were performed.

## PDF and permanent CV/GitHub deletion (2026-10-21)

PDF preview/download must verify owner, completed export, current approval/version, and current GitHub evidence before storage read, then recheck the same metadata after IO. If the compact `cv_builder_pdf_metadata` RPC is not deployed, the API can use owner-scoped job/draft reads and `cv_builder_check_source` with the same before/after fence. Private storage errors must be logged without logging object keys or document data. Deleting a saved CV tombstones it while PDF cleanup is pending, then physically removes the draft row after the last object is deleted; GitHub job deletion removes the job row and source-purges derived CVs/chat context. Keep explicit confirmation in the UI and invalidate personal bootstrap caches after successful mutations.

## GitHub history deletion and evidence grouping (2026-10-21)

Both GitHub & CV and Create CV & PDF use the authenticated Builder `DELETE /cv-builder/github-jobs` endpoint to delete one or many selected collection jobs, or every saved job. The Advisor RPC validates ownership and the full selected ID set, locks the account, deletes jobs atomically, and existing database triggers purge dependent Builder drafts/PDF cleanup records and Advisor chat context. Builder invalidates the owner's bootstrap cache only after RPC success. Apply Advisor migration `202610210004_github_bulk_delete.sql`; the combined migration preparation script includes it. This operation does not unlink GitHub; the separate unlink-and-purge action remains available.

The CV evidence review groups findings by repository and commit, displays the repository name and abbreviated SHA once, and shows a filename instead of repeating its full path. Redundant explanatory copy is removed. Coverage uses the existing semantic green/red/amber/neutral theme tokens; the labels retain distinct text for color-independent meaning. File path remains available on hover. These changes affect presentation only; evidence selection and LLM payload semantics are unchanged.

## Workspace UI simplification and account controls (2026-10-30)

The authenticated workspace keeps the CV/parser workflow as the primary surface and removes decorative hero, progress rail, demo-reset, duplicate account identity, and redundant merge comparison cards. The sidebar can collapse on desktop; the logo uses a light semantic surface in dark mode so its wordmark remains readable. Account settings support password change and a validated, resized PNG/JPEG avatar stored in the owner profile. History deletion is owner-bound and tombstones the CV/JD record before removing its source object; deleted documents no longer appear in history.

## Compact command rail decision (2026-10-30)

Decision: remove the sidebar collapse control from the logo area and place a hamburger control beside the account actions at the bottom. In collapsed mode, show only the small left-side binocular mark, avatar, hamburger icon, and logout icon; in expanded mode, show the labels and keep logout as a separate full-width action. This follows a compact command-rail direction: the logo is the visual anchor, navigation is the work surface, and account/session controls stay at the edge of the rail. Mobile keeps its separate close-menu behavior. Alternatives rejected: keeping the control beside the logo (crowded and visually detached) and hiding logout inside an undiscoverable account menu (slower for a frequent session action).

## CVision brand variants (2026-10-30)

Use three explicit brand assets: the existing light wordmark for light surfaces, a transparent dark-mode wordmark with light text and cyan accent, and a standalone binocular/CV mark for the collapsed rail. The mark is not a crop of the wordmark, so the collapsed sidebar remains crisp and recognizable at small sizes. Theme switching is CSS-controlled and does not change the authenticated workflow.

## CVision studio visual system (2026-10-30)

The authenticated screens share the approved CVision light direction: a pale blue canvas, white rounded cards, blue gradient actions, a light sidebar with the account anchored at the bottom, and contextual hero decoration. Parser, matching, GitHub, history, account, advisor, and CV builder use the same semantic spacing, border, shadow, stepper, and button treatment. Dark mode keeps the same hierarchy with separate dark semantic surfaces and readable brand variants; visual decoration never represents processing or backend state.


## Dự án nổi bật từ repo — 2026-10-21

## RAG tri thức nghề nghiệp — phạm vi nghiên cứu ngày 2026-12-04

Repo đã tích hợp Gemini cho Parser/Advisor và multilingual-E5 cục bộ cho Matcher;
đây là inference bằng model có sẵn, không phải tự huấn luyện LLM. Độ rộng hệ thống
đã đáng kể; khoảng trống khóa luận là dữ liệu có quyền sử dụng và đánh giá độc lập.
Hướng nghiên cứu được chọn là so sánh Advisor Gemini hiện tại với RAG trên corpus
nghề nghiệp/tin tuyển dụng offline đã duyệt, đo retrieval, grounding, chất lượng
tư vấn song ngữ và độ trễ. RAG không cập nhật trọng số model; fine-tune chỉ cân
nhắc nếu có dữ liệu hợp lệ và đủ điều kiện đánh giá.

Không crawl CV người thật tùy tiện. CV chỉ dùng nếu license hoặc consent cho phép
riêng nghiên cứu; nếu chưa có thì dùng mẫu synthetic có người rà soát. JD cụ thể
vẫn là nguồn yêu cầu chính, RAG không thêm tiêu chí hay thay score Matcher. Hiện
có prototype offline xác thực JSONL, snapshot hash, lexical retrieval và Recall@k/MRR.
Đường RAG đã nối với Advisor/UI citations nhưng mặc định tắt bằng
`ADVISOR_RAG_ENABLED=false`; chỉ general/CV/career_reference, không dùng cho JD
cụ thể, bằng chứng CV hay GitHub. O*NET 31.0 CC BY 4.0 được tải cục bộ; ứng viên
nháp hiện ánh xạ 4 nhãn frontend sang 2 nghề Job Zone 1–3, chưa được duyệt và chưa
đánh giá. Dữ liệu là tiếng Anh/thị trường Hoa Kỳ, không phải chuẩn tuyển dụng Việt
Nam; không fine-tune hoặc thu thập CV thật. Chi tiết và nguồn tham khảo:
[career-knowledge-rag-design.md](../../architecture/career-knowledge-rag-design.md).

Trạng thái 2026-12-06: ghi chú này chỉ có ở bản local trước khi đồng bộ GitHub; prototype,
cờ `ADVISOR_RAG_ENABLED`, thư mục `research/` và `architecture/career-knowledge-rag-design.md`
không có trong repo local lẫn `origin/main`. Coi là hướng đã cân nhắc, chưa phải code hiện có.

## Benchmark Matcher có người gán nhãn — 2026-12-06

Người dùng chọn đào sâu thay vì mở rộng tính năng: bước 1 xây benchmark CV–JD có hai
người gán nhãn độc lập, bước 2 fine-tune multilingual-E5-small và so sánh trên cùng
tập test. Không tự train LLM/agent. Matcher v3 quyết định `met` bằng luật; E5 chỉ truy
xuất đoạn liên quan, nên đo riêng phân loại (macro-F1, κ, tỷ lệ met sai, evidence hit) và
truy xuất dòng dẫn chứng (Recall@1/3, MRR); bootstrap theo CV, so cặp với
`matcher-v3@e5-base`. Gold có `basis` explicit/implied để báo cáo hai góc nhìn lenient/strict.
Đơn vị dẫn chứng là dòng CV `<sourceId>#L<n>`. Chia dev/test theo family; nhãn LLM không
làm gold; `anonymized-real` cần `--allow-real` và không vào Git. Script nằm ở
`services/5.matching_gap-analysis/scripts/bench/` cạnh `evaluate_matching.py` vì gọi lõi
runtime; bộ 16+10 ca cũ giữ làm regression. Chưa có dữ liệu dev/test, chưa có người gán
nhãn thứ hai, chưa chạy với E5 thật. Kế hoạch và hướng dẫn:
`services/5.matching_gap-analysis/docs/benchmark-plan.md`, `benchmark-labeling-guideline.md`.

Cập nhật cùng ngày: thêm hệ truy xuất `hybrid@<encoder>` (BM25 + E5, RRF k=60) chỉ để so sánh
offline, cờ `--rules-only` (matcher không E5, `met` giống runtime) và `robustness.py` (thử độ
bền không cần nhãn: đảo dòng, dòng nhiễu, bỏ dấu, phủ định dòng dẫn chứng). Lượt đầu trên 30 CV:
bất biến/phủ định đạt, riêng bỏ dấu đổi 5–7% item vì `denied()` không nhận phủ định tiếng Việt
không dấu. Chưa sửa runtime vì đổi kết quả chấm, cần phiên bản rubric mới và người dùng đồng ý.

Người dùng xác nhận chỉ có một người gán nhãn (2026-12-06). Quy trình đổi sang một người +
test–retest: A1 gán toàn bộ, sau ≥7 ngày A1R gán lại 20 item cố định (`annotate.py --sample`),
`agreement.py --primary A1` tính κ nội bộ, item lệch tự phân xử ADJ có ghi chú. Gold ghi
`protocol: single-annotator-retest`; luận văn phải nêu đây là bằng chứng yếu hơn κ hai người.
Claude không gán nhãn gold thay người dùng (tác giả case, và LLM là hệ được so sánh).

Người dùng yêu cầu Claude gán pilot thay (2026-12-06). Đã gán dưới tên `CLAUDE`
(`annotations/dev.CLAUDE.jsonl`), gold `dev.silver.gold.json` có `protocol: llm-silver`
(`agreement.py --silver`); `evaluate.py` in cảnh báo silver trên báo cáo. Không ghi là A1, không
báo cáo như nhãn người. Silver chỉ để chạy thử quy trình và định hướng sửa luật; kết quả chính
thức vẫn cần người gán. Lượt đầu (`--rules-only`): v3 P(met) 0.80 nhưng R(met) 0.13; yếu ở
degree/soft/single/OR; keyword macro-F1 0.41 > v3 0.34.

Ứng viên rubric `condition-evidence-v3.1` (2026-12-06, người dùng đồng ý): module riêng
`requirement_verifier_v31.py`/`jd_matcher_v31.py`; runtime vẫn v3, `JdMatcher` chỉ thêm thuộc tính
lớp để lớp con thay luật. Gán silver đợt 2 trước khi viết luật, sửa luật chỉ theo pilot. Đợt 2 giữ
riêng (rules-only, silver): macro-F1 v3 0.354 → v3.1 0.630, R(met) 0.16 → 0.65, met sai 0%; thử
độ bền 0%. Chưa rollout: cần nhãn người, E5 thật, test chưa nhìn, cập nhật danh sách scoreVersion
frontend và import `app/jd_main.py`. Chi tiết `docs/benchmark-plan.md`.

E5 thật (2026-12-06): môi trường đánh giá `C:\cvision-bench` (venv Python 3.11 + model pin, ngoài
OneDrive, không trong repo). v3.1 khóa ngưỡng related 0.87 (chọn trên pilot); runtime v3 giữ 0.82.
Đợt 2 silver: v3@e5 0.339 → v3.1@e5 0.675 macro-F1, met sai 0%. Hybrid BM25+E5 kém E5 thuần
(R@1 0.678 vs 0.800) nên không tích hợp. Cosine E5 nhạy với dấu (7.3% đổi partial/not_evidenced).
Script bench phải chạy được trên Python 3.11 (không dùng f-string lồng cùng loại nháy).

Giải thích kết quả (2026-12-06, người dùng đồng ý): `RequirementResult` thêm trường tùy chọn
`gap/gapDetail/basis/basisDetail` (chỉ v3.1 điền; v3 runtime trả null), hợp đồng ở
`services/5.matching_gap-analysis/architecture/05-matcher-gap-contract.md`. Frontend
`MatchingResults` sắp yêu cầu bắt buộc chưa đạt lên đầu, hiện "Còn thiếu/Chưa đủ số năm/…" và
"Suy ra từ CV", thêm `condition-evidence-v3.1` vào danh sách scoreVersion; Advisor đưa các trường
này vào ngữ cảnh match. Qualifier tiếng Việt so theo cụm ("triển khai"), không theo âm tiết.
Kiểm chứng: Matcher 102, Advisor 48/2 skip, frontend 23 unit + build, e2e matching 9/10; test
390px "Chế độ tối" hỏng sẵn trên code gốc (nút không hiện ở mobile), không do thay đổi này.

Nối Matcher → Advisor (2026-12-06): mỗi yêu cầu chưa `met` có nút "Hỏi Tư vấn AI cách bổ sung".
`CvWorkspacePage.askAdvisor` tạo phiên chat `context {kind:'matching', taskId}` (tiêu đề "Bổ sung: …"),
chuyển sang tab Tư vấn AI và điền sẵn câu hỏi do `advisorQuestion()` soạn (yêu cầu + mức/khoảng trống,
chỉ dựa trên kinh nghiệm thật). Người dùng tự bấm gửi; không gửi tự động. `LiveChatPanel` nhận
`initialQuestion`, key gắn `chatId` để mount lại đúng phiên. Khung điểm ưu tiên dòng tóm tắt
"X/Y yêu cầu có bằng chứng đáp ứng · Z yêu cầu bắt buộc còn thiếu"; vòng điểm thu từ 138px xuống 104px.
E2E chạy trên `vite preview` nên phải `npm run build` trước khi chạy Playwright. Spec
`advisor.spec.ts` (nút "Tư vấn AI") hỏng sẵn trên code gốc, không do thay đổi này.
Sửa 2 lỗi e2e có sẵn (2026-12-07): (1) `workspace-refresh.css` ẩn hẳn nút giao diện ở ≤550px nên mobile
không đổi được sáng/tối; nay hiện dạng chỉ icon (nhãn truy cập giữ "Chế độ tối"). (2) `advisor.spec.ts`
cập nhật theo điều hướng hiện tại: nav "Lịch sử tư vấn AI" → tab "Tư vấn AI". E2E matching + advisor: 20/20.

Dẫn chứng không liên quan (2026-12-07, người dùng đồng ý mục 1, 2, 5): runtime rubric
`condition-evidence-v3.0.1` loại dòng liên hệ/định danh khỏi truy xuất và xác minh
(`app/services/passage_filter.py`, dùng thêm `name`/`contact` của Parser nếu có), thêm
`evidenceKind` verified/related; frontend gọi đoạn `related` là "Đoạn có thể liên quan (chưa xác
minh)" và bỏ glyph icon font khi hiển thị. Partial vẫn nghĩa "liên quan nhưng chưa đủ" theo thiết kế
nhãn. Ngưỡng tương đối (z-score/margin) để sau khi có nhãn người. Docker: Matcher dựng bằng
Dockerfile chỉ chép `app/` lên image đang chạy (giữ model, không chép model vào OneDrive), image cũ
tag `cvision-matcher:pre-v3.0.1` để quay lại. Kiểm chứng: Matcher 126 PASS, frontend 23 unit/build,
e2e matching+advisor+history 22/22; các spec github/parser/repo-preparation/ui-review/
workspace-design hỏng 17/20 cả trên code gốc (lỗi có sẵn, chưa sửa).

Ngưỡng tương đối (2026-12-07, người dùng yêu cầu Claude gán nhãn): đợt 3 "ca khó" 12 CV/72 item silver
(`build_batch3.py`, nhãn viết trước khi chạy hệ thống), hiệu chỉnh trên pilot+đợt 2 bằng
`calibrate_relative.py`. Runtime `condition-evidence-v3.0.2`: bỏ tiêu đề mục, margin 0.02
(`JD_RELATED_MARGIN`); đợt 3 macro-F1 0.242 → 0.386, điểm không đổi. Đánh đổi: bỏ dấu đổi
partial↔not_evidenced 18.2%. Luật tiêu đề xuất phát từ lỗi đợt 3 (đã ghi rõ). Docker Matcher đã
cập nhật; image `cvision-matcher:pre-v3.0.1` để quay lại. Vẫn là nhãn silver, cần người gán xác nhận.

## Lọc tiêu chí nghề ESCO — 2026-12-07

Người dùng yêu cầu lọc yêu cầu không phù hợp thực tế nghề. Bảng nguồn giữ nguyên; quy tắc có lý do
trong `services/5.matching_gap-analysis/catalog/career_curation.json` (`it-vn-curation-2026-12-07`),
áp dụng khi `sync_career_catalog.py` dựng snapshot (`--dry-run --report` chỉ đọc). 83 nghề chia 12 nhóm;
công nghệ ngoài nhóm bị loại, cùng RDF/SPARQL (trừ knowledge engineer), nghiên cứu học thuật (trừ
computer scientist/ICT research consultant), quản lý nhân sự (trừ nghề quản lý), miền ngoài ICT và mục
riêng từng nghề (vd. technical drawings cho software developer, Joomla cho web developer). Dry-run:
5322 → 3772 liên kết (loại 1550, 90 ESSENTIAL), 73 nghề sẽ có version mới. Báo cáo
`services/5.matching_gap-analysis/docs/career-curation-report.md`. Đo E5 trên 12 CV synthetic: điểm vẫn
gần 0 vì nhãn ESCO trừu tượng hiếm khi qua luật xác minh; lọc giảm nhiễu/mandatory gaps, không sửa
được giới hạn đó. Người dùng xác nhận Admin active duy nhất là tài khoản của họ; đã publish 73
version mới (v2) qua RPC audit, catalog phục vụ 83 nghề/3772 yêu cầu, dry-run lại không còn thay đổi.

## Nhãn tiêu chí nghề cụ thể + v3.0.3 — 2026-12-07

Người dùng yêu cầu thay nhãn ESCO trừu tượng bằng nhãn hợp lý hơn. Bộ xác minh chỉ cho met khi mọi từ
của nhãn là kỹ năng khai báo, nên nhãn mới là danh sách từ khóa CV nối "or" (không "and", không từ đổi
loại/bắt buộc), `services/5.matching_gap-analysis/catalog/career_labels.json`; 485 nhãn, 2971/3772 tiêu chí,
336 kỹ năng mềm giữ nguyên. Phát hiện từ khóa lồng ("CSS" trong "LESS CSS") gây met sai → runtime
`condition-evidence-v3.0.3` khớp tên dài nhất; benchmark JD đợt 1–3 không đổi; v3.1 giữ quy tắc cũ.
Đo 20 CV synthetic: software developer trung vị 1.8 → 9.6, met 0.9 → 5.7. Docker Matcher rebuild
(`cvision-matcher:pre-v3.0.3` để quay lại), frontend nhận v3.0.3; đã publish 83 nghề (v2/v3). Matcher cloud
nếu còn v3.0.2 sẽ gặp met sai do từ khóa lồng — cần deploy v3.0.3 trước khi dùng catalog mới ở cloud.

## Bỏ/thay yêu cầu bắt buộc mơ hồ — 2026-12-07

Người dùng yêu cầu xóa hoặc thay required mơ hồ. Quy tắc `vague-soft-skill` (curation
`it-vn-curation-2026-12-07b`) loại 109 kỹ năng mềm/chính sách/chiến lược không kiểm chứng được từ CV (cả
ESSENTIAL lẫn OPTIONAL của cùng kỹ năng); 132 kỹ năng khác được gắn từ khóa (labels `…-07b`: nghiên cứu,
xuất bản, ngoại ngữ, audit, chất lượng, pháp lý, green IT, nội dung web, blockchain…). Không còn ESSENTIAL
nào giữ nhãn ESCO mơ hồ; 95 kỹ năng OPTIONAL (142 liên kết) vẫn giữ nhãn ESCO. Catalog 3425 liên kết,
3283 có nhãn cụ thể; đã publish 83 nghề, dry-run không còn khác biệt. Không đổi code Matcher.
Tiếp theo (curation/labels `…-07c`): 95 kỹ năng OPTIONAL còn lại — 48 bỏ (mềm/không đúng nghề), 47 gắn từ
khóa. Catalog 3352 liên kết, 100% có nhãn cụ thể; đã publish 83 nghề, dry-run không còn khác biệt.

## Xem trước CV 2 cột ở bước 2 và 3 — 2026-12-07

Người dùng yêu cầu chia màn hình 2 cột để xem chữ sẽ hiện trong CV theo thời gian thực ở bước xác nhận
bằng chứng; đã chọn PDF thật từ server, 50/50 cột phải dính, luôn hiện có nút ẩn, áp dụng cả bước 3.
`CvLivePreview` gọi `POST /cv-builder/drafts/{id}/pdf-preview` (không đổi backend, không lưu nội dung)
với debounce 900 ms, giữ trang cũ tới khi bản mới xong, chỉ gọi khi đã có họ tên + vị trí mục tiêu.
Bước 2 ghi chú nội dung chưa qua Gemini. `CvAppearance` bỏ nút "Xem trước thiết kế". ≤1100px xếp 1 cột,
preview nằm dưới. E2E mới `e2e/cv-builder-preview.spec.ts` 4/4. `cv-builder.spec.ts` (hỏng sẵn vì nav
"Tạo CV & PDF" không còn) đã viết lại theo wizard 3 bước: nav "GitHub, CV & Tạo PDF", "Mô tả dự án",
"Lưu thông tin" → bước 3, đồng ý Gemini tự hiện sau khi lưu, "Lưu và tạo PDF A4" (duyệt + xuất); 4/4.
