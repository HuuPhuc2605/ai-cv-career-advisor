# Thiết lập GitHub App cho CVision AI

Code đã có; cần tạo App và áp SQL002 để liên kết thật. Chỉ điền secret vào
`services/6.advisor_chatbot-service/.env` cục bộ, không gửi trong chat hoặc commit.

## 1. Tạo App

Mở GitHub → Settings → Developer settings → GitHub Apps → New GitHub App.

- Tên: tên riêng của nhóm, ví dụ `CVision AI Demo <nhóm>`; ghi lại slug GitHub tạo.
- Homepage URL: `http://127.0.0.1:8080/` khi demo Docker.
- Callback URL: **`http://127.0.0.1:8080/`**. Dùng đúng URL cả khi truy cập web;
  không trộn localhost và 127.0.0.1. Vite có thể dùng callback `http://127.0.0.1:5173/`
  nếu đăng ký và cấu hình đúng URL đó. Public deployment dùng HTTPS.
- Bật **Expire user authorization tokens**. Không bật OAuth during installation:
  UI chủ động bắt đầu OAuth có state/PKCE sau khi người dùng đăng nhập CVision.
- Bỏ chọn Active trong phần Webhook. Bản này không nhận webhook; kiểm tra quyền
  trực tiếp trước đọc, gửi gợi ý, dùng nguồn chat và lưu kết quả.
- Repository permissions: **Contents: Read-only**, **Pull requests: Read-only**;
  Metadata read là quyền mặc định. Không xin quyền ghi, Issues, email hay organization.
- Nếu chỉ thử trên tài khoản sở hữu App, chọn Only on this account. Muốn người dùng
  khác cài App trên repo của họ, chọn Any account. Tổ chức có thể cần admin duyệt.

Sau khi tạo: ghi App ID, Client ID, slug; Generate a new client secret.
Luồng hiện tại dùng **user-to-server token**, không dùng installation token,
không cần tạo/tải private key. Cài App và chỉ cấp các repo thử nghiệm được phép đọc.

Theo tài liệu [đăng ký App](https://docs.github.com/en/apps/creating-github-apps/registering-a-github-app/registering-a-github-app)
và [quyền GitHub App](https://docs.github.com/en/apps/creating-github-apps/registering-a-github-app/choosing-permissions-for-a-github-app).

## 2. Cấu hình backend

Thêm vào `.env` Advisor (các giá trị mẫu dưới đây phải thay):

```dotenv
GITHUB_APP_ID=123456
GITHUB_CLIENT_ID=Iv1_REPLACE
GITHUB_CLIENT_SECRET=REPLACE_LOCALLY
GITHUB_APP_SLUG=cvision-ai-your-team
GITHUB_REDIRECT_URI=http://127.0.0.1:8080/
GITHUB_TOKEN_KEY=REPLACE_WITH_FERNET_KEY
```

Sinh khóa bằng Python đã cài requirements:

```powershell
python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
```

Giữ cùng khóa cho API và worker; đổi khóa làm token đã lưu không giải mã được,
người dùng phải liên kết lại. Không đưa biến GitHub vào Vite. Refresh token không
lưu; token mã hóa Fernet, bị giới hạn tối đa 8 giờ rồi yêu cầu liên kết lại.
OAuth state owner-bound một lần/10 phút, PKCE S256; danh tính bằng numeric user ID.
Token chỉ có [giao quyền App và người dùng](https://docs.github.com/en/apps/creating-github-apps/authenticating-with-a-github-app/generating-a-user-access-token-for-a-github-app).

## 3. Migration và Docker

Trong Supabase SQL Editor áp **sau Advisor001 đã chạy**:
`migrations/202610170002_github.sql`. Script chạy một lần, không chạy lại001.
Script không sửa CV/Matcher; thêm bảng/RPC/trigger Advisor. Xóa tài khoản được
nối vào tombstone Parser hiện có. Dữ liệu/RPC chỉ service_role, RLS bật.

Từ root repo:

```powershell
./scripts/prepare-docker-env.ps1
docker compose config --quiet
docker compose build advisor gateway frontend
docker compose up -d --no-deps advisor advisor-worker gateway frontend
docker compose ps
```

Worker dùng cùng image Advisor, concurrency1. Khi chưa có App, worker chờ và
UI báo chưa cấu hình; heartbeat chỉ chứng minh process đang sống, không chứng
minh App/SQL sẵn sàng. API chat cũ vẫn dùng001; GitHub cần002 và đủ cấu hình.

## 4. Thử luồng thật bằng dữ liệu giả lập

1. Đăng nhập CVision AI; vào **GitHub & CV**. Cài/cấp quyền App trước, rồi Liên kết.
2. Chọn một CV confirmed và tối đa3 repo public/private thử nghiệm.
3. Thu thập; xem commit, phạm vi, repo lỗi hoặc kết quả một phần. Retry riêng repo
   lỗi giữ commit đã pin; muốn đọc code mới tạo lượt mới.
4. Chọn bằng chứng, khai vai trò, chọn đoạn CV. Xem JSON chính xác; mặc định
   chưa đồng ý gửi. Đổi lựa chọn sẽ bỏ consent cũ.
5. Duyệt rồi tạo gợi ý; kiểm tra dữ kiện/diễn đạt tương đương/mâu thuẫn bằng người.
   Chọn kết quả làm nguồn chat nếu muốn. Không tự sửa CV hoặc thay score.
6. Thu hồi quyền repo trên GitHub: yêu cầu mới phải bị chặn. Ngắt trong CVision:
   token bị xóa, kết quả lịch sử chỉ xem. Xóa job xóa **toàn bộ** chat dẫn xuất;
   dialog báo số chat. Ngắt và xóa xóa mọi job/chat GitHub.

Nếu tổ chức chưa duyệt: cấp quyền rồi tải lại. Hết quota: chờ khôi phục rồi retry.
Không thêm PAT vào frontend để vượt bước cấp quyền. Ngắt local không gỡ App trên
GitHub; gỡ trong Settings → Applications nếu cần. Yêu cầu đã gửi Gemini không
thể thu hồi bằng thao tác local; SQL chặn lưu kết quả muộn.

## Giới hạn hiện tại

120 API calls và110s thu thập/lượt,150s lease; tối đa3repo,50tệp đọc/repo,
120candidate,128KB/tệp,2MB/repo,20commit/10PR gần nhất. Danh sách repo giới hạn
100 installations,3 trang100 repo/installation và ngân sách request. Gemini
timeout12s, lease tạo gợi ý30s; kiểm tra quyền/mạng có thể kéo dài toàn request.
UI cập nhật job mỗi3s; lỗi request có thể cập nhật trạng thái để xem kết quả đã lưu.

Chỉ regex/AST/dependency enum cục bộ cho JS/TS, Python, Java; không phải kiểm định
năng lực. Mức contribution chỉ cho thấy commit/PR liên quan; fork không gán mức này.
Phạm vi commit/PR thiếu, rename/squash, repo mẫu không rõ và quy tắc nhận diện
có thể bỏ sót/gán nhầm. Không suy proficiency/số năm/chất lượng từ mã. CV coverage
cục bộ chỉ từ khóa; Gemini đối chiếu diễn đạt trên đúng đoạn CV được chọn, cần người duyệt.
Đoạn CV có URL/email/dấu hiệu code/secret hoặc quá dài bị loại khỏi lựa chọn;
bộ lọc không bảo đảm phát hiện mọi dữ liệu nhạy cảm. Mã/diff chỉ RAM, không clone,
không chạy code, không lưu DB, không gửi Gemini. Payload Gemini chỉ enum opaqueID,
vai trò tự khai và đoạn CV đúng snapshot/hash đã duyệt; system prompt cố định.

Quyền ngoài GitHub được kiểm tra online, không có webhook tức thời; có khoảng
thời gian giữa check và revoke ngoài hệ thống. Ngắt/xóa local được SQL tuần tự
theo khóa account và generation/lease. Chưa benchmark10users/SLO2phút, chưa nghiệm
thu GitHub App public/private hoặc quality người duyệt khi chưa tạo App.
