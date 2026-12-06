# Service5 — báo cáo ngày2026-10-14

## Đã chạy thật

Runtime host tại127.0.0.1:8005: E5-small CPU/offline, Supabase và AmazonMQ/RabbitMQ
cùng Workflow. `doctor.py` model/database/broker PASS, `/ready`200.

Hai mode specific_jd/career_reference: tài khoản Supabase Auth tạm, JWT/JWKS thật,
S3 DOCX giả lập, metadata Parser và structured extraction fixture confirmed →
Workflow API+RPC → Matcher → atomic result/outbox → broker confirm → Java state/history
COMPLETED, retry_count0. API owner khác404, anonymous401, replay cùng requestId giữ ID.
Mẫu12.071s/2.563s không phải p95/SLO upload. Tất cả dữ liệu/account/object test cloud đã dọn.
Đây là matching-flow E2E với extraction fixture, không phải Gemini/Gateway/frontend E2E.

## Thay đổi

- Đóng gói `packages/cvision_runtime`, runtime mặc định app.main alias app.jd_main.
- Hai mode dùng revision/owner/attempt authoritative, catalog version được duyệt và
  metadata nguồn; không dùng CV mới nhất hoặc tự chọn nghề chưa được xác nhận.
- Artifact E5 pin revision/SHA-256, prefix query/passage và chunk citation nguyên văn.
- Rule baseline3 outcome; không suy proficiency từ cosine, numeric duration chỉ khi
  trực tiếp cùng kỹ năng. Policy metadata có threshold/weights/model/score version.
- Claim/lease120s, retry/backoff DB tối đa3, permanent failures, outbox confirmed và
  eventId ổn định; malformed DLQ, cleanup/tombstone/revision superseded.
- Workflow API tạo matching input, owner-bound requestId; bindings v2 result/failure
  bổ sung bên cạnh legacy, permanent failure không reparse.
- Parser upload nhận documentType=jd; giữ API revision/confirmation đã có.
- Migration đã được người dùng chạy; không thay secret/.env thật hoặc áp data.sql.

## Kiểm chứng

| Lớp | Kết quả |
| --- | --- |
| Matcher unit/API |36 PASS|
| Parser regression |111 PASS|
| Workflow regression |33 PASS/3 SKIPPED|
| PostgreSQL/PostgREST/RabbitMQ/E5 local |Hai mode, owner/replay/race/token sai/superseded/tombstone/cleanup/DLQ/retry PASS|
| Burst local10 tiny jobs, warm |1.491s; không thay load test CV thật|
| Cloud matching flow |Hai mode COMPLETED, JWT/owner/replay/history/outbox confirm PASS|

Evidence máy: `.local/matcher/verification.json`, `.local/matcher/cloud-verification.json`.
Runbook/migration: `services/5.matching_gap-analysis/README.md`.

## Docker và giới hạn

Dockerfile/Compose Linux amd64 có CPU model, offline wheelhouse đã kiểm SHA-256,
non-root, memory/CPU limits, readiness và pin base image. Sau khi người dùng giải
phóng ổ C, build và chạy container PASS: Python3.12.15, PyTorch2.14.0+cpu, Linux amd64,
user matcher, RAM2GB/CPU2, Docker health healthy và /ready200, anonymous401.
Tạm dừng Matcher host để hai ca cloud chỉ được xử lý bởi container trên8006:
specific_jd8.250s/career_reference6.682s, Workflow COMPLETED, JWT/owner/replay và
outbox confirm PASS. Đây là extraction fixture, không Gemini/frontend hoặc p95.
Cleanup cloud PASS; container thử đã dừng/xóa, image giữ lại để dùng Compose.
Evidence: `.local/matcher/docker-cloud-verification.json`.
Image: `sha256:83656d966e4cb4eb5fbdb0284634150495d8479304c59a11d617b816522e376f`.

Catalog production hiện cần nội dung được duyệt; fixture catalog đã dọn. Threshold/
rubric baseline chưa đánh giá trên tập độc lập. Chưa quality metrics, EC2, p95/10 phiên
upload hoặc frontend matching; không coi kết quả fixtures là bảo đảm chất lượng mọi CV.
