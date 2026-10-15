# Service 5 — phạm vi triển khai đã xác nhận 2026-10-14

Hoàn thiện CV–JD và CV đối chiếu nghề đã xác nhận; E5-small CPU, Supabase RPC,
RabbitMQ, evidence/revision/owner, retry/idempotency/outbox, Docker và test thật.
Service 6/frontend ngoài phạm vi. Service 2/4 chỉ sửa hợp đồng cần thiết.

| Quyết định | Phương án khác | Lý do |
| --- | --- | --- |
| Runtime Supabase chung cho hai mode | Hai runtime SQL/Supabase | Một cơ chế ownership/reliability |
| E5-small CPU pin artifact | API embedding, model khác | Đã chốt, không phụ thuộc quota inference |
| Catalog version đã duyệt, nghề đã xác nhận | Phân tích nghề tự suy ra | Không gán yêu cầu JD mẫu thành chuẩn nghề |
| Atomic claim/finish/outbox | Lưu result và publish riêng | Recovery khi crash và event trùng |

Demo tối đa 10 phiên, một inference đồng thời/process, không yêu cầu 24/7.
Không gán SLO Parser 15s cho Matcher. Threshold .82/rubric là baseline chưa
đánh giá trên tập độc lập; cosine chỉ là relatedness. Điều kiện số năm/chứng chỉ
chỉ partial khi thiếu quy tắc xác minh. Không dùng CV thật kiểm thử, không thay
consent, không sửa nội dung CV. Nhóm vận hành review catalog/migration.

Trình tự: packaging/settings/artifact → hai mode/reliability/API → migration và
Workflow routing → regression/DB/broker/inference thật → Docker/launcher/report.
