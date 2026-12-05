# Kế hoạch kiểm thử và tài liệu Service 2

Phạm vi được người dùng xác nhận ngày 2026-10-06: bộ testcase Postman, chỉ rõ phần thiếu, hướng dẫn người mới và quy tắc agent. Không triển khai thêm chức năng Java hoặc chạy ghi trên cloud trong nhiệm vụ tài liệu.

## Các việc và điều kiện hoàn tất

- [x] Đối chiếu code, hợp đồng, hướng dẫn User Service và hướng dẫn repository → xác định controller/consumer/auth còn thiếu.
- [x] Viết testcase HTTP/RPC với dữ liệu giả, body và kiểm tra lịch sử → có ca thành công, sai trạng thái, rollback và quyền.
- [x] Viết testcase Java API mục tiêu → đánh dấu BLOCKED và đường dẫn chưa triển khai.
- [x] Viết cách phát event qua RabbitMQ Management HTTP trong Postman → tách persistence khỏi điều phối thực tế.
- [x] Ghi backlog và thông tin người dùng cần bổ sung → mỗi thiếu sót gắn nhóm testcase.
- [x] Viết README, AGENTS và đồng bộ ngữ cảnh/design → hướng dẫn chạy Java 17 và Supabase HTTP.
- [ ] Thực thi bộ testcase trên môi trường dev sau khi bổ sung các blocker → lưu bằng chứng không chứa token.

## Quyết định

Chọn tài liệu phân nhóm theo mức sẵn sàng: dễ chạy ngay và tránh coi RPC là bằng chứng E2E. Phương án chỉ test Supabase không đủ bao phủ orchestration; phương án viết tất cả như API đã chạy sẽ tạo hướng dẫn sai. Collection tự động có thể bổ sung sau khi chốt controller/API.

Giả định: dữ liệu giả, tối đa 10 workflow đồng thời, đo độ trễ thay vì tự tuyên bố SLA; nhóm tự vận hành môi trường demo. Không dùng CV thật, không đưa secret vào collection. Kiểm tra cuối: link, JSON và tính nhất quán của các tài liệu; kiểm thử runtime là việc tiếp theo, chưa PASS.
