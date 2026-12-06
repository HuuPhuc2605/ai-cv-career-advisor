# Triển khai đối chiếu GitHub–CV — 2026-10-17

Đã hiện thực trong Advisor6 và frontend, qua Gateway, worker container riêng
dùng cùng image. Review tuần tự theo multi-agent-brainstorming có kết luận
APPROVED; quyết định/phản biện trong architecture/github-cv-evidence-design.md.

Backend có GitHub App OAuth state/PKCE một lần/owner-bound, immutable GitHubID,
token Fernet tối đa8h không giữ refresh; repo theo giao quyền App∩user. Jobs
Supabase RPC có claim/lease/recovery, tiến trình/retry từng repo tại SHA cố định.
Nguồn RAM-only không execution; AST/rule/dependency JS/TS/Python/Java, dấu hiệu
đóng góp qua numeric author/PR merge reachable. Không suy proficiency/số năm.

Preview chọn enum bằng chứng/vai trò và đoạn CV, canonical SHA256; gói bất biến
đọc từ DB, generate chỉ nhận hash. Payload HTTP Gemini đã test bằng transport
mock: bằng đúng JSON duyệt, không repo/path/code/diff/credentials. Role unsure,
notmine hoặc dependency-only chặn rewrite; numeric achievements mới bị chặn.
Kiểm tra này không thay đánh giá ngữ nghĩa bằng người.

Chat nhận kind github/jobID/consentHash, không tự nạp repo vào chat chung; live
permission checks và SQL owner/CV/connection generation. Disconnect giữ lịch sử
chỉ xem, xóa token và chặn output muộn. Deletejob xóa toàn bộ derived sessions;
account tombstone dọn credential/oauth/job/chat. Chưa có webhook, có khoảng
thời gian giữa kiểm tra online và quyền bị thu hồi ngoài GitHub.

UI có GitHub & CV xác thực, thu thập→duyệt→gợi ý, kết quả một phần, role tự khai,
preview dễ đọc/JSON, consent mặc định tắt và mất hiệu lực khi sửa lựa chọn,
sao chép, chọn nguồn chat, disconnect/purge và dialog báo toàn bộ chat sẽ xóa.
Mã OAuth ở RAM, xóa URL query ngay. Semantic tokens Stitch giữ nguyên.

## Kiểm chứng

- Python Windows:22 PASS, gồm PostgreSQL16 dedicated local advisor_test,
  actual SQL001+002, owner/state singleuse, consent/hash, HTTP Gemini payload,
  expiry/recovery/token fence, disconnect/delete/tombstone và retry/permissionloss worker.
- Docker Python3.12:20 PASS/2 SKIP integration vì không truyền DB vào lần này;
  hai integration đã chạy trên PostgreSQL local ở trên.
- Gateway:6 PASS, mở rộng test allowlist GitHub/method/JWT và giữ chat cũ.
- Frontend:15 unit PASS, TypeScript/Vite build PASS;14 browser PASS
  (5 GitHub gồm desktop/mobile sáng/tối, callback/missingApp;9 Advisor regression).
- Docker build Advisor/Gateway/frontend và Compose config PASS. Đã cập nhật
  4 container Advisor/worker/Gateway/frontend;10 service stack healthy.
  Worker heartbeat chứng minh process sống, **GitHub hiện disabled vì chưa App**.
  Anonymous `/api/github/status` qua Docker web trả401 đúng yêu cầu xác thực.
- Ảnh giả lập `.local/github/screenshots/review-*.png` (ignored), đã xem render.

Không áp SQL002 lên Supabase người dùng, không tạo App thay người dùng, không
thêm secret. Chưa chạy GitHub public/private/organization thật, Gemini thật cho
tính năng này, human quality evaluation hoặc benchmark10users/2phút. Chưa xác
minh matching ngữ nghĩa song ngữ ngoài fixture; local coverage chỉ từ khóa.

Để bật thật: áp `services/6.advisor_chatbot-service/migrations/202610170002_github.sql`
sau001, tạo App/cấu hình theo `services/6.advisor_chatbot-service/docs/github-setup.md`,
chuẩn bị env Docker lại và recreate Advisor/worker. Không cần chạy lại001.

## Chẩn đoán persistence GitHub — 2026-10-17

Đã xác nhận cloud status/list/next, OAuth start/consume và Parser confirmedCV
đọc được. Protected create probe cố ý truyền generation invalid UUID để đảm
bảo transaction không insert job, đi qua owner/CV checks và nhận22P02 đúng như
mong đợi. GitHub App đọc được danh sách repo; không quét repo hoặc gửiCV/Gemini
trong chẩn đoán. Chưa tái hiện lỗi gốc khi insert job thật, không kết luận thiếuSQL.
Tách Github RPC client8s khỏi chat3s, giữ deadlinechat; lỗi network/schema/SQL
có thông báo riêng và log chỉaction/status/code, không params/user/data/token.
23 unitPASS/2DBintegrationSKIP trong lượt này; rebuild/recreateAdvisor+worker.
Đang chờ thao tác thu thập lại từ người dùng để xác nhận nguyên nhân/kết quả.

## Sửa GitHub409 repo rỗng — 2026-10-17

Live App liệt kê9repo; kiểm tra metadata/commit head (không source/diff) thấy1repo
trả409 với thông báo Git Repository is empty. Client trước gộp mọi409 thành
GITHUB_UNAVAILABLE nên UI báo nhầm lỗi tạm thời. Đã ánh xạ EMPTY_REPOSITORY,
API create báo tên repo/hướng dẫn bỏ chọn hoặc tạo commit; worker giữ mã lỗi riêng.
24pytestPASS/2PostgreSQLSKIP; build/recreateAdvisor+worker. Live protectedAPI
với repo rỗng trả409 actionable, chặnINSERT bằng adapter để bảo đảm không tạojob,
không đọccode/không gọiGemini. Không thay schema hoặc dữ liệuCV. Các repo cócommit
đọc head200; chưa chạy quét/tạogợiý trên repo người dùng trong lượt chẩn đoán.
