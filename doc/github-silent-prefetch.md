# GitHub đọc trước âm thầm — 2026-10-21

Theo xác nhận người dùng: chọn ổn định 3 giây bắt đầu đọc trước; không hiện thông
báo đọc trước. Bấm sớm vẫn được (cách A). Giữ luồng chọn tối đa ba repo và dữ liệu
SHA; không thay giới hạn collector hoặc tự gửi Gemini.

## Sửa lỗi 503 khi xác nhận — 2026-10-21

Network log: POST tạo nền trả201, click activation kế tiếp trả503 `Persistence
unavailable; verify migrations`. Gốc lỗi: bước fence cuối phụ thuộc RPC
`advisor_github_job_status`, migration compact poll chưa có trong runtime. Chuyển
lần đọc cuối sang RPC `advisor_github` action `read` owner-bound hiện hữu. Nó kiểm
owner/account tombstone và trả connection usability/generation. Giữ kiểm quyền
GitHub live và SHA trước đó; nếu job bị xóa trong lúc GitHub IO, read trả404.
Không thêm migration, không re-enqueue hoặc hồi sinh job. 8 ca test mới gồm job
bị xóa trước/sau IO, unlink, generation, quyền từ chối và HEAD đổi; toàn bộ service6
38 PASS, 2 opt-in integration SKIP.

## Thay đổi

- `RepoPreparation` giữ UUID/promise của lựa chọn hiện tại trong panel gắn user.
  Nền và click gộp request; lỗi mạng retry cùng UUID. Đổi lựa chọn tạo lượt riêng.
- Timer hủy khi rời Builder/đổi chọn/unmount; chỉ khởi chạy nếu tab đang hiển thị.
  Đọc trước không đổi busy, notice hoặc lượt đang xem. Job đã gửi được lưu bằng
  queue hiện có và có thể xuất hiện trong lịch sử sau refresh.
- Click gọi `POST /github/jobs` với `verifyFresh:true`: owner/input matching,
  live GitHub access, connection generation, HEAD song song, rồi re-read fence
  qua RPC đọc job owner-bound hiện có.
  Job bị xóa trả404, không enqueue lại trong verifyFresh. HEAD đổi trả stale và
  UI tạo lượt mới. Snapshot cũ không bị chỉnh sửa. Không cache quyền.
- Bỏ refresh bootstrap/repositories sau create; chèn metadata job vào options.
  Poll status cập nhật REVIEW, dừng FAILED/STOPPED và bỏ response sau cleanup.
- Xóa history hủy lựa chọn và chờ các request tạo đang được theo dõi kết thúc
  trước DELETE; đây không phải cơ chế hủy server request đã timeout.
- User Timing `github-click-to-review` chứa duration, không có repo/CV/token.

## Kiểm chứng

- Advisor: `python -m pytest -q -p no:cacheprovider services/6.advisor_chatbot-service/tests`
  với PYTHONPATH packages + service6: 38 passed, 2 skipped (integration opt-in).
- Frontend: 18 unit cũ + 4 điều phối mới passed; TypeScript/Vite build passed.
- Playwright: 4 luồng CV/approve/PDF desktop/mobile sáng/tối + 2 đọc trước passed.
  Bao phủ debounce reset, silent UI, early click, reuse, HEAD đổi và retry cùng ID.
- Browser fixture worker 3500ms: desktop cold4051ms/warm45ms;
  mobile cold4069ms/warm55ms. Cold/warm cùng logic mới, khác thời điểm click;
  không phải benchmark trước/sau backend thật hoặc chứng minh GitHub p95<3s.
- Review tại chỗ kiểm idempotency, owner/generation, xóa sau IO, late response,
  không gửi LLM và không refresh tổng hợp. Skill `/review` được implement nhắc tới
  không có trong hai thư mục skill cục bộ; không coi đây là review độc lập.

## Giới hạn / vận hành

Không thêm migration phụ thuộc. Compact status RPC vẫn là tối ưu tùy chọn cho poll;
activation không phụ thuộc migration compact. Cần rebuild Advisor API + frontend;
worker không đổi.
Mục tiêu <3s phụ thuộc lượt chuẩn bị sẵn và GitHub/DB kiểm quyền/HEAD phản hồi.
Lượt chưa xong vẫn chờ cùng job, không trả REVIEW giả. Chuẩn bị trước chuyển thời
gian xử lý sang trước click, không làm toàn bộ collection chạy dưới3s.
GitHub có thể thay HEAD ngay sau khi kiểm tra; kết quả luôn gắn SHA đã xác minh,
không đại diện một bảo đảm HEAD bất biến sau thời điểm kiểm tra.
