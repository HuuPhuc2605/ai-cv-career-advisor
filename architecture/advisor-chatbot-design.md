# Thiết kế Advisor Chatbot — bản đầu

Ngày chốt: 2026-10-17. Người dùng đã xác nhận phạm vi, phương án, kiến trúc,
luồng hội thoại, kiểm soát lỗi và chiến lược kiểm thử trong phiên brainstorming.
Trạng thái: thiết kế đã duyệt, chưa triển khai hoặc kiểm chứng runtime.

## 1. Mục tiêu và phạm vi

- Phục vụ sinh viên IT, intern/fresher: tư vấn nghề nghiệp, hướng học, giải thích
  matching/gap và gợi ý cách diễn đạt CV để người dùng tự sao chép.
- Bắt buộc đăng nhập; lưu nhiều cuộc hội thoại, mở lại và xóa được.
- Cho chat chung khi chưa có CV; cá nhân hóa bằng CV đã xác nhận hoặc kết quả
  matching do người dùng chọn. Không yêu cầu chạy matching để chat theo CV.
- Hỗ trợ tiếng Việt/Anh và ngữ cảnh CV/JD khác ngôn ngữ.
- Chưa áp dụng sửa CV, duyệt đề xuất, tạo phiên bản CV mới hay xuất PDF.
- Chưa tìm web hoặc đọc GitHub. GitHub là hướng mở rộng sau, chỉ đọc repo được
  người dùng cho phép để tìm bằng chứng kỹ năng.

Quy tắc CV bắt buộc trong luồng phân tích không áp dụng cho chat tư vấn chung.
Các phần duyệt sửa/phiên bản/PDF trong thiết kế tổng thể trước đây được hoãn
khỏi bản đầu Advisor, không coi là chức năng đã triển khai.

## 2. Giả định và ràng buộc đã duyệt

- Demo tối đa 10 người dùng đồng thời; nhóm tự vận hành, chưa yêu cầu 24/7.
- Mục tiêu phản hồi đầy đủ trong 20 giây cho toàn lượt qua Gateway. Đây là mục
  tiêu cần đo, không phải SLA hoặc kết quả benchmark; tách khỏi SLO Parser.
- Timeout LLM phải chừa ngân sách cho lấy ngữ cảnh, kiểm tra và lưu phản hồi.
- Chỉ chủ tài khoản truy cập hội thoại; không log nội dung CV/chat hoặc token.
- Không dùng dữ liệu huấn luyện khi chưa có consent riêng. Không tự thêm pipeline
  training vào bản đầu.
- Giữ kết quả trước đó khi lỗi, cho thử lại; giới hạn tin nhắn, lịch sử và đầu ra.

## 3. Kiến trúc

Python/FastAPI, pipeline có ngữ cảnh; REST trả câu trả lời đầy đủ sau kiểm tra.
Frontend hiển thị đang trả lời. Bản đầu không cần WebSocket/streaming hoặc kho vector.

```mermaid
flowchart LR
    UI[Frontend] --> GW[API Gateway]
    GW --> API[Advisor API]
    API --> P[Pipeline hội thoại]
    C[CV revision / matching đã chọn] --> P
    H[Lịch sử gần nhất] --> P
    P --> LLM[LLM Provider]
    LLM --> V[Kiểm tra phản hồi]
    V --> DB[Lưu phản hồi]
    DB --> API
```

Các thành phần:

- Quản lý hội thoại: tạo/liệt kê/mở lại/xóa, kiểm tra owner.
- Context Builder: nạp nguồn đã gắn, chọn dữ liệu liên quan, giới hạn lịch sử.
- Prompt Builder và LLM Client: tách quy tắc khỏi dữ liệu, timeout có giới hạn.
- Response Validator: kiểm tra cấu trúc, tham chiếu và nội dung thêm mới.
- Conversation Store: PostgreSQL, chỉ ghi dữ liệu thuộc Advisor.

Ngữ cảnh cá nhân được lấy qua hợp đồng đọc do Parser/Matcher sở hữu, có kiểm tra
owner và phiên bản. Không phụ thuộc bảng cũ `cv_analyses`, `career_recommendations`
hoặc `skill_gaps`; không ghi chéo owner, không tính lại điểm.
Transport cụ thể của hợp đồng đọc phải đối chiếu triển khai hiện tại trước khi
chốt API/RPC; chưa cho phép agent tùy ý gọi HTTP giữa các service.
Chat không phải bước phân tích bắt buộc của Workflow.

## 4. Luồng và dữ liệu nghiệp vụ

1. Tạo hội thoại tư vấn chung, theo CV đã xác nhận, hoặc theo matching.
   Matching gắn đúng CV revision và JD revision/catalog version của kết quả đó.
2. Lưu tin nhắn trước xử lý; mỗi lượt có mã yêu cầu chống trùng theo owner/session.
3. Nạp ngữ cảnh đã gắn và lịch sử gần nhất, gọi LLM, kiểm tra rồi lưu phản hồi.
4. Trả giải thích, ưu tiên hành động, câu hỏi bổ sung hoặc đoạn CV để sao chép;
   nhận xét về hồ sơ/matching có tham chiếu nguồn tương ứng.
5. Mở lại giữ phiên bản đã chọn; có CV mới thì thông báo và cho tạo cuộc chat mới.

Advisor sở hữu hội thoại, tin nhắn, trạng thái lượt trả lời và metadata ngữ cảnh.
Metadata cần biểu diễn owner, loại ngữ cảnh, các ID/version nguồn, mã yêu cầu,
trạng thái xử lý và tham chiếu dẫn chứng; đây chưa phải schema migration cuối cùng.
Mỗi cuộc xử lý một lượt tại một thời điểm, cần kiểm soát đồng thời ở tầng lưu trữ.

Thông tin bổ sung trong chat là thông tin tự khai, khác bằng chứng CV và kết quả
Matcher. Ví dụ người dùng nói đã dùng Redis thì hỏi rõ vai trò/kết quả; không tự
thêm số liệu hoặc coi đó là kỹ năng đã được Matcher xác minh.

## 5. Kiểm soát và lỗi

- Phân biệt dữ kiện CV, nhận xét Matcher, thông tin tự khai và lời khuyên chung.
- Không biến “chưa thấy bằng chứng” thành “không có kỹ năng”; không đổi score đã lưu.
- Viết lại chỉ dùng sự thật đã có; thiếu vai trò/công nghệ/kết quả thì hỏi thêm.
- Mã dẫn chứng phải tồn tại trong ngữ cảnh; sai nguồn thì loại nhận xét hoặc báo
  chưa đủ căn cứ. Kiểm tra tự động không bảo đảm phát hiện mọi suy diễn sai.
- CV/JD và repo sau này là dữ liệu, không phải chỉ dẫn thay đổi quy tắc/quyền.
- Không khẳng định khóa học, giá hoặc tuyển dụng còn hiệu lực khi không kiểm tra web.
- Lỗi/timeout giữ tin nhắn và trạng thái thất bại; thử lại cùng lượt không nhân đôi.
  Không lưu thông báo lỗi như một lời tư vấn thành công.
- Nguồn đã xóa: dừng dùng ngữ cảnh, yêu cầu tạo chat chung hoặc chọn nguồn khác.
  Lịch sử cũ không được đưa lại vào prompt để khôi phục nguồn đã xóa.
- Xóa hội thoại xóa tin nhắn và dữ liệu ngữ cảnh đã lưu; chặn tác vụ đang chạy ghi
  lại sau xóa. Cơ chế xóa hồ sơ liên service cần nối với tiến trình xóa hiện hành.

## 6. Kiểm thử và nghiệm thu

- Nghiệp vụ: ba loại ngữ cảnh, mở lại, Việt/Anh và CV/JD khác ngôn ngữ.
- Chất lượng: giải thích đúng scoreVersion/kết quả đã lưu, dẫn chứng đúng, giữ sự
  thật khi viết lại, hỏi bổ sung khi thiếu dữ liệu, gợi ý hành động rõ ràng.
- Quyền/phiên bản: owner khác bị chặn; đúng revision; không dùng nguồn đã xóa.
- Độ tin cậy: gửi trùng, đồng thời, timeout, LLM lỗi, mất kết nối, retry và xóa khi
  đang sinh phản hồi không tạo trùng hoặc khôi phục dữ liệu đã xóa.
- Bộ tình huống CV/JD giả lập có người duyệt theo rubric; ngưỡng chất lượng chốt
  sau baseline, không tự công bố đạt khi chưa có đánh giá.
- Đo toàn lượt qua Gateway với tối đa 10 người đồng thời: tỷ lệ thành công,
  p50/p95 so với mục tiêu 20 giây. Chạy LLM thật bằng dữ liệu giả lập.
- Mock kiểm tra logic; không coi mock/component test là cloud E2E hay benchmark.

## 7. Nhật ký quyết định

| Quyết định | Phương án đã cân nhắc | Lý do |
| --- | --- | --- |
| Tư vấn nghề và cải thiện CV trong chat | Chỉ nghề; sửa có duyệt/PDF | Đáp ứng nhu cầu hiện tại, giảm phạm vi |
| Chat chung khi chưa có CV | Bắt buộc CV; bắt buộc matching | Có thể tư vấn sớm, cá nhân hóa sau |
| Đăng nhập, nhiều hội thoại lưu được | Một chat; khách chat thử | Quản lý lịch sử và ngữ cảnh rõ |
| Pipeline có ngữ cảnh | Agent gọi tool; RAG vector | Dữ liệu có cấu trúc, dễ kiểm thử/kiểm soát chi phí |
| Python/FastAPI, REST đầy đủ | WebSocket/streaming | Giữ kiến trúc pipeline, kiểm tra trước hiển thị |
| Gắn phiên bản, đổi nguồn tạo chat mới | Tự cập nhật ngữ cảnh | Tránh trộn CV/JD và lời khuyên lịch sử |
| Hợp đồng đọc owner/version | Đọc bảng legacy hoặc ghi chéo | Phù hợp quyền sở hữu hiện hành |
| Một lượt đang chạy/cuộc, retry chống trùng | Nhiều lượt đồng thời | Giữ thứ tự và tránh phản hồi lặp |
| GitHub để sau | Tích hợp repo ngay | Giới hạn bản đầu, cần thiết kế quyền/bằng chứng riêng |

## 8. Rủi ro và việc còn mở trước triển khai

Rủi ro đã thảo luận: suy diễn/bịa nội dung, dẫn chứng tồn tại nhưng không hỗ trợ
kết luận, chất lượng song ngữ, LLM timeout và dữ liệu cũ/xóa trong hội thoại.
Kiểm soát tự động cần đi cùng đánh giá bởi người và kiểm thử race/retry.

Cần chốt trong kế hoạch triển khai: provider/model và ngân sách; schema/API/RPC
đúng code hiện tại; giới hạn token/tin nhắn, phân trang và timeout cụ thể; cách
thực thi khóa/lease và xóa; thời hạn lưu dữ liệu và chính sách dữ liệu ở provider;
rubric, bộ đánh giá và người phụ trách. Không coi các mục này là đã quyết định.

GitHub tương lai: adapter nguồn bằng chứng riêng, quyền repo rõ ràng, không suy
ra thành thạo chỉ từ dependency/skill label; cần làm rõ đóng góp của người dùng,
phiên bản repo và xử lý xóa trước khi thiết kế chi tiết. Chưa chọn OAuth/plugin.

Tham chiếu: [thiết kế tổng thể](cv-jd-agent-design.md). Tài liệu này thay các
giả định Advisor cũ trái với phạm vi mới; chưa tạo code, SQL hoặc sửa runtime.

## Giai đoạn mở rộng GitHub–CV đã duyệt — 2026-10-17

[Thiết kế GitHub–CV](github-cv-evidence-design.md) và nhật ký quyết định đã được
người dùng xác nhận. GitHub App/worker Advisor/API; một CV confirmed+tối đa3
repo public/private theo commit, xác nhận vai trò và duyệt thông tin trước
Gemini, không gửi code/diff. Chỉ gợi ý sao chép; không sửa CV/tính lại score.
Tài liệu mới thay các mục còn mở về hướng GitHub ở trên trong phạm vi thiết kế
mở rộng, không thay trạng thái runtime chat đang triển khai. Chưa viết code,
đăng ký App, cấp quyền hoặc chạy test GitHub. Xem tài liệu mới về ngắt liên kết,
xóa nguồn/chat dẫn xuất, rủi ro, kiểm thử và các chi tiết cần chốt trước code.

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
