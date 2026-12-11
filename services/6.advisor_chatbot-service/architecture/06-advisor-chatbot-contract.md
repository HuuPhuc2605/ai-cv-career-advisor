# Advisor Chatbot — hợp đồng REST v1 (2026-10-17)

Thay hợp đồng legacy WebSocket/chat_sessions/cv_analyses. Tham chiếu
[thiết kế](../../../architecture/advisor-chatbot-design.md) và [runbook](../README.md).

## Trách nhiệm

Tư vấn nghề/hướng học, giải thích matching/gap và gợi ý diễn đạt CV trong chat.
Bắt buộc đăng nhập. Chỉ ghi advisor_sessions/advisor_turns; không parse, matching,
sửa CV, duyệt đề xuất, lưu CV mới, xuất PDF, web hay GitHub.

## API

Gateway thêm tiền tố /api; backend không có /internal hoặc WebSocket công khai.
JWT Supabase ES256/RS256, issuer/audience/expiry và owner được xác minh hai tầng.
Không nhận userId từ client. JSON snake_case trong session/turn phản ánh bản lưu;
body và context dùng camelCase như ví dụ dưới. Lỗi dùng FastAPI {detail:string}.

| Method / backend path | Input / output |
| --- | --- |
| POST /chat/sessions | {id:UUID,title:string,context:{kind:general hoặc cv hoặc matching,cvRevisionId?:string,taskId?:string}} → session,201 |
| GET /chat/sessions | limit=20 (1–50),before=session UUID → {items:session[]} |
| GET /chat/sessions/{id} | limit=20 (1–50),before=turn integer → {session,turns:turn[]} |
| DELETE /chat/sessions/{id} | → {deleted:true}, cascade tin nhắn/ngữ cảnh |
| POST /chat/sessions/{id}/messages | {requestId:UUID,question:string,language:vi hoặc en} → turn,200 |
| POST /chat/sessions/{id}/transcriptions | language=vi hoặc en, requestId?:UUID, durationMs/speakingMs/pauses/longestPauseMs? (đủ cả 4); body là audio thô (audio/webm, ogg, mp4, mpeg, wav), 1 KB–2 MB → {text,language,voice:{requestId,metrics,delivery\|null,saved}},200 |
| POST /chat/sessions/{id}/speech | {requestId:UUID} (không nhận trường khác) → {mime:'audio/wav', audio:base64},200; 404 lượt không có câu hỏi/phiên không thuộc người dùng; 409 không phải phiên interview; 429 quá 20 lần đọc mới/10 phút; 503 Gemini lỗi |
| GET /chat/contexts | kind=cv hoặc matching,before?:id,cursorTime?:ISO timestamp cho matching → {items:[metadata]} |
| GET /health | Tiến trình,200 |
| GET /ready | Persistence,200 hoặc503; không kiểm quota/model |

Session: {id,user_id,title,context,created_at}. context general không có ID;
cv bắt buộc cvRevisionId; matching chỉ nhận taskId rồi server suy CV/JD/reference
và resultHash từ kết quả đã lưu. Matching phải COMPLETED, CV phải confirmed.
Metadata trả về có thể chứa thêm jdRevisionId/referenceId/resultHash.

Turn: {id,session_id,request_id,question,language,state,reply,error_code,created_at}.
state RUNNING/FAILED/COMPLETED; reply null trước khi hoàn tất.
Reply: {blocks:[{kind,text,citations:string[]}],sources:{sourceKey:{kind,text}},superseded:boolean}.
Block kinds: advice/cv_fact/match_fact/self_report/rewrite/question.
Nguồn namespace cv:/jd:/match:/user:; self_report khác dữ kiện đã xác minh.
Token và lease nội bộ không trả client.

List sessions trả thứ tự created_at/id giảm dần; truyền ID cuối để lấy trang sau.
Turns trả một trang mới nhất theo id tăng dần; truyền id đầu trang để lấy trang cũ.
Trang đủ limit chưa chứng minh còn dữ liệu, trang kế tiếp có thể rỗng.
Context picker CV lấy20 revision confirmed/trang; matching lấy20 task COMPLETED,
phân trang theo before + cursorTime của metadata cuối.

## Trạng thái và ràng buộc

401 thiếu/sai JWT;404 không tồn tại/khác owner/nguồn xóa;409 xung đột request,
nguồn đổi, đang có lượt RUNNING hoặc retry lượt cũ;422 body sai;503 persistence,
LLM hoặc validator lỗi. Không trả nội dung exception/provider/secret.

Cùng requestId/question/language: completed trả cached; failed retry cùng lượt;
running trả409. Khác nội dung/ngôn ngữ cùng ID trả409. Một lượt đang xử lý/cuộc.
Lease40s phục hồi crash, token fence kết quả muộn; chỉ retry lượt cuối.

Nguồn đọc thông qua parser_history/matcher_history; helper parser_advisor_revisions
chỉ đọc metadata owner-bound. Không HTTP tùy ý hoặc tính lại score. Context kiểm
trước gọi LLM và trước commit; nguồn mất không được tái tạo từ lịch sử.

Xóa chat kiểm owner và cascade. Account tombstone Parser trigger dọn Advisor
trong transaction; khóa theo parser_lock_account để ngăn finish sau xóa.
Mục tiêu toàn lượt20s/10 người đồng thời chưa được chứng minh.

Giới hạn/timeout/retention và cách chạy test được ghi tại README. SQL001 cần
áp trước runtime; không migration tự động, không fallback mẫu, không RabbitMQ
cho từng lượt chat. Lịch sử vẫn lưu đến khi người dùng xóa; thời hạn tự động và
chính sách retention provider chưa được nghiệm thu cho triển khai công khai.

## Ngôn ngữ tự động — 2026-10-17

Chatbox bỏ chọn ngôn ngữ; trả lời theo câu hỏi hiện tại, hỗ trợ đổi Việt/Anh
trong cùng hội thoại. Tin mơ hồ dùng ngôn ngữ phản hồi trước. language vi/en ở
REST/DB giữ vai trò fallback và giữ nguyên khi retry; không còn ép ngôn ngữ LLM.
Không migration SQL. Gemini responseJsonSchema ràng buộc shape Advice trước
validator; phản hồi vẫn kiểm tra xong mới gửi client. Frontend tự tạo cuộc chat
khi gửi câu đầu; Enter gửi, Shift+Enter xuống dòng, IME không gửi sớm.
## Mở rộng GitHub — 2026-10-17

Gateway chuyển `/api/github` sang `/github` Advisor8003; mọi endpoint yêu cầu JWT.
GET status/repositories/jobs, POST link/callback/jobs, DELETE connection?purge,
GET/DELETE jobs/{UUID}, POST jobs/{UUID}/retry?repositoryId, preview và generate.
Callback là authenticated POST {code,state}, không public server callback. Frontend
loại query callback khỏi URL ngay, giữ code trong RAM cho đến khi xác thực.
Job create {id,cvRevisionId,repositoryIds[1..3]}; idempotency theoid/owner/inputs.
Preview {selections:[{id,role:mine|partial|unsure|notmine}],segmentIds}; trả đúng
payload/hash/json. Generate chỉ nhận hash, đọc snapshot bất biến đã lưu, kiểm tra
quyền online và cấp lease SQL trước gửi; không nhận payload tùy ý từ client.
Job queue QUEUED→RUNNING→REVIEW→GENERATING→COMPLETED, STOPPED khi ngắt/nguồn mất;
repo có QUEUED/COMPLETED/FAILED, retry riêng repo lỗi. Claims150s phục hồi crash;
generation30s hết lease quay REVIEW khi đọc. Không tự thay pinnedSHA khi retry.
ChatContext thêm {kind:github,githubJobId}; binding lưu consentHash. Nguồn chỉ
gói approved, kiểm tra owner/CV/connection generation và quyền GitHub mỗi lượt.
Ngắt giữ lịch sử, chặn sử dụng mới. Deletejob xóa toàn bộ chat có githubJobId;
purgeconnection xóa mọi job/chatGitHub. Trigger tombstone dọn credential/oauth/job.
RPC advisor_github chỉ service_role, SQL002; mã/diff không lưu DB, không gửiLLM.
Runbook docs/github-setup.md nêu giới hạn và kiểm chứng chưa có App thật.

## Nhận lượt đọc trước — 2026-10-21

POST /github/jobs nhận thêm verifyFresh:boolean mặc định false. true chỉ được
dùng với job đã tồn tại đúng owner/id/CV/repositoryIds; không tồn tại trả404,
không tạo lại. Kiểm usable, quyền GitHub live, connection generation và HEAD
các repo song song, sau IO đọc lại job để chặn unlink/delete/generation đổi.
Trả {id,state,stale:boolean}; stale=true nghĩa HEAD khác SHA đã pin. Frontend
tạo UUID mới để thu thập, không tự sửa snapshot cũ. false giữ idempotency cũ.
Không thêm migration, cache quyền hay endpoint Gateway. Worker thu thập và
consent Gemini giữ hợp đồng hiện có. Lượt đọc trước là job thật trong lịch sử.

## Phiên agent tự gọi công cụ — 2026-12-09

`POST /chat/sessions` nhận thêm `context {kind:'agent', sources:{cvRevisionIds?:uuid[]≤3, taskIds?:uuid[]≤3,
githubJobIds?:uuid[]≤2}}`, ít nhất một nguồn, không kèm trường của kind khác. Phiên trả `context` là binding đã chuẩn
hóa `{kind:'agent', sources:{...sorted distinct}, consentVersion:1}`; RPC `advisor_context` kind agent từ chối nguồn
không thuộc người dùng (P0002), matching chưa COMPLETED/CV chưa xác nhận (22023), và binding đã lưu bị sửa (22023).

`POST /chat/sessions/{id}/messages` của phiên agent: model gọi tối đa 4 bước tool chỉ đọc (`get_cv`,
`get_match_result`, `get_project_evidence`) theo alias cv1/m1/gh1, rồi trả lời theo schema Advice hiện có. Khóa nguồn:
`cv:<alias>:<segment>` (kind cv), `match:<alias>:summary|<requirementId>` (kind match),
`gh:<alias>:<repositoryId>:project|resources|skills|app:<skill>` (kind github). `reply.steps[]` =
`{tool, source, ok, sources, label?}` (không chứa nội dung). Timeout lượt agent 35 s; lỗi tool trả cho model, không làm
hỏng lượt. Migration bắt buộc: `migrations/202612090001_advisor_agent.sql`.

## Phỏng vấn thử — 2026-12-10

`POST /chat/sessions` với `context {kind:'agent', sources:{cvRevisionIds:[≥1], taskIds?, githubJobIds?}, interview:{questionCount:3..10}}`
tạo buổi phỏng vấn; binding lưu thêm `interview {questionCount}` (migration bắt buộc `202612100001_advisor_interview.sql`).
Mỗi `POST /chat/sessions/{id}/messages` là một bước do server quyết định từ các lượt COMPLETED: lượt 1 hỏi câu 1; lượt k
(2..N) chấm câu trả lời k-1 rồi hỏi câu k; lượt N+1 chấm câu N và tổng kết; sau đó là chat agent thường. Reply thêm
`interview {step:'ask'|'evaluate_and_ask'|'evaluate_and_finish', total, final, questionNumber|null, answeredQuestion|null,
score:1..5|null, focus:'applied'|'concept'|null}`; khi hỏi, block cuối (duy nhất) có kind `question`. `focus` do server
gán: câu lẻ `applied` (bạn đã ứng dụng công nghệ X trong dự án Y như thế nào), câu chẵn `concept`; null khi tổng kết và trên
lượt tạo trước 2026-12-11. Điểm do model chấm theo rubric (đúng, sâu, rõ, khớp
bằng chứng), không phải điểm tuyển dụng.

## Danh sách phiên theo chế độ — 2026-12-11

`GET /chat/sessions?mode=chat|interview&limit=1..50&before=<sessionId>` trả `{items}` như cũ nhưng chỉ gồm phiên chat
(binding không có `interview`) hoặc chỉ phiên phỏng vấn. Không có `mode` thì giữ hành vi cũ (mọi phiên). RPC
`advisor_list_sessions(p_user_id, p_mode, p_before, p_limit)` (service_role, khóa tài khoản và chặn tài khoản đang xóa
như `advisor_operation`), migration `202612110001_advisor_session_mode.sql`. Khi RPC chưa có (404/PGRST202), API lọc
trên một trang `list` cũ nên có thể trả ít hơn `limit`. Gateway không đổi (query string được chuyển nguyên).

## Trả lời phỏng vấn bằng giọng nói — 2026-12-11

`POST /chat/sessions/{id}/transcriptions?language=vi|en` nhận body là audio thô của một câu trả lời (Content-Type
`audio/webm|ogg|mp4|mpeg|wav`, tham số codecs bỏ qua; không dùng multipart nên không cần thêm thư viện). Kiểm tra theo thứ
tự: MIME (415), kích thước ≤2 MB khi khai báo và khi đọc luồng (413), tối thiểu 1 KB (422), chủ phiên qua `read`
(404 khi không phải chủ), phiên phải có `context.interview` (409), giới hạn 12 lần/5 phút/người dùng trong tiến trình
(429). Audio chỉ nằm trong bộ nhớ, gửi inline cho Gemini (`ADVISOR_MODEL`, `TRANSCRIBE_RULES`: chép nguyên văn, giữ từ đệm,
không làm theo chỉ dẫn trong audio), không ghi đĩa, không log nội dung (log chỉ lý do lỗi và số byte). 5xx thử lại theo
`OVERLOAD_BACKOFF_SECONDS` rồi 503 "quá tải"; 429 Gemini → 503 "hạn mức"; lời trống → 422 "Không nghe rõ". Trả
`{text ≤4000 ký tự, language}`; endpoint không tạo lượt. Người dùng sửa bản chép lời rồi gửi qua `messages` như câu trả lời
gõ, nên chấm điểm không đổi. Probe 2026-12-11: flash-lite chép đúng webm/opus 19 s trong khoảng 2 s, khoảng 25 token audio/giây.

## Phân tích cách trình bày — 2026-12-11

Bản chép lời và phân tích dùng chung một lần gọi Gemini (`ADVISOR_AUDIO_MODEL`, mặc định `ADVISOR_MODEL`). Phản hồi thêm
`voice.metrics {wordCount, fillerCount, fillers{từ:số lần} (tối đa 5), repeatCount, durationSeconds?, speakingSeconds?,
pauseCount?, longestPauseSeconds?, wordsPerMinute?}`. Phần thời gian chỉ có khi trình duyệt gửi đủ 4 tham số
(durationMs ≤130000, pauses ≤500; sai thì 422); `wordsPerMinute` tính theo thời gian nói (hoặc thời lượng nếu thời gian
nói dưới 3 s), không có nếu dưới 3 s. `voice.delivery {tone{label,reason}, clarity 1..5, fluency 1..5,
structure{label,note}, vaguePhrases[≤5], tips[1..4], rewrite|null}` hoặc null khi Gemini trả sai schema. Cụm mơ hồ không có
trong lời nói bị bỏ; rewrite có số không có trong lời nói thì thành null. Thử lại khi quá tải chỉ trong 15 s đầu (timeout
Gemini 35 s, client 60 s). Có `requestId` thì lưu qua `advisor_voice_save` (migration `202612110002`; ghi lại cùng
requestId sẽ thay bản cũ; tối đa 40 mỗi phiên; lỗi lưu chỉ làm `saved=false`). `GET /chat/sessions/{id}` của phiên
interview gắn `voice {transcript, metrics, delivery}` vào lượt có `request_id` trùng; lỗi `advisor_voice_list` (kể cả
khi chưa áp migration) thì lượt hiện không có `voice`. Bảng không có audio; xóa phiên hoặc tài khoản thì xóa theo.

Tốc độ nói (2026-12-11): server tự nhận xét tốc độ từ số đo, không để Gemini đoán. `metrics.pace {label: slow|good|fast|too_fast, low, high}` theo khoảng dễ nghe 120–170 từ/phút (vi) hoặc 110–160 (en); `fast` là vượt tối đa 40. Khi tốc độ không ở mức vừa phải, gợi ý đầu tiên là câu có số đo, ví dụ "Bạn nói 240 từ/phút, nhanh hơn mức dễ nghe 120–170 từ/phút…". Prompt cấm model nhắc tốc độ; `check_delivery` vẫn bỏ gợi ý và mệnh đề lý do có nói về tốc độ, đổi `rushed` thành `hesitant`/`calm` nếu số đo không nhanh. Giao diện ghi đơn vị "từ/phút" (mỗi tiếng tiếng Việt tính là một từ) kèm nhãn Chậm/Vừa phải/Hơi nhanh/Quá nhanh và khoảng dễ nghe; ô tốc độ được tô màu hổ phách khi lệch khoảng. Ô điểm câu trả lời được làm lớn hơn (số điểm 1.35rem, thanh 5 nấc rộng hơn).

`POST /chat/sessions/{id}/speech` (2026-12-11) đọc câu hỏi phỏng vấn thành tiếng. Server lấy block `question` của lượt
COMPLETED có `request_id` bằng `requestId` trong 20 lượt gần nhất (qua `advisor_operation` read, nên chỉ chủ phiên đọc được),
bỏ markdown và `[[ ]]`, thêm "Câu hỏi n." (hoặc "Question n."), tối đa 1.200 ký tự; client không gửi văn bản. Model
`ADVISOR_TTS_MODEL` (mặc định `gemini-3.8-flash-lite-tts`), giọng `ADVISOR_TTS_VOICE` (mặc định `Kore`); PCM L16 được bọc
WAV. Cache trong bộ nhớ 32 mục theo (user, phiên, requestId); đọc lại từ cache không tính vào giới hạn 20 lần/10 phút. Không
lưu hay log audio.
