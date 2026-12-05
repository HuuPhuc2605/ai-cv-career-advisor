# Sửa khởi động Service 2/4 — 2026-10-12

Phạm vi Logic Fix All: lỗi khởi động được người dùng cung cấp, launcher local và lifecycle consumer RabbitMQ liên quan. Không audit toàn repository; không đổi cổng, credentials hoặc queue nghiệp vụ.

## Nguyên nhân và sửa

- Workflow PID 30296 đã giữ cổng 8002; Parser PID 21816 giữ cổng 8001. Lần chạy mới tranh cổng với service đang chạy. Đã dừng tiến trình Parser lỗi PID 22120 còn treo sau shutdown.
- Worker PID 31672 dùng tên cố định `parser@%h`. Queue điều khiển exclusive của Celery không thể dùng chung giữa hai worker cùng tên. Launcher mới đặt hostname `parser-<random>@%h`, giữ worker hiện có khi chạy lại. Không xóa queue broker.
- Hai consumer gọi `connect_robust` trước khối `try/finally`: nếu hủy khi connect chưa xong, chưa giữ được đối tượng connection để đóng reconnect task. Giờ tạo RobustConnection trước, connect bên trong `try` và luôn close trong `finally`.
- Launcher kiểm tra chủ sở hữu cổng dù không restart; không coi ứng dụng khác là service hợp lệ. Restart chờ tiến trình thoát. Lọc worker chỉ theo process Python để không nhận nhầm chính lệnh PowerShell đang kiểm tra.

## Cách chạy từ root

```powershell
./scripts/start-workflow.ps1
./scripts/start-parser.ps1
```

Hai script chạy nền và tái sử dụng tiến trình hiện có. Không đồng thời chạy thêm `mvn spring-boot:run`, Uvicorn hoặc worker cùng tên ở terminal khác.

Nạp code hoặc `.env` mới:

```powershell
./scripts/start-workflow.ps1 -Restart
./scripts/start-parser.ps1 -RestartApi -RestartWorker
```

Log ở `.local/workflow/` và `.local/parser/`. Nếu cần nhiều worker thủ công, mỗi worker phải có `--hostname` riêng; việc này không tăng quota LLM.

## Kiểm chứng

- 104 kiểm thử Parser PASS, gồm bốn trường hợp connect thất bại/hủy cho cả hai consumer; có một cảnh báo deprecation thư viện không liên quan.
- Workflow `/actuator/health` HTTP 200, Parser `/health` và `/ready` HTTP 200.
- Worker mới PID 34656, hostname riêng và queue `document-parser.jobs`, kết nối broker và báo ready. Parser mới PID 35600.
- Gọi lại cả launcher giữ nguyên service/worker; mỗi cổng có một listener.
- Không gọi Gemini hoặc upload CV để kiểm chứng lần này; health/readiness không chứng minh latency hoặc chất lượng parse.
- Không thay Java nên không chạy lại Maven tests. Phạm vi kiểm chứng Workflow là launcher/idempotency và health runtime.
