# Chạy local: đăng nhập → upload CV → JSON

Luồng: React → Gateway → User Service (đăng nhập); React → Gateway → Parser (upload S3 + metadata cvs) → Gateway → Workflow (task/outbox) → RabbitMQ → Parser worker → Gemini → Supabase result/outbox → Workflow. React polling API Parser qua Gateway để hiển thị JSON thật.

Ứng dụng chạy local, còn Supabase/S3/broker cloud/Gemini cần Internet. Demo này kết thúc ở JSON; Matcher, Advisor, JD, hiệu chỉnh và xuất CV chưa tích hợp vào giao diện thật. Phiên demo công khai vẫn có nhãn dữ liệu mẫu; luồng đăng nhập không fallback sang mẫu khi backend lỗi.

## Chuẩn bị và database

- Node.js 22.14+, Python 3.11+ (đã test 3.12), JDK 17 và Maven.
- Các service dùng cùng project Supabase. Auth bật email/password, JWT signing key ES256/RS256. Tài khoản demo phải xác minh email.
- User Service cần profiles/training_consents và RLS; xem [Auth setup](services/3.user-service/docs/supabase-setup.md). Đăng ký OTP cần email template chứa mã theo hướng dẫn.
- S3 bucket riêng tư; Parser cần quyền PutObject/GetObject/DeleteObject cho prefix cv/. Không cần public-read.
- Workflow/Parser dùng chung RabbitMQ và vhost; exchange document_parsing DIRECT. Worker dùng queue document-parser.jobs.
- Gemini API key/model còn quota. Khi bấm trích xuất, tài liệu được gửi Google Gemini.

Chạy toàn bộ từng migration trong Supabase SQL Editor, đối chiếu schema/backup trước thay đổi. Không chạy lại data.sql lên dữ liệu hiện có:

| Service | Migration |
| --- | --- |
| User | `services/3.user-service/supabase/migrations/202610020001_profiles_consents.sql` nếu chưa có |
| Workflow | 001/002 là điều kiện trước; [bundle 003/004](services/2.workflow-orchestrator/supabase/workflow-runtime-approved.sql) đã được người dùng chạy với health ready/v2 theo ảnh |
| Parser | 001/002 đã tạo trước đó; chạy [003 consistency](services/4.document_parser-service/migrations/202610070003_parser_consistency.sql), sau đó [004 upload](services/4.document_parser-service/migrations/202610070004_document_upload.sql) |

Parser 004 bỏ FK cvs.user_id → public.users legacy. RPC upload kiểm tra tài khoản trong auth.users, khóa account/tombstone và chỉ service_role được gọi. Agent không thực hiện DDL cloud; probe mới nhất đã xác nhận Workflow health v2, Parser health v2 và Upload health v1 đều ready. Không cần chạy lại migration nếu ba query dưới đây đã đạt.

```sql
select public.workflow_runtime_health(); -- ready, contractVersion 2
select public.parser_operation('health', '{}'); -- ready, contractVersion 2
select public.parser_upload_health(); -- ready, contractVersion 1
```

## Cấu hình .env

Giữ .env đã có; chỉ copy .env.example nếu chưa có .env. Không đặt secret vào frontend/Vite.

| Thành phần | Biến cần thiết |
| --- | --- |
| Gateway | SUPABASE_URL; PORT=3000; USER_SERVICE_PORT=3001; PARSER_SERVICE_PORT=8001; WORKFLOW_SERVICE_PORT=8002 |
| User | SUPABASE_URL, SUPABASE_PUBLISHABLE_KEY; PORT=3001; COOKIE_SECURE=false cho HTTP local; ALLOWED_ORIGINS có http://127.0.0.1:5173 |
| Workflow | SUPABASE_URL, SUPABASE_SECRET_KEY; RabbitMQ SPRING_RABBITMQ_*; Redis theo cấu hình nếu bật; SERVER_PORT=8002; ALLOWED_ORIGINS có http://127.0.0.1:5173 |
| Parser | SUPABASE_URL, SUPABASE_SECRET_KEY; RABBITMQ_URL hoặc SPRING_RABBITMQ_*; S3_BUCKET/REGION/ACCESS_KEY/SECRET_KEY; GOOGLE_AI_API_KEY/MODEL; INTERNAL_API_TOKEN; CELERY_TASK_QUEUE=document-parser.jobs |
| Frontend | Không cần secret; Vite proxy /auth và /api tới Gateway 3000 |

Dùng nhất quán **127.0.0.1** để cookie không đổi host. Parser worker không cần Redis result backend. Dòng `file cv= ...` không phải env hợp lệ: bỏ hoặc đổi thành comment; key không chứa dấu cách.

## Khởi động sáu terminal

Mở mỗi terminal tại root `ai-cv-career-advisor`. Các Set-Location dưới đây tính từ root; giữ terminal chạy, Ctrl+C để dừng.

### 1. User Service — 3001

```powershell
Set-Location services/3.user-service
npm.cmd ci
npm.cmd run doctor
npm.cmd start
```

### 2. Workflow — 8002

```powershell
Set-Location services/2.workflow-orchestrator
$env:SERVER_PORT = '8002'
$env:ALLOWED_ORIGINS = 'http://127.0.0.1:5173,http://localhost:5173'
npm.cmd start
```

Launcher đọc JAVA_HOME/MAVEN_HOME hiện có. Nếu thiếu, đặt hai biến trỏ tới JDK 17/Maven đã cài. Workflow ghi trạng thái/history/retry/outbox trong Supabase và phát RabbitMQ; không chạy LLM.

### 3. Parser API/consumer — 8001

```powershell
Set-Location services/4.document_parser-service
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m uvicorn app.main:app --host 127.0.0.1 --port 8001
```

Chỉ tạo venv/cài dependencies lần đầu; lần sau activate rồi chạy uvicorn. API chạy cả request consumer, dispatcher/recovery và outbox relay. Swagger: http://127.0.0.1:8001/docs.

### 4. Parser worker

```powershell
Set-Location services/4.document_parser-service
.\.venv\Scripts\Activate.ps1
python -m celery -A app.workers.parse_worker.celery_app worker --loglevel=INFO --pool=solo --concurrency=1 --without-gossip --without-mingle --hostname=parser@%h
```

Windows dùng solo, xử lý từng job. Chưa đo tải 10 phiên. Restart cả API và worker sau cập nhật code; worker cũ trên queue celery không xử lý queue mới.

### 5. API Gateway — 3000

```powershell
Set-Location services/1.api-gateway
# Nếu chưa có .env: copy .env.example, điền SUPABASE_URL cùng project.
npm.cmd start
```

Gateway Node không có dependency npm ngoài; xác minh JWT qua JWKS, stream upload có giới hạn và forward cookie Auth. Bind loopback; không expose admin/internal API. Chưa có chat/WebSocket.

### 6. Frontend — 5173

```powershell
Set-Location frontend
npm.cmd ci
npm.cmd run dev
```

Mở **http://127.0.0.1:5173**. Service 5/6 không cần bật để xem JSON; Workflow có thể chuyển MATCHING rồi chờ. JSON hoàn tất không có nghĩa matching/advisor đã COMPLETED.

## Thao tác

1. Đăng nhập bằng tài khoản đã xác minh; nếu chưa có, đăng ký và nhập OTP email.
2. Workspace thật hiển thị **Upload CV và xem dữ liệu JSON**.
3. Chọn PDF/DOCX có text, không rỗng, ≤10 MB. PDF ảnh chưa có OCR.
4. Bấm **Upload và trích xuất**. Backend kiểm tra signature/size, upload S3 và đăng ký cvs; frontend tạo Workflow với requestId ổn định.
5. Xem trạng thái từ server. Parser COMPLETED thì JSON thật hiển thị; kiểm tra nội dung trước khi dùng.
6. Mạng lỗi: dùng **Kiểm tra kết quả** để polling lại, không tự upload lần nữa. Lỗi sau upload nhưng trước task: **Thử lại tạo workflow** giữ idempotency key. Chọn file mới tạo phiên mới.
7. Logout xóa kết quả khỏi bộ nhớ UI. Reload không lưu token/CV vào localStorage; màn hình chưa có khôi phục lịch sử CV. Dữ liệu cloud vẫn được lưu.

## Kiểm tra và khắc phục

```powershell
# Terminal khác, thư mục Parser, venv đã activate
python scripts/verify_runtime.py
Invoke-RestMethod http://127.0.0.1:8001/ready
Invoke-RestMethod http://127.0.0.1:3000/health
Invoke-RestMethod http://127.0.0.1:8002/actuator/health
```

| Lỗi | Cách xử lý |
| --- | --- |
| PGRST202 / Upload RPC health BLOCKED | Áp dụng Parser 003/004; chạy lại health SQL, chờ PostgREST reload |
| Worker heartbeat BLOCKED | Restart worker; kiểm tra queue document-parser.jobs và cùng broker/vhost |
| Gateway 502 | Kiểm tra User 3001, Parser 8001, Workflow 8002 và port mapping Gateway |
| 401 | Đăng nhập lại; kiểm tra cùng Supabase project/JWKS ES256/RS256 |
| Origin 403 | ALLOWED_ORIGINS Gateway/User/Workflow phải có http://127.0.0.1:5173 |
| Upload storage unavailable | Xác minh bucket/region/quyền PutObject, không chỉ HeadBucket/GetObject |
| FILE_INVALID / CV_FILE_TOO_LARGE | PDF/DOCX thật ≤10 MB; đổi extension không chuyển định dạng |
| Parser FAILED | Kiểm tra reason, file có text và quota/model Gemini; không fallback mock |

S3 và metadata không chung transaction: RPC timeout có thể đã commit nên không xóa object ngay. Key ổn định giúp thử lại an toàn. Object ứng viên mồ côi cần đối chiếu metadata để dọn; không xóa cả prefix cv chứa tài liệu hợp lệ.

## Kiểm chứng

Parser 78 PASS; Workflow 29 PASS/3 SKIPPED; User 23 PASS; Gateway 4 PASS; frontend 12 unit tests PASS và build/typecheck PASS. Hai Edge browser tests dùng API mock, không phải cloud E2E. Probe cloud: bảng, Workflow/Parser/Upload RPC, broker/S3/Gemini PASS; worker queue mới còn BLOCKED. Local User 3001, Workflow 8002 và frontend 5173 đang có process; Gateway 3000 và Parser API 8001 chưa chạy. Chưa nghiệm thu browser với cloud thật. Restart các process cũ để nạp code mới.

Test commands: Parser `python -m pytest -q -p no:cacheprovider`; Workflow/User/Gateway `npm.cmd test`; frontend `npm.cmd test`, `npm.cmd run build`, `npm.cmd run test:e2e` (Edge đã cài, preview port 5174).
