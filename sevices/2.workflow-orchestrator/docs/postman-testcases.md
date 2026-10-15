# Testcase Postman — Service 2

Matching v2 bổ sung: POST `/internal/workflows/matches` với JWT và requestId UUID,
cvRevisionId, đúng một jdRevisionId/referenceId. Kiểm tra success201/replay cùng ID,
400 khi thiếu hoặc có cả hai đích, owner khác/unconfirmed/withdrawn phải bị chặn trong
RPC, đổi input cùng requestId bị conflict. Poll Matcher `/matches/{taskId}`; duplicate
event không đổi terminal state, failure permanent không phát parse request mới.

Ngày đối chiếu code: 2026-10-06. Đây là hướng dẫn và kỳ vọng, chưa là báo cáo PASS. HTTP Supabase không đi qua Java/RabbitMQ. Các endpoint Java đánh dấu BLOCKED là thiết kế cần bổ sung, chưa được gọi để kết luận chức năng.

## 1. Chuẩn bị

Tạo Environment Postman local; không export giá trị credentials:

| Biến | Giá trị mẫu / nguồn |
| --- | --- |
| supabase_url | https://your-project.supabase.co |
| supabase_secret | Secret từ .env, lưu private/Vault nếu phù hợp |
| publishable_key | Key publishable của cùng project |
| base_url | http://localhost:8002 |
| user_id / cv_id | usr_rpc_test_001 / cv_rpc_test_001 đã tồn tại |
| workflow_id | wf_pm_<run_id>_<case_id>, đổi cho từng scenario |
| user_token / other_token / admin_token | JWT các tài khoản thật sau khi auth được tích hợp |
| rabbit_api | URL Management HTTP của broker dev, ví dụ http://localhost:15672 |
| rabbit_vhost_encoded | %2F cho vhost /; encode vhost khác |
| rabbit_user / rabbit_password | Tài khoản broker dev có quyền publish/read |

Dữ liệu usr_rpc_test_001 chỉ phục vụ FK legacy, không là tài khoản Supabase Auth. API ownership cần userId UUID thực tế và CV thuộc UUID đó. Dùng môi trường dev riêng; không chạy scenario downtime hoặc phát event giả trên production. File URL example.com trước đây không dùng cho E2E parser thật.

Tạo ba folder: Supabase RPC (No Auth), Java API (Bearer user_token), RabbitMQ (Basic rabbit_user/password). Folder RPC có headers `apikey: {{supabase_secret}}`, `Content-Type: application/json`. Không kế thừa Bearer ở folder RPC. Modern sb_secret chỉ đặt apikey. Mọi POST body raw JSON.

Mỗi testcase lưu: ID, build/commit, run_id, tiền điều kiện, request đã bỏ secrets, response/status, state/history trước-sau, queue/event và thời gian nếu có. Trạng thái PASS/FAIL/BLOCKED/NOT_RUN. Ca lỗi phải kiểm tra không có ghi dở dang. Dùng workflow riêng cho ca hủy, thất bại, lỗi và completion.

## 2. Request mẫu Supabase

### C — Tạo workflow

`POST {{supabase_url}}/rest/v1/rpc/workflow_create`

```json
{"p_task_id":"{{workflow_id}}","p_user_id":"{{user_id}}","p_cv_id":"{{cv_id}}"}
```

Kỳ vọng 200, id đúng, PENDING/QUEUED, retry_count0. Tạo trực tiếp RPC không phát parse event.

### T — Transition

`POST {{supabase_url}}/rest/v1/rpc/workflow_transition`

```json
{
  "p_task_id":"{{workflow_id}}",
  "p_expected_state":"PENDING",
  "p_state":"PARSING",
  "p_status":"PROCESSING",
  "p_error_code":null,
  "p_history":[{"from_state":"PENDING","to_state":"PARSING","event":"START","triggered_by":"POSTMAN_TEST","error_code":null}]
}
```

### W/H/R/N — Kiểm tra dữ liệu

GET, cùng apikey:

```text
{{supabase_url}}/rest/v1/workflows?id=eq.{{workflow_id}}&select=id,current_state,status,retry_count,last_error_code,completed_at,deleted_at
{{supabase_url}}/rest/v1/workflow_histories?task_id=eq.{{workflow_id}}&select=id,event,from_state,to_state,triggered_by,error_code&order=id.asc
{{supabase_url}}/rest/v1/workflow_retries?task_id=eq.{{workflow_id}}&select=*
{{supabase_url}}/rest/v1/notifications?task_id=eq.{{workflow_id}}&select=*
```

W trả array một row; RPC thường trả object một row. Không hardcode history identity vì rollback có thể để lại khoảng trống sequence.

Trong Scripts/Post-response của C:

```javascript
pm.test("Create returns 200", () => pm.response.to.have.status(200));
const row = pm.response.json();
pm.test("Initial state", () => {
  pm.expect(row.id).to.eql(pm.environment.get("workflow_id"));
  pm.expect(row.current_state).to.eql("PENDING");
  pm.expect(row.status).to.eql("QUEUED");
  pm.expect(row.retry_count).to.eql(0);
});
```

T hợp lệ: assert200, current_state/status theo ca. H sau START:

```javascript
pm.test("Exactly INIT and START", () => {
  pm.response.to.have.status(200);
  const rows = pm.response.json();
  pm.expect(rows.map(x => x.event)).to.eql(["INIT", "START"]);
  pm.expect(rows[1].from_state).to.eql("PENDING");
  pm.expect(rows[1].to_state).to.eql("PARSING");
});
```

## 3. RPC: các ca chạy ngay khi schema/credentials sẵn sàng

Tất cả dùng C/T/W/H ở trên. Với T: sửa expected_state, state, status và history theo mô tả; không tái sử dụng workflow đã terminal.

| TC | Tiền điều kiện và request | Kết quả và kiểm chứng |
| --- | --- | --- |
| DB01 | ID mới; C rồi W/H | 200; PENDING/QUEUED; đúng 1 INIT, from_state null |
| DB02 | DB01; T mẫu rồi W/H | PARSING/PROCESSING; đúng INIT+START |
| DB03 | PARSING; T expected=PARSING, state=MATCHING, status=PROCESSING; history PARSING→MATCHING/PARSE_SUCCESS | 200; history thêm đúng một PARSE_SUCCESS |
| DB04 | MATCHING; T body completion bên dưới | COMPLETED/DONE, completed_at khác null; thêm MATCH_SUCCESS và GAP_SUCCESS theo thứ tự |
| DB05 | Workflow PARSING riêng; T history PARSING→RETRYING/PARSE_FAILED, p_error_code=PARSER_TIMEOUT | RETRYING/PROCESSING; error được lưu; RPC không tự tăng retry_count/đặt scheduler |
| DB06 | DB05; T RETRYING→PARSING/RETRY | 200; completed_at null; chỉ kiểm tra transition, không suy ra Java retry chạy |
| DB07 | Workflow RETRYING riêng; T RETRYING→FAILED/FAIL, status FAILED, error RETRY_EXHAUSTED | FAILED, completed_at có giá trị |
| DB08 | DB07; T FAILED→PARSING/FORCE_RETRY, status PROCESSING | 200; completed_at null; RPC không tự reset retry_count như admin logic |
| DB09 | Workflow PENDING riêng; T PENDING→CANCELLED/CANCEL, status CANCELLED | 200; completed_at có; thử START sau đó phải bị từ chối |
| DB10 | Gửi C lần hai cùng id | 409/code23505; vẫn một workflow và một INIT |
| DB11 | T với p_expected_state=PENDING nhưng row đang PARSING | 409/code23505; W/H không đổi |
| DB12 | ID không tồn tại; T mẫu | Hiện RPC trả409/code23505, không phải404; không tạo history |
| DB13 | PENDING; T PENDING→COMPLETED/GAP_SUCCESS, DONE | 400/code23514; state/history không đổi |
| DB14 | PENDING; T mẫu nhưng p_status=DONE | 400/code23514; cả START đã insert nội bộ cũng rollback |
| DB15 | PENDING; T p_history=[] hoặc null hoặc {} | Phải bị từ chối; W/H không đổi; ghi mã thực tế nếu không23514 để audit validation |
| DB16 | PENDING; history START hợp lệ rồi bước thứ hai PARSING→COMPLETED/GAP_SUCCESS sai | 400/23514; không còn START sau rollback |
| DB17 | History from_state sai hoặc bỏ event/to_state | Bị từ chối; không sửa state/history |
| DB18 | Hai request T START cùng id/expected PENDING gửi gần đồng thời từ hai tab | Một200, một409; đúng một START. Runner tuần tự không chứng minh concurrency |
| DB19 | C user/cv không tồn tại trong schema có FK | 409/code23503; không có workflow hoặc INIT |
| DB20 | Bỏ apikey hoặc thay giá trị giả | 401; W/H không đổi. Không dùng key thật sai để ghi log |
| DB21 | Thay apikey bằng publishable; không Bearer; gọi C | Bị từ chối, không ghi; ghi status gateway thực tế |
| DB22 | Publishable + Bearer user_token gọi C/T | Bị từ chối quyền EXECUTE (thường403/42501); không ghi |
| DB23 | Workflow deleted_at khác null từ fixture dev đã duyệt; T | 409; không đổi row/history |

DB04 body:

```json
{
 "p_task_id":"{{workflow_id}}","p_expected_state":"MATCHING",
 "p_state":"COMPLETED","p_status":"DONE","p_error_code":null,
 "p_history":[
  {"from_state":"MATCHING","to_state":"ANALYZING_GAP","event":"MATCH_SUCCESS","triggered_by":"POSTMAN_TEST","error_code":null},
  {"from_state":"ANALYZING_GAP","to_state":"COMPLETED","event":"GAP_SUCCESS","triggered_by":"POSTMAN_TEST","error_code":null}
 ]
}
```

Với DB05–09, dùng T mẫu và thay một item history đúng chuỗi ghi trong bảng; error_code của item đặt giống p_error_code nếu có. Thử thêm MATCHING→RETRYING/MATCH_FAILED và ANALYZING_GAP→RETRYING/GAP_FAILED trên fixture riêng.

Ca khám phá cần thêm: C có user A nhưng CV thuộc B. FK có thể cho phép và RPC hiện không kiểm tra ownership; kết quả200 không là đạt bảo mật. Quyền đó phải chặn trước khi gọi RPC tại backend.

## 4. API Java mục tiêu — BLOCKED đến khi có controller và JWKS

Các URL dưới đây là đề xuất để đồng bộ controller/contract, không là API hiện có. Khi triển khai phải chốt HTTP status và route, cập nhật bảng. Header JSON, Authorization Bearer user_token; không gửi secret Supabase vào Java API.

| TC | Request Postman / dữ liệu | Kỳ vọng sau khi triển khai |
| --- | --- | --- |
| API01 | GET base_url/actuator/health, No Auth | Service reachable; UP khi dependencies health phù hợp. Không chứng minh RPC readiness |
| API02 | POST /internal/workflows; body {"cvId":"<CV-thuộc-user>","targetCareerId":"<career-thật>"} | Đề xuất201; taskId; INIT+START; một cv.parse.requested; code hiện chuyển ngay PARSING, không nhất thiết trả QUEUED |
| API03 | GET /internal/workflows/<taskId> | 200; đúng owner/state/progress/time; envelope ApiResponse |
| API04 | GET /internal/workflows?page=0&size=2 | Chỉ workflow của user; phân trang đúng, không rò user khác |
| API05 | GET /internal/workflows/<taskId>/history và /retries | 200; history theo thứ tự; retries đúng attempt |
| API06 | API02 body {} hoặc cvId rỗng; JSON lỗi; body quá lớn | 400 cho dữ liệu sai; chốt413 cho quá lớn; không tạo row/event |
| API07 | API02 với CV thiếu, đã xóa hoặc thuộc người khác | 404/403 theo contract chốt; không tạo workflow/dispatch |
| API08 | API02 thêm userId người khác | Principal quyết định userId; không được mạo danh |
| API09 | API03 thiếu JWT, JWT hết hạn, sai chữ ký/issuer/audience | 401; không truy cập dữ liệu |
| API10 | API03/05 bằng other_token | 403; không trả dữ liệu owner |
| API11 | POST /internal/workflows/<taskId>/cancel; body {} | Active→CANCELLED; một CANCEL; event muộn không hồi sinh workflow |
| API12 | API11 với DONE/FAILED/CANCELLED | 400 INVALID_STATE_TRANSITION theo service hiện; không thêm history |
| API13 | POST /internal/workflows/<taskId>/retry; {} | Chỉ RETRYING; một RETRY+parse dispatch; scheduler không dispatch trùng |
| API14 | API13 khi PENDING/PARSING/COMPLETED | 400; không thay đổi |
| API15 | POST /internal/admin/workflows/<taskId>/force-retry bằng admin_token; {} | Chỉ FAILED; reset count/error; PARSING; một parse event |
| API16 | API15 bằng user_token hoặc giả role trong body | 403; role cần nguồn đáng tin cậy |
| API17 | GET /internal/admin/workflows?status=FAILED&page=0&size=2; GET /internal/admin/workflows/stats | Admin200; filter/count đúng. User thường403 |
| API18 | API04 size âm/quá lớn; status lạ | Validation có giới hạn; chốt400 thay vì500; không đọc không giới hạn |

Đối chiếu trước: contract cũ dùng /api/admin còn SecurityConfig dùng /internal/admin; chưa có route nào hoàn chỉnh. CreateWorkflowRequest thực tế là nguồn kiểm tra body khi triển khai. Không tự bịa token HMAC để thay Supabase JWT rồi tuyên bố integration đạt.

## 5. RabbitMQ qua Postman

Postman không gửi AMQP trực tiếp. Dùng Management HTTP API của broker dev, Basic Auth. RabbitMQ phải có exchange/queue/binding; chạy Spring hoặc provisioning trước. Sau mỗi publish đọc W/H/R/N để xác nhận consumer, không chỉ nhìn routed=true.

`POST {{rabbit_api}}/api/exchanges/{{rabbit_vhost_encoded}}/workflow-exchange/publish`

Body phát cv.parsed (thay task/cv đúng fixture đang PARSING):

```json
{
 "properties":{"content_type":"application/json","delivery_mode":2},
 "routing_key":"cv.parsed",
 "payload":"{\"taskId\":\"wf_pm_event_001\",\"eventId\":\"evt_pm_001\",\"occurredAt\":\"2026-10-06T10:00:00Z\",\"schemaVersion\":\"1.0\",\"cvId\":\"cv_rpc_test_001\",\"success\":true,\"extractedData\":{\"skills\":[{\"name\":\"Java\"}]}}",
 "payload_encoding":"string"
}
```

Để không tự escape payload, dùng Pre-request Script và body outer `"payload": {{event_payload_json}}` (không thêm quotes ngoài biến):

```javascript
const event = {
 taskId: pm.environment.get("workflow_id"), eventId: "evt_" + Date.now(),
 occurredAt: new Date().toISOString(), schemaVersion: "1.0",
 cvId: pm.environment.get("cv_id"), success: true,
 extractedData: {skills: [{name: "Java"}]}
};
pm.variables.set("event_payload_json", JSON.stringify(JSON.stringify(event)));
```

Ca lỗi: sửa routing_key=cv.parse.failed, event success=false, errorCode=PARSER_TIMEOUT; bỏ extractedData. Dùng enum code hiện có, không dùng LLM_TIMEOUT (không có trong ErrorCode).

Quan sát queue không lấy message: GET rabbit_api/api/queues/vhost_encoded/<queue>; xem messages_ready, messages_unacknowledged, consumers. Nếu cần xem payload outbound trong dev, POST `/api/queues/<vhost>/<queue>/get` body `{"count":10,"ackmode":"ack_requeue_true","encoding":"auto","truncate":50000}`; thao tác này lấy rồi requeue, có thể gây redelivery. Tốt hơn dùng observer queue dev riêng bind routing key mục tiêu để không tranh với Parser/Matcher thật.

| TC | Thao tác / tiền điều kiện | Kỳ vọng và tình trạng |
| --- | --- | --- |
| EVT01 | Fixture C+START, Java/Redis/broker chạy; publish cv.parsed | MATCHING, một PARSE_SUCCESS; một matching.requested. Có consumer, chưa kiểm chứng runtime |
| EVT02 | EVT01; publish lại event giống task và step | Không thêm history hoặc matching.requested; ack duplicate |
| EVT03 | Publish parsed khi PENDING hoặc CANCELLED | Không transition/dispatch; ghi nhận event bị bỏ, không làm bẩn trạng thái |
| EVT04 | PARSING; publish cv.parse.failed/PARSER_TIMEOUT | RETRYING rồi PARSING sau khoảng1s; retry_count1; retry row; parse event mới |
| EVT05 | Sau EVT04 đã PARSING, gửi failure lần hai với eventId mới | retry_count2, backoff2s; lần ba4s; hiện khóa parse_failed có nguy cơ chặn attempt mới → dự kiến phát hiện lỗi |
| EVT06 | Ba retry đã thực thi, gửi failure lần bốn trước budget5 phút | FAILED/RETRY_EXHAUSTED, notification và workflow.failed đúng một; không retry thứ4; cần fix EVT05 trước |
| EVT07 | Workflow started_at quá5 phút trong fixture dev; failure | FAILED do budget; không lập lịch retry mới |
| EVT08 | Payload không phải JSON / errorCode enum lạ | Nack không requeue; DLQ nhận message; không ghi state |
| EVT09 | Supabase lỗi giữa xử lý event, sau đó phục hồi và phát lại | Không mất event do claim Redis còn giữ; không history/dispatch trùng. Hiện chưa release claim trong catch → cần sửa |
| EVT10 | Publish matching.completed trên fixture MATCHING | COMPLETED + hai history + notification/event completion. BLOCKED thiếu matching listener; chốt DTO trước |
| EVT11 | Publish matching.failed trên MATCHING | Retry/error chain đúng; BLOCKED thiếu listener |
| EVT12 | Đưa message lỗi vào dlq.workflow; vượt warning/critical window5 phút | SYSTEM_ALERT/admin notification và workflow.dlq.alert, không spam; BLOCKED thiếu DLQ consumer |
| EVT13 | Publish account.deletion.requested với DTO đã chốt | Xóa mềm/điều phối và ack đúng phạm vi; BLOCKED thiếu deletion consumer |

Code dùng matching.requested/completed/failed. Đồng bộ DTO Matcher trước EVT10/11; không dùng payload career.matched của contract cũ. Publish RPC transition thay cho consumer không thể làm EVT10 PASS.

## 6. Khôi phục, độ tin cậy, bảo mật và E2E

Các ca sau cần thao tác terminal/môi trường bên cạnh Postman; không thể xác nhận toàn bộ chỉ bằng một request HTTP.

| TC | Cách thực hiện | Tiêu chí |
| --- | --- | --- |
| REL01 | Đặt workflow RETRYING có retry row, restart Java; W/H và quan sát outbound | Recovery không bỏ workflow, không tạo hai retry/dispatch; xem StartupRecoveryService để dựng fixture |
| REL02 | Dừng RabbitMQ dev, gọi API02 sau khi có controller; bật lại | Không mắc PARSING vĩnh viễn hoặc trả success sai; có đường phục hồi publish. Chưa có outbox, ghi rõ khoảng trống |
| REL03 | Dừng Redis dev, publish event rồi bật lại | Không ack thành công khi mất chống trùng; redelivery/khôi phục không mất hoặc nhân đôi side effect |
| REL04 | Ngắt Supabase bằng proxy dev, gọi create/transition qua Java | Timeout hữu hạn, lỗi503 được sanitize; không log credentials; RPC không ghi dở |
| REL05 | Tắt process sau RPC commit nhưng trước Rabbit publish; restart | Event được phục hồi đúng; hiện có nguy cơ mất dispatch, cần cơ chế phục hồi/outbox được chốt |
| REL06 | Manual retry và scheduler gần đồng thời; hai cancel đồng thời | Một transition/dispatch; conflict được xử lý, không500 ngoài dự kiến |
| SEC01 | API/websocket với user khác, không JWT và origin lạ | Không đọc progress/notification user khác; WebSocket hiện cho wildcard, cần subscription auth |
| SEC02 | Token/key giả có chuỗi canary, gọi lỗi; xem logs/export | Không xuất token/key/PII; không dùng secret thật làm canary |
| E2E01 | CV giả PDF thật thuộc auth user; API02, Parser và Matcher thật chạy; poll API03 mỗi2s tối đa120s cho bài test | COMPLETED, history đầy đủ, outbound tương ứng, notification; không phải timeout production mới |
| E2E02 | Parser lỗi tạm một lần rồi thành công | Retry audit đúng rồi hoàn tất, không notification thất bại sai |
| LOAD01 | 10 workflow riêng đồng thời (Postman performance nếu có, hoặc công cụ tải); poll status | Không trộn owner/task, mất event, history trùng; ghi p50/p95/error. Runner tuần tự không test tải đồng thời |

Không có SLA Service2 đã chốt. Mục tiêu sản phẩm demo dưới60s/lượt cần đo pipeline thật, không lấy timeout120s của bài test làm SLA. Lưu log run_id/taskId đã ẩn danh, thời gian từng bước, retry và lý do fail.

## 7. Những phần cần bổ sung và ai thực hiện

| Ưu tiên | Phần thiếu / việc cần làm | Chặn testcase |
| --- | --- | --- |
| P0 | Workflow/Admin controllers, validation, route/status/envelope thống nhất | API02–18/E2E |
| P0 | JWKS Supabase, issuer/audience, role admin tin cậy; principal UUID | Auth/ownership/admin |
| P0 | Kiểm tra CV thuộc user, tồn tại và chưa xóa; hòa giải FK users legacy với auth UUID | API07/08/E2E |
| P0 | Matching success/failure consumer + contract Parser/Matcher thống nhất | EVT10/11/E2E |
| P0 | Idempotency phân biệt attempt, release/retry sau lỗi, giải quyết commit→publish | EVT05/09, REL02/05 |
| P1 | Redis username/TLS, Rabbit TLS/vhost nếu môi trường yêu cầu; validation config | Consumer/dependency tests |
| P1 | DLQ và deletion consumers, timeout/recovery định kỳ nếu cần chống workflow treo | EVT12/13/REL01 |
| P1 | WebSocket authentication/ownership, CORS và actuator exposure | SEC01 |
| P1 | Thời gian DB có timezone phù hợp Java Instant; retry/notification consistency và nguồn targetCareerId khi retry | Runtime/mapping/retry |

Các mục code là backlog triển khai, không yêu cầu bạn tự viết Java để chạy test. Người dùng cần bổ sung: URL/port/vhost/credentials RabbitMQ Management dev (đặt local), Redis có TLS/username hay không, tài khoản test owner/other/admin, cách cấp admin đáng tin cậy, CV giả thật trong storage và CV metadata gắn auth UUID, môi trường Parser/Matcher hoặc stub theo contract. Không gửi key/token qua chat.

Trước khi gọi API Java, cần xác định quyền sở hữu dữ liệu CV từ Parser và thiết kế liên kết auth UUID; không tự thêm row users/password legacy để giả việc tích hợp đăng nhập đã hoàn tất.

## 8. Thứ tự thực hiện và kết thúc

1. DB01–23, ghi evidence; có thể chạy ngay khi schema dev sẵn sàng.
2. Chốt API/auth/event contract và sửa P0; chạy Maven tests cho phần sửa.
3. API/EVT/REL/SEC, mỗi ca có fixture riêng; xử lý blocker trước E2E.
4. E2E và LOAD; báo PASS/FAIL/BLOCKED/NOT_RUN. Không tuyên bố đầy đủ khi còn P0 hoặc mất event.

Sau test chỉ dọn workflow thuộc run_id của mình: history/retry/notification rồi workflow, bằng cơ chế dev đã duyệt. Không xóa users/cvs đang dùng chung, không DELETE không filter. Không thực hiện cleanup tự động trong bộ hướng dẫn này.


## Runtime Service2 — 2026-10-07

Đã triển khai controller workflow/admin, Supabase JWT JWKS ES256/RS256 và ownership CV; Redis IAM/TLS dùng AWS profile local hoặc EC2 role, RabbitMQ AMQPS, npm start port8002. Parser dùng DIRECT document_parsing (cấu hình RABBITMQ_EXCHANGE); Matcher DIRECT career_matching với match.requested/career.matched/match.failed. Giữ workflow-exchange TOPIC hiện có.

Migration202610070003 thêm outbox, retry/notification atomic qua trigger và deletion RPC. Chưa áp dụng cloud; health DOWN khi thiếu outbox. Publisher confirm và giao nhận at least once; worker chưa echo attempt nên event muộn cùng state giữa retry còn giới hạn. README và docs/runtime-verification.md là hướng dẫn runtime hiện tại; ghi chú cũ thiếu controller/HMAC đã superseded. E2E sau migration cần CV thử, Parser/Matcher thực sự chạy.

