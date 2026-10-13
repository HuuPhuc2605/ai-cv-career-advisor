# Kiểm tra runtime sau bản sửa

1. Chạy migration003 trong Supabase SQL Editor. Kiểm tra workflow_outbox và RPC workflow_delete_user. Status phải cho phép QUEUED/PROCESSING/DONE/FAILED/CANCELLED, notification có SYSTEM_ALERT.
2. Restart Parser API/worker với exchange document_parsing; Matcher với career_matching, cùng broker/vhost. npm start Service2.
3. Postman GET http://localhost:8002/actuator/health cần200 UP. Không token gọi /internal/workflows phải401; token thường gọi admin phải403.
4. Đăng nhập User Service, lưu accessToken và cvId của CV đã upload thuộc user đó trong Postman environment. Bearer={{accessToken}}. POST /internal/workflows với JSON {"cvId":"{{cvId}}"}. Lưu data.taskId từ response201. Dùng CV thử; Parser phải truy cập được fileUrl.
5. GET /internal/workflows/{{taskId}}, /history, /retries. Luồng thành công PENDING→PARSING→MATCHING→ANALYZING_GAP→COMPLETED/DONE. History INIT/START/PARSE_SUCCESS/MATCH_SUCCESS/GAP_SUCCESS; DB notification GAP_ANALYZED; outbox có published_at.
6. Token user khác đọc/cancel/history hoặc tạo từ CV trên phải403. Thiếu cvId, JSON lỗi, size101 phải400. Token hết hạn/sai chữ ký phải401.
7. CV thử gây Parser lỗi: quan sát retry1/2/4s và FAILED hết budget/attempt. Tắt/bật broker: command pending vẫn trong outbox, được publish lại. Restart Service2 trong RETRYING phải tiếp tục. Không gửi event giả vào queue production.
8. Admin UUID trong ADMIN_USER_IDS force-retry FAILED: PARSING, retry_count0, budget mới; audit cũ giữ nguyên. Gửi trùng completion cho task DONE không tăng history/notification. Kiểm tra event muộn giữa attempt cần Parser/Matcher bổ sung attempt correlation.

Kết quả đã có: tests PASS; Java Redis IAM PING/RabbitMQ TLS PASS; Supabase đọc bảng workflow PASS. Migration003 và E2E sau migration đang chờ áp dụng/kiểm tra. Health503 trước migration là đúng.

Ghi chú cũ trong postman-testcases về thiếu controller/JWKS/matching consumer được thay thế bởi bản runtime này. RPC RETRYING tự ghi retry; PARSING/MATCHING/terminal tự tạo outbox. Matcher routing: match.requested/career.matched/match.failed; Parser exchange document_parsing.
