# Quy tắc agent — Workflow Orchestrator

## Bắt đầu nhiệm vụ

Tuân theo AGENTS.md ở root. Đọc toàn bộ `../../.agents/learning/cv-jd-agent-context.md` trước khi sửa code; đường dẫn thực tế là `.agents`, dù hướng dẫn root cũ ghi `.agent`. Đọc `README.md`, `docs/postman-testcases.md`, hợp đồng `architecture/02-workflow-orchestrator-contract.md`, code và migration liên quan. Trả lời tiếng Việt; ưu tiên PowerShell.

## Phạm vi và kiến trúc

Java 17, Spring Boot, Spring AMQP/StateMachine. Service điều phối, không thực hiện parse/match/LLM. Persistence qua Supabase HTTP/PostgREST/RPC; không đưa JDBC/JPA/Flyway runtime trở lại nếu người dùng chưa đổi quyết định. `workflows.id` là khóa; API/event `taskId` ánh xạ khóa này; bảng con dùng `task_id`.

Giữ phân lớp config/security → controller → service → repository/client. Entity hiện là DTO, không phải JPA entity. Dùng RPC cho state+history atomic; không giả định @Transactional bao phủ HTTP. Retry metadata, notification và publish hiện chưa atomic với state: phải ghi rõ rủi ro.

## Hợp đồng và bảo mật

Không coi endpoint trong thiết kế là đã triển khai: kiểm tra annotation/controller. Đối chiếu routing key với `RoutingKeys`/`QueueNames` và DTO trước khi thêm consumer. Hiện code dùng `matching.*`, hợp đồng cũ có `career.*`/`match.requested`: phải đồng bộ với Parser/Matcher.

Không đọc/in toàn bộ `.env` để báo cáo; chỉ kiểm tra tên biến, trùng tên và trạng thái đã điền. Không commit secret, accessToken, CV thật hoặc export Postman chứa credentials. Key `sb_secret_...` gửi qua `apikey`, không dùng làm JWT người dùng. Quyền chủ sở hữu phải kiểm tra trong backend vì service key có quyền cao. Không tự chạy migration/xóa dữ liệu chỉ vì có file SQL.

Không giả định Supabase auth UUID tồn tại trong bảng users legacy. Khi thay auth/ownership phải đối chiếu FK và schema. Redis claim phải có hành vi thử lại sau lỗi; retry attempt không bị coi là event trùng của attempt trước.

## Kiểm tra và báo cáo

Chạy bằng JDK17, Maven: `mvn test`. Với thay đổi state/RPC, kiểm tra transition hợp lệ, sai trạng thái, history atomic và conflict. Với consumer, kiểm tra duplicate, failure trước/sau commit, ack/nack và broker downtime. Không viết test chỉ lặp lại implementation.

Phân biệt PASS/FAIL/BLOCKED/NOT_RUN. Mock test, health 200 và SQL Editor thành công không chứng minh E2E. Chỉ báo ổn định khi có evidence state/history/retry/notification/event tương ứng. Giữ các sửa đổi có sẵn của người dùng; không commit hoặc reset ngoài phạm vi.

Khi đổi API/event/config/schema, cập nhật README, testcase và contract; khi scope thay đổi cập nhật context và `../../architecture/cv-jd-agent-design.md`. Final nêu thay đổi, kiểm chứng và giới hạn.
