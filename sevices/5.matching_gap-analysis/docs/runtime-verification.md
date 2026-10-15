# Kiểm chứng Service 5 — 2026-10-14

## Các lớp cần phân biệt

Kết quả cuối local: Matcher36 unit/API PASS, Parser111 PASS, Workflow33 PASS/3 SKIPPED.
Hai mode warm synthetic:0.323s/1.041s; burst10 job giả lập1.491s, không gồm model load
hoặc upload/Parser/Gateway, không phải p95/SLO CV thật. Malformed→DLQ và bounded retry
trên DB thật đạt. Báo cáo máy: `.local/matcher/verification.json`.

Unit/API tests dùng mock; integration local dùng PostgreSQL16/PostgREST12/RabbitMQ3
và E5 pin revision thật, fixtures CV/JD/catalog giả lập. Chưa chạy upload/Gemini/JWT
Supabase/Gateway/Java Workflow cloud E2E, chưa đánh giá chất lượng model trên tập độc lập.

## Ca bắt buộc

| Ca | Evidence |
| --- | --- |
| CV–JD và career_reference | RPC tạo input → DB recovery → E5 → atomic finish → confirmed RabbitMQ result |
| Replay request | Cùng ID/input không tạo workflow thứ hai |
| Message trùng | Claim terminal bỏ qua, unique task/attempt outbox |
| Owner khác | RPC read từ chối P0002 |
| Claim đồng thời | Chỉ một token nhận lease |
| Token lease sai | Finish trả false |
| Revision mới sau claim | Finish FAILED/INPUT_SUPERSEDED, không commit result cũ |
| Account tombstone | Read bị chặn, claim muộn bỏ qua, Matcher cleanup xóa result |
| Broker không xác nhận | Unit test không mark published |
| Auth absent | HTTP401, persistence không được gọi |
| Phủ định/thiếu kỹ năng/năm | Không nâng cosine thành chứng minh đáp ứng |

Preflight đầu lượt (trước người dùng chạy SQL): workflows/parser_revisions200; cvs select document_type400;
workflow_jd_inputs và matcher_jd_runs404; matcher_jd_health404/PGRST202. Phải triển khai
migration và kiểm tra lại trước claim cloud runtime hoạt động. Không sửa secret/.env thật.

## Cloud sau migration — PASS

Người dùng đã chạy gói SQL thành công. Service5:8005 ready200, Workflow đã khởi động
lại với v2 bindings; giữ legacy career.matched/match.failed. Hai fixture có tài khoản
Supabase Auth tạm (không gửi email), JWT/JWKS thật, DOCX giả lập trên S3, metadata
Parser và structured extraction fixture đã xác nhận. Không gọi Gemini hoặc dùng CV thật.

POST Workflow matching → RPC inputs/outbox → E5/Matcher → confirmed event → Java
MATCH_SUCCESS/GAP_SUCCESS → Workflow COMPLETED đạt cho specific_jd/career_reference.
Owner khác404, không token401, request replay giữ taskId, retry_count0. Mẫu lần lượt
12.071s/2.563s, không phải p95 hoặc upload-to-result. Catalog fixture temporary đã dọn;
catalog production vẫn cần nội dung được review. Cleanup document/revision/task/catalog/
object/Auth accounts PASS. Evidence `.local/matcher/cloud-verification.json`.

Sự cố đã sửa khi kiểm chứng: legacy RoutingKeys còn career.matched/match.failed,
v2 result matching.completed/matching.failed bị broker mandatory-return. Bổ sung hai
binding trong RabbitMQConfig, restart Workflow; không đổi routing legacy hoặc SQL nữa.

## Docker Linux amd64 — PASS sau giải phóng ổ C

Build hoàn tất; pip check không có dependency lỗi. Image
`sha256:83656d966e4cb4eb5fbdb0284634150495d8479304c59a11d617b816522e376f` chạy
Python3.12.15/PyTorch2.14.0+cpu, CUDA false, user matcher, RAM2GB và CPU2.
Compose run dùng8006 để kiểm chứng, /ready200, anonymous401, Docker health healthy.
Matcher host tạm dừng trong ca test để container là Matcher duy nhất xử lý cloud.
Hai mode specific_jd8.250s/career_reference6.682s tới Workflow COMPLETED;
Supabase JWT/JWKS, owner isolation, replay và confirmed outbox PASS. Structured
extraction vẫn là fixture synthetic đã xác nhận, không Gemini/real CV/frontend/SLO.
Cleanup cloud PASS; container test đã dừng/xóa. Image giữ lại, launcher host đã chạy
lại. Evidence `.local/matcher/docker-cloud-verification.json`.
