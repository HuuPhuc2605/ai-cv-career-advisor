# Service 6 — triển khai và kiểm chứng 2026-10-17

Đã hiện thực [thiết kế Advisor](../architecture/advisor-chatbot-design.md),
[hợp đồng REST](../services/6.advisor_chatbot-service/architecture/06-advisor-chatbot-contract.md)
và [runbook](../services/6.advisor_chatbot-service/README.md).

## Thay đổi

- FastAPI/pipeline Gemini, JWT Supabase ở backend và Gateway, context builder
  đọc đúng revision và matching result; thông tin tự khai có loại nguồn riêng.
- SQL Advisor001: bảng riêng có RLS/service_role-only, RPC transaction, lease/token,
  retry/replay, khóa account→session, cascade delete và cleanup khi account tombstone.
- REST đầy đủ, giới hạn ngữ cảnh/lịch sử/đầu ra; validator nguồn/schema/số liệu mới.
- Frontend mục Tư vấn AI: chọn chat chung/CV/matching, nhiều hội thoại, mở lại,
  phân trang, retry cùng requestId, dẫn chứng, sao chép gợi ý và xóa có xác nhận server.
- Gateway allowlist và host/port Advisor8003, Compose/Docker non-root, env example.
- Chưa tự áp sửa CV, xuất PDF, GitHub hoặc web; không huấn luyện từ dữ liệu chat.

## Kết quả kiểm chứng

| Kiểm tra | Kết quả và phạm vi |
| --- | --- |
| Service6 pytest trên host | 9 PASS, gồm integration PostgreSQL16 thật |
| SQL/API | Dùng hợp đồng Parser/Matcher thật trên bảng fixture; general/CV/CV–JD/CV–nghề, owner, replay/retry, result drift, claim cạnh tranh, lease hết hạn, xóa/tombstone đạt |
| JWT | Token ES256 ký thật, sai issuer/audience/expiry bị chặn; anonymous401 |
| Gateway | 6 PASS, gồm allowlist chat, auth và route đến upstream cố định |
| Frontend unit/build | 15 PASS, TypeScript/Vite build đạt |
| Browser Advisor | 4 PASS, API mock; desktop1440/mobile390, sáng/tối; tạo, lỗi, retry cùng UUID, mở lại và xóa; không tràn ngang |
| Docker | Build Linux amd64/non-root đạt; Python3.12:8 PASS/1 SKIPPED (PostgreSQL integration chạy riêng trên host); process health200/anonymous401 |
| Compose | config --quiet đạt; chưa deploy stack đang dùng |
| Gemini đơn lẻ | Câu hỏi giả lập, JSON hợp lệ6 block,1.786s; không phải E2E |
| 10 lượt đồng thời | FastAPI TestClient + PostgreSQL local + Gemini thật:10/10 completed,1.568–2.509s; median2.104s, p95 mẫu2.509s; chưa gồm Gateway/JWT/browser |
| Cloud preflight chỉ đọc | Parser history và Matcher health OK; advisor_operation404/PGRST202, SQL001 chưa áp |

Benchmark là một mẻ10 câu hỏi tư vấn chung giả lập Việt/Anh, không đại diện cho
mọi CV/JD hoặc chất lượng/sức tải dài hạn. `humanReviewed=false`; không công bố
đạt SLO20s toàn luồng. Evidence thống kê và ảnh nằm `.local/advisor/`, không Git.

## Bước triển khai còn cần môi trường

Review/áp [SQL001](../services/6.advisor_chatbot-service/migrations/202610170001_advisor.sql)
trên project Supabase trước khi chạy Advisor thật. Chưa gửi CV thật, chưa thay
schema cloud, chưa thay stack frontend/Gateway đang chạy. `.env` Advisor local
được tạo từ cấu hình Supabase/Gemini Parser đang có, file gốc giữ nguyên; file
secret được Git ignore. Compose env được chuẩn bị trong `.local/docker/env`.

Sau SQL, chạy các lệnh triển khai trong README và kiểm tra authenticated browser
qua Gateway với dữ liệu giả lập ở cả ba loại ngữ cảnh; đo lại p50/p95 toàn lượt.
Container smoke và PostgreSQL test được dọn sau kiểm chứng; image giữ lại.

## Giới hạn chất lượng và quyền riêng tư

Validator chặn nguồn không tồn tại/sai loại và số mới không có trong dẫn chứng;
không xác minh ngữ nghĩa đầy đủ. Một câu có nguồn đúng vẫn có thể suy diễn sai.
Cần người duyệt bộ tình huống theo [rubric](advisor-quality-rubric.md) trước khi
chốt ngưỡng chất lượng. Không tự tạo nhãn đã duyệt hoặc coi pass schema là đúng.

Lịch sử lưu đến khi người dùng xóa; có trigger dọn theo account tombstone.
Chưa thêm tự động xóa theo tuổi dữ liệu. Chính sách lưu/huấn luyện phía nhà cung
cấp cần đối chiếu loại tài khoản trước dùng dữ liệu cá nhân trong deployment công
khai. UI thông báo Gemini nhận ngữ cảnh; consent training của ứng dụng không
tự cấp quyền đưa dữ liệu vào tập huấn luyện.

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