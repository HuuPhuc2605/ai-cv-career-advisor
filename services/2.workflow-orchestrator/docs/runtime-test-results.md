# Kết quả kiểm tra runtime — 2026-10-07

## Runtime update ? 2026-10-07

Latest verification supersedes historical dependency/test results below: Parser **70 PASS**, Workflow **27 PASS / 3 SKIPPED**. Cloud lacks workflow_outbox; Parser requires migration 003 (health contractVersion 2) and a restarted worker on document-parser.jobs. Workflow requires migrations 003/004. Cloud migrations and E2E are not completed. See [fix report and rollout steps](../../../workflow-parser-fix-report.md).


| Kiểm tra | Kết quả |
| --- | --- |
| Maven tests bản cuối | 20 cases: 18 PASS, 2 live cases SKIPPED, 0 failure/error |
| Java Redis IAM/TLS PING | PASS khi bật WORKFLOW_LIVE_TESTS trong lần kiểm tra riêng |
| Java RabbitMQ AMQPS | PASS trong lần kiểm tra live riêng |
| npm start port8002 | PASS khởi động diagnostic; đã dừng tiến trình thử |
| API không JWT | 401 như yêu cầu |
| Supabase đọc bảng workflow | HTTP200 |
| Migration003 SQL/PLpgSQL syntax | PASS: 23 statements, 7 blocks |
| Supabase runtime schema | BLOCKED: workflow_outbox chưa tạo, health503 |
| E2E Parser→Matcher→DONE | NOT_RUN sau migration003 |

Các tests có mock không chứng minh database trigger hoạt động trên schema cloud. Làm theo runtime-verification.md sau khi chạy migration003. Ghi chú giới hạn: Parser/Matcher chưa echo attempt ID để phân biệt event muộn giữa các retry.
