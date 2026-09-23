# Workflow Orchestrator — Product

## Vai trò trong hệ thống
Là "nhạc trưởng" điều phối toàn bộ tiến trình **bất đồng bộ** kể từ khi ứng viên upload CV cho tới khi có kết quả phân tích + gợi ý nghề nghiệp. Service nghiệp vụ khác (Document Parser, Matcher & Gap) không tự gọi lẫn nhau — mọi điều phối đi qua Orchestrator.

## Người dùng / bên gọi
- API Gateway (gọi thay cho Web/Mobile Client khi user upload CV hoặc theo dõi trạng thái).

## Nghiệp vụ chính (theo Business Flow)
1. Nhận CV upload từ API Gateway.
2. Tạo `task_id`, khởi tạo trạng thái workflow (`queued`).
3. Gọi Document Parser Service để trích xuất dữ liệu CV, chờ kết quả (`processing`).
4. Khi CV đã parse xong, gọi Matcher & Gap Analysis Service để chấm điểm phù hợp nghề nghiệp và tìm skill gap, chờ kết quả.
5. Lưu/cập nhật kết quả cuối cùng, chuyển trạng thái task sang `done` (hoặc `failed` nếu có lỗi ở bất kỳ bước nào).
6. Thông báo hoàn thành cho người dùng (qua Email Service hoặc notification).

## Trạng thái task
`queued → processing → done` / `failed` — đây là trạng thái nghiệp vụ chính mà client sẽ poll qua `task_id` (trả về từ API Gateway ở bước upload).

## Input / Output nghiệp vụ
- **Input:** CV vừa upload (metadata + reference file), yêu cầu bắt đầu workflow.
- **Output:** Trạng thái task theo thời gian thực (queued/processing/done/failed) và kết quả cuối (liên kết tới bản ghi phân tích + gợi ý nghề nghiệp), cùng thông báo hoàn thành gửi qua Email Service.

## Không thuộc phạm vi
- Không tự parse CV hay tự tính điểm matching — chỉ điều phối và theo dõi trạng thái của hai service đó.
