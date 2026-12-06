# Workflow Orchestrator — Service 2

Matching v2: POST `/internal/workflows/matches` với JWT, requestId/cvRevisionId và
jdRevisionId hoặc referenceId đã xác nhận. Triển khai Workflow005/006 cùng Matcher
migrations, khởi động lại Service2; xem [Service5 runbook](../5.matching_gap-analysis/README.md).

## Real upload/JSON flow (2026-10-07)

See [complete local runbook](../../LOCAL_DEMO_README.md). Authenticated UI now uses real Gateway/User/Workflow/Parser APIs; public samples remain labeled. Apply Parser migrations 003/004, restart API/worker, and verify readiness before demo. Historical test/dependency notes below are not the latest deployment status.


## Runtime update ? 2026-10-07

Latest verification supersedes historical dependency/test results below: Parser **70 PASS**, Workflow **27 PASS / 3 SKIPPED**. Cloud lacks workflow_outbox; Parser requires migration 003 (health contractVersion 2) and a restarted worker on document-parser.jobs. Workflow requires migrations 003/004. Cloud migrations and E2E are not completed. See [fix report and rollout steps](../../workflow-parser-fix-report.md).


Hướng dẫn dành cho người mới chạy Service 2 trên Windows/PowerShell, dùng Supabase, AWS ElastiCache và Amazon MQ. Service viết bằng Java 17/Spring Boot; `npm start` là launcher chạy Maven.

## 1. Service này làm gì?

Service 2 nhận yêu cầu phân tích một CV, điều phối Document Parser và Matching/Gap Analysis qua RabbitMQ, lưu trạng thái, lịch sử, retry và thông báo vào Supabase qua HTTP/RPC.

Luồng thành công:

```text
Client → Service 2 → RabbitMQ → Parser
                            ← cv.parsed
                  → RabbitMQ → Matcher
                            ← career.matched
                  → COMPLETED + thông báo
```

Service 2 không có giao diện riêng và không tự chạy Parser/Matcher. Để thử toàn bộ luồng, hai service đó cùng worker tương ứng phải chạy, dùng đúng broker/vhost/exchange và truy cập được file CV.

## 2. Chuẩn bị công cụ

| Công cụ | Yêu cầu | Lệnh kiểm tra |
| --- | --- | --- |
| Node.js | 20 trở lên | `node --version`, `npm --version` |
| Java JDK | 17 | `java -version` |
| Maven | 3.9.x phù hợp dự án | `mvn -version` |
| AWS CLI | v2, khi dùng Redis IAM local | `aws --version` |
| Postman | Gửi request kiểm tra | Mở ứng dụng |

Cài công cụ còn thiếu rồi mở lại terminal để cập nhật PATH. `mvn -version` phải hiển thị Java 17. Nếu Maven/JDK chưa có trong PATH, đặt `JAVA_HOME` và `MAVEN_HOME` trong `.env`: trỏ tới thư mục cài đặt, không trỏ vào `bin`.

Không cần `npm install` cho Service 2 vì launcher không có dependency npm. Maven tải các dependency Java ở lần chạy đầu nên cần Internet.

## 3. Tạo cấu hình .env

Chạy từ root repository:

```powershell
Set-Location services/2.workflow-orchestrator
if (-not (Test-Path .env)) {
  Copy-Item .env.example .env
}
```

Giữ nguyên file đã cấu hình. Tham khảo [.env.example](.env.example); không copy đè lên credentials hiện có.

Spring đọc `.env` như Java properties khi chạy từ thư mục service:

- Mỗi biến chỉ xuất hiện một lần, không bọc giá trị bằng dấu nháy.
- Dùng `/` cho đường dẫn Windows, ví dụ `JAVA_HOME=C:/Tools/jdk-17`.
- Biến môi trường của terminal có thể ghi đè file. Sửa `.env` xong cần restart service.
- Không commit `.env`, token, AWS secret hoặc CV thật.

### Supabase và xác thực

| Biến | Cách điền |
| --- | --- |
| `SUPABASE_URL` | Origin project, ví dụ `https://your-project.supabase.co`; không thêm `/rest/v1` |
| `SUPABASE_SECRET_KEY` | Backend secret key của cùng project; lấy từ Settings → API Keys |
| `SUPABASE_TIMEOUT_MS` | Timeout HTTP, mặc định `10000` |
| `SUPABASE_JWKS_URL` | Tùy chọn; mặc định suy ra từ SUPABASE_URL/auth/v1/.well-known/jwks.json |
| `ADMIN_USER_IDS` | UUID tài khoản Supabase được cấp quyền admin, phân cách dấu phẩy; bỏ trống nếu chưa cần admin |
| `ALLOWED_ORIGINS` | Origin frontend, ví dụ `http://localhost:5173`; nhiều origin phân cách dấu phẩy |

Backend key dùng cho truy cập database. JWT `accessToken` của người đăng nhập dùng trong header Authorization của request tới Service 2. Hai giá trị có mục đích khác nhau; không cần đặt accessToken trong `.env`.

JWT được kiểm tra bằng JWKS ES256/RS256, issuer, audience và hạn dùng. `JWT_SECRET` HMAC cũ không còn là cấu hình xác thực của Service 2.

### Amazon MQ / RabbitMQ

```properties
SPRING_RABBITMQ_HOST=your-broker.mq.us-east-1.on.aws
SPRING_RABBITMQ_PORT=5671
SPRING_RABBITMQ_USERNAME=your-broker-user
SPRING_RABBITMQ_PASSWORD=your-broker-password
SPRING_RABBITMQ_VIRTUAL_HOST=/
SPRING_RABBITMQ_SSL_ENABLED=true
PARSER_EXCHANGE=document_parsing
MATCHER_EXCHANGE=career_matching
```

HOST chỉ là hostname; không chứa `amqps://`, đường dẫn hoặc `:5671`. Username/password là tài khoản RabbitMQ của broker, không phải AWS access key. Port 5671 là AMQPS; port giao diện Management dùng để quản lý/Postman event test là endpoint riêng.

Service khai báo queues/exchanges lúc kết nối, nên tài khoản broker cần quyền configure/read/write tương ứng.

### AWS Redis / Valkey IAM trên máy local

```properties
REDIS_HOST=your-cache.public.serverless.use1.cache.amazonaws.com
REDIS_PORT=6379
REDIS_TLS=true
REDIS_IAM_ENABLED=true
REDIS_USERNAME=default.iam-user
REDIS_CACHE_NAME=your-cache-name
AWS_REGION=us-east-1
AWS_PROFILE=workflow-dev
```

REDIS_HOST không chứa scheme hoặc port. REDIS_CACHE_NAME là tên cache trong AWS Console, không phải endpoint. REDIS_USERNAME phải đúng IAM-enabled ElastiCache user đã gắn vào user group của cache.

Cấu hình profile một lần bằng AWS CLI:

```powershell
aws configure --profile workflow-dev
aws sts get-caller-identity --profile workflow-dev
```

Nhập access key/secret của IAM user local tại CLI, region tương ứng cache và output `json`. Kiểm tra ARN trả về đúng IAM user. Lệnh STS chỉ xác nhận AWS credentials; chưa chứng minh quyền Redis.

IAM principal cần `elasticache:Connect` trên cả ARN cache và ARN ElastiCache user. Service tự ký token ngắn hạn khi tạo kết nối; không điền IAM token cố định vào REDIS_PASSWORD. Cache phải có kết nối mạng khả dụng từ máy local.

Nếu dùng Redis local/password thay vì IAM:

```properties
REDIS_HOST=localhost
REDIS_PORT=6379
REDIS_IAM_ENABLED=false
REDIS_TLS=false
REDIS_USERNAME=
REDIS_PASSWORD=
```

Chỉ dùng TLS=false với Redis local không bật TLS; giữ TLS=true cho cache AWS đang cấu hình.

### Port và công cụ chạy

```properties
SERVER_PORT=8002
JAVA_HOME=C:/Tools/jdk-17
MAVEN_HOME=C:/Tools/apache-maven-3.9.6
```

Các đường dẫn trên là mẫu; thay bằng đường dẫn thật. Port mặc định8002. Launcher đọc JAVA_HOME/MAVEN_HOME/AWS_PROFILE/AWS_REGION/SERVER_PORT từ .env, rồi chạy Spring Boot trong đúng thư mục.

## 4. Chuẩn bị Supabase database

Service không tự chạy migration khi khởi động. Mở Supabase SQL Editor, paste và chạy **toàn bộ file** theo thứ tự phù hợp.

### Project chưa có các bảng workflow

1. Tạo schema CV của Parser trước; runtime cần bảng `public.cvs`.
2. Chạy [001 — bảng workflow](supabase/migrations/202610060001_create_workflow_tables.sql).
3. Chạy [002 — RPC create/transition](supabase/migrations/202610060002_workflow_rpc.sql).
4. Chạy [003 — runtime/outbox](supabase/migrations/202610070003_runtime_outbox.sql).

001 chỉ tạo bảng Service 2, không tạo bảng CV hoặc Supabase Auth.

### Project đã có bảng từ data.sql hoặc migration cũ

Không chạy lại001 vì bảng đã tồn tại. Đối chiếu [hướng dẫn database](architecture/supabase-database-setup.md), đồng bộ cột/default/constraint/quyền trước, rồi áp dụng RPC002 và runtime003.

Các điểm cần có:

- `workflows.id` là khóa; API/event gọi khóa này là `taskId`.
- Histories/retries/notifications dùng cột `task_id`.
- Status: QUEUED/PROCESSING/DONE/FAILED/CANCELLED.
- Notification type cho phép SYSTEM_ALERT và các type nghiệp vụ trong schema.
- Backend service_role có quyền bảng/sequence và EXECUTE RPC.
- Runtime003 tạo `workflow_outbox`, retry/notification/outbox triggers và RPC `workflow_delete_user`.

003 loại bỏ trigger audit legacy dùng log_workflow_state_change, bỏ FK user legacy ở workflows/notifications và diễn giải timestamp không timezone cũ là UTC. Kiểm tra ý nghĩa timestamp dữ liệu cũ trước khi áp dụng. Trigger mới ghi retry/notification/command cùng transaction chuyển trạng thái.

Kiểm tra sau migration:

```sql
SELECT to_regclass('public.workflow_outbox') AS outbox_table;

SELECT routine_name
FROM information_schema.routines
WHERE routine_schema = 'public'
  AND routine_name IN (
    'workflow_create', 'workflow_transition', 'workflow_delete_user'
  );
```

Outbox_table phải khác NULL; danh sách phải có cả ba RPC. Dùng API health và testcase ghi để xác nhận quyền backend; SQL Editor chạy quyền khác với service.

## 5. Chuẩn bị Parser, Matcher và CV

| Thành phần | Cấu hình phải thống nhất |
| --- | --- |
| Service 2 và Parser | DIRECT exchange `document_parsing`; Parser đặt `RABBITMQ_EXCHANGE=document_parsing` rồi restart API/worker |
| Service 2 và Matcher | DIRECT exchange `career_matching` |
| Tất cả | Cùng broker/vhost, đúng credentials và TLS |
| CV | ID/user_id/file metadata nhất quán giữa Supabase, Parser và Matcher |

Giữ `workflow-exchange` TOPIC có sẵn. Không đổi exchange đó sang DIRECT: broker sẽ báo PRECONDITION_FAILED nếu khai báo cùng tên khác loại.

Routing đang dùng:

| Luồng | Routing key |
| --- | --- |
| Yêu cầu parse | cv.parse.requested |
| Kết quả parse | cv.parsed / cv.parse.failed |
| Yêu cầu matching | match.requested |
| Kết quả matching | career.matched / match.failed |

Trước request đầu tiên, cần bản ghi `public.cvs` có `id`, `user_id`, `file_url`, `file_type`, `deleted_at`. User_id phải bằng UUID `user.id` của người đăng nhập và deleted_at phải NULL. Dùng luồng upload/metadata của Parser; Service 2 không có endpoint upload CV.

File URL phải truy cập được từ Parser, kể cả khi Parser chạy máy khác/EC2. URL localhost trên máy bạn hoặc URL ký đã hết hạn có thể làm parse lỗi. Dữ liệu seed có file URL giả chỉ kiểm tra được schema, không chứng minh phân tích thành công.

## 6. Khởi động và kiểm tra health

Trong thư mục Service 2:

```powershell
npm start
```

Giữ terminal mở. Dừng bằng Ctrl+C. Nếu đổi port/config, dừng và chạy lại.

Terminal khác:

```powershell
Invoke-RestMethod http://localhost:8002/actuator/health
```

Kỳ vọng HTTP200 với `status: UP`. HTTP503/DOWN nghĩa là một phụ thuộc chưa sẵn sàng; kiểm tra log service và bảng outbox/quyền/key/network. Health UP không chứng minh Parser/Matcher đã hoàn tất một CV.

Chi tiết health và actuator khác được giới hạn theo quyền admin. Service không chạy được thì kiểm tra Maven/JDK, lỗi port hoặc config trong terminal trước.

## 7. Request đầu tiên bằng Postman

### Tạo environment

| Biến | Giá trị |
| --- | --- |
| baseUrl | http://localhost:8002 |
| userServiceUrl | URL User Service đang chạy, ví dụ http://localhost:3001 |
| accessToken | Điền sau đăng nhập |
| cvId | ID CV thử thuộc người đăng nhập |
| taskId | Điền sau tạo workflow |

### Lấy accessToken

User Service phải chạy và đã thiết lập Supabase Auth/profile. Gửi:

- POST `{{userServiceUrl}}/auth/login`.
- Header `Content-Type: application/json`.
- Header `X-CSRF-Protection: 1`.
- Nếu gửi Origin, dùng origin trong ALLOWED_ORIGINS của User Service.

Body:

```json
{
  "email": "your-test-account@example.com",
  "password": "your-test-account-password"
}
```

Lấy trường `accessToken` trong JSON response thành công và lưu environment. Token hết hạn thì đăng nhập/refresh lại theo [hướng dẫn User Service](../3.user-service/docs/supabase-setup.md). Không dùng refresh cookie làm Bearer token.

### Tạo workflow

- POST `{{baseUrl}}/internal/workflows`.
- Authorization → Bearer Token → `{{accessToken}}`.
- Body → raw → JSON:

```json
{
  "cvId": "{{cvId}}"
}
```

Kỳ vọng HTTP201, `success: true`, `data.taskId` và trạng thái PARSING. Sao chép data.taskId vào environment. Các trường thời gian/progress/retry cũng được trả về.

Có thể dùng Postman Post-response script:

```javascript
pm.test("Workflow created", () => pm.response.to.have.status(201));
const body = pm.response.json();
if (body.success && body.data?.taskId) {
  pm.environment.set("taskId", body.data.taskId);
}
```

### Theo dõi tiến trình

Dùng cùng Bearer token:

```text
GET {{baseUrl}}/internal/workflows/{{taskId}}
GET {{baseUrl}}/internal/workflows/{{taskId}}/history
GET {{baseUrl}}/internal/workflows/{{taskId}}/retries
```

Luồng hoàn thành: PENDING → PARSING → MATCHING → ANALYZING_GAP → COMPLETED; status DONE. History có INIT/START/PARSE_SUCCESS/MATCH_SUCCESS/GAP_SUCCESS. Matcher completion ghi hai bước matching/gap trong một RPC, nên ANALYZING_GAP không nhất thiết thấy qua polling.

DB có notification GAP_ANALYZED khi hoàn tất. Đây là thông báo workflow; kết quả phân tích chi tiết thuộc Parser/Matcher.

## 8. API tham khảo

Các API dưới đây dùng Bearer token. `{id}` là taskId. Pagination page bắt đầu0, size từ1 đến100.

| Method | Endpoint | Mục đích |
| --- | --- | --- |
| GET | /internal/workflows?page=0&size=20 | Workflow của user |
| POST | /internal/workflows | Tạo, body cvId |
| GET | /internal/workflows/{id} | Trạng thái |
| GET | /internal/workflows/{id}/history | Lịch sử |
| GET | /internal/workflows/{id}/retries | Retry audit |
| POST | /internal/workflows/{id}/cancel | Hủy khi chưa terminal, không cần body |
| POST | /internal/workflows/{id}/retry | Retry khi RETRYING, không cần body |
| GET | /internal/admin/workflows?status=FAILED&page=0&size=20 | Admin lọc/danh sách |
| GET | /internal/admin/workflows/stats | Admin thống kê |
| POST | /internal/admin/workflows/{id}/force-retry | Admin retry từ FAILED |
| POST | /internal/admin/workflows/{id}/cancel | Admin hủy |

JWT thường không có quyền admin. Điền UUID đúng vào ADMIN_USER_IDS, restart Service 2 rồi dùng token của UUID đó. Chủ workflow/CV được kiểm tra ở backend dù backend key có quyền database cao.

## 9. Retry, recovery và WebSocket

Retry tự động tối đa3 lần mỗi chu kỳ, delay1/2/4 giây, budget5 phút. Người dùng retry thủ công chỉ khi RETRYING và còn budget. Admin force-retry từ FAILED mở chu kỳ mới, giữ retry audit trước. Recovery quét30 giây để tiếp tục workflow khi service restart.

State/history/retry/notification/outbox được ghi transaction qua RPC/trigger. Publisher đợi broker confirm rồi đánh dấu published_at. Crash giữa confirm và đánh dấu có thể gửi lại: giao nhận at least once.

WebSocket endpoint `/ws` dùng SockJS/STOMP. Client STOMP CONNECT gửi header `Authorization: Bearer <accessToken>`; mở WebSocket thường trong Postman chưa đủ để nhận notification nếu không thực hiện giao thức này.

Topics:

- `/topic/users/{userId}`: thông báo của đúng user.
- `/topic/workflows/{taskId}`: chủ workflow hoặc admin.
- `/topic/admin/alerts`: admin.

Client SEND tùy ý bị từ chối. Notification lưu DB trước; WebSocket là best effort nên dùng trạng thái API để đối chiếu khi mất kết nối.

## 10. Kiểm thử

```powershell
npm test
```

Mặc định live tests AWS bị bỏ qua. Bật kiểm tra thật trên cấu hình thử:

```powershell
$env:WORKFLOW_LIVE_TESTS = 'true'
npm test
Remove-Item Env:WORKFLOW_LIVE_TESTS
```

Live tests kết nối AWS và có thể khai báo topology RabbitMQ của ứng dụng. Dùng broker/vhost đã dành cho môi trường thử.

Đọc [kiểm tra runtime](docs/runtime-verification.md), [bộ testcase Postman](docs/postman-testcases.md) và [kết quả kiểm tra ngày2026-10-07](docs/runtime-test-results.md). Một số ghi chú cũ trong bộ testcase được thay thế bởi runtime-verification.

Checklist trước khi kết luận service hoạt động:

- Health UP và JWT/ownership đúng.
- CV thử đi tới DONE, history/notification đúng.
- CV lỗi retry rồi FAILED đúng giới hạn.
- Restart service/broker không mất command pending.
- User khác bị từ chối; admin chỉ thực hiện được thao tác đúng quyền.

## 11. Lỗi thường gặp

| Dấu hiệu | Kiểm tra/cách xử lý |
| --- | --- |
| npm start không tìm Maven/Java | JAVA_HOME/MAVEN_HOME/PATH; Maven dùng JDK17 |
| Address already in use | Service khác chiếm8002; dừng đúng tiến trình hoặc đổi SERVER_PORT |
| Invalid API key / Supabase401 | Key đúng project; biến trùng, quotes/khoảng trắng, process env ghi đè |
| PGRST202 | RPC thiếu/sai signature; chạy002/003 đúng thứ tự và reload schema |
| PGRST204/205 hoặc outbox chưa có | Cột/bảng thiếu/schema cache; đối chiếu migration |
| 23514 khi ghi | CHECK status/type hoặc history/transition không hợp lệ |
| 23503 | FK CV/task/user schema cũ; đối chiếu metadata và migration |
| API401 | Thiếu/hết hạn/sai JWT; token phải của cùng Supabase project |
| API403 | Sai ownership hoặc UUID chưa được cấp admin |
| CV not found404 | CV không tồn tại trong public.cvs hoặc đã deleted |
| RabbitMQ ACCESS_REFUSED | Broker user/password/vhost và quyền configure/read/write |
| PRECONDITION_FAILED exchange | Cùng tên nhưng khác loại; Parser dùng DIRECT document_parsing |
| Redis auth lỗi | Profile/region/cache-name/user/IAM policy và user group |
| Timeout/TLS lỗi | Endpoint/port/TLS và mạng/firewall; kiểm tra truy cập từ máy chạy service |
| Workflow đứng PARSING/MATCHING | Worker chưa chạy, routing khác, URL CV lỗi; xem log worker/outbox/queue |

Không in token hoặc toàn bộ .env khi gửi log chẩn đoán.

## 12. Khi chuyển lên EC2

Dùng IAM instance role có quyền cache/user cần thiết; bỏ AWS_PROFILE local để SDK dùng role. Không đưa access key hoặc đường dẫn JDK/Maven Windows vào image.

Giữ Supabase URL/key, RabbitMQ TLS và Redis TLS theo môi trường. Cấu hình mạng tới các endpoint, ALLOWED_ORIGINS theo frontend thật, port8002 sau gateway và quản lý secret bên ngoài Git. Launcher npm vẫn yêu cầu JDK/Maven; cách chạy JAR/Docker production cần đối chiếu cấu hình triển khai riêng.

## 13. Hiện trạng và giới hạn

Tại lần kiểm tra ngày2026-10-07: Java tests và Redis IAM PING/RabbitMQ AMQPS đã qua; migration003 đã kiểm tra cú pháp. Chưa xác nhận migration003 được áp dụng trên project thật và chưa chứng minh E2E sau migration với CV thử. Đây là mốc kiểm chứng, không phải khẳng định database hiện tại luôn thiếu migration.

Parser/Matcher chưa trả attempt ID: event muộn từ attempt cũ khi workflow ở cùng state có thể không phân biệt được. Cần đồng bộ attempt correlation trước khi tuyên bố chống trùng đầy đủ qua retry. Health/tests đơn lẻ không thay thế kiểm thử toàn luồng.

## Tài liệu liên quan

- [Quy tắc agent](AGENTS.md).
- [Hợp đồng workflow](architecture/02-workflow-orchestrator-contract.md).
- [Thiết lập Supabase](architecture/supabase-database-setup.md).
- [Runtime verification](docs/runtime-verification.md).
- [Postman testcases](docs/postman-testcases.md).

Lựa chọn tài liệu: README là hướng dẫn từ chuẩn bị tới request đầu tiên; testcase chi tiết giữ trong docs để người mới có đường đi rõ ràng và tránh sao chép toàn bộ bộ kiểm thử.
## Parser quota failure — 2026-10-12

Consumer nhận reason LLM_QUOTA_EXHAUSTED và ghi terminal failure qua một RPC/history transaction, không retry business khi quota ngày đã hết. DB error code giữ PARSER_ERROR; reason chi tiết nằm trong kết quả Parser. Reload service từ root bằng `./scripts/start-workflow.ps1 -Restart`. Không thêm migration cho đường xử lý quota. Xem [báo cáo](../../doc/parser-reliability-fix-report.md).

## Khởi động Service 2/4 — 2026-10-12

Dùng scripts/start-workflow.ps1 và scripts/start-parser.ps1 từ root để giữ tiến trình hiện có; không chạy thêm Maven/Uvicorn/Celery trên cùng cổng hoặc cùng hostname. Thêm -Restart hoặc -RestartApi -RestartWorker khi cần nạp cấu hình/code. Launcher kiểm tra owner cổng và worker hostname riêng; consumer RabbitMQ đóng connection kể cả cancellation trong initial connect. 104 Parser tests PASS, health Service2/4 và Parser ready HTTP200; không đo lại Gemini. Chi tiết doc/service-startup-fix.md.

## Gemini model access fix — 2026-10-12

HTTP404 LLM_UNAVAILABLE đã xác nhận model gemini-2.5-flash-lite không còn khả dụng cho tài khoản mới; GET metadata vẫn200 nên không chứng minh generateContent. Đổi model local/default/example sang gemini-3.1-flash-lite, giữ key/endpoint. HTTP404 reason LLM_MODEL_UNAVAILABLE không retry nội bộ; Workflow permanent failure để ngừng retry nghiệp vụ; UI thông báo dễ hiểu. Synthetic LlmClient schema/evidence PASS15,92s, chưa đạt dưới15s hoặc E2E. Parser105 PASS, Workflow31 PASS/3 SKIPPED. Xem doc/gemini-model-access-fix.md. Không thay quota/billing hoặc gửi CV thật.


## Admin — 2026-10-19

HTTP filter và CONNECT/SUBSCRIBE kiểm User-owner account state/role trực tuyến;
ADMIN_USER_IDS không cấp quyền vượt bảng User mới. Bổ sung
GET /internal/admin/workflow/stats và migration202610190008: chặn nguồn ngừng
cho workflow mới, replay/pinned giữ snapshot. Runbook: doc/admin-implementation.md
từ root; chưa cloud rollout.
