# Accuracy workflow: một lõi, local trước, deploy sau

Lõi runtime: `jd_matcher.py` giữ truy hồi/aggregation; `requirement_verifier.py` chuẩn hóa điều kiện và xác minh trên câu nguồn; `text_rules.py` giữ normalization/aliases. JobProcessor gọi cùng JdMatcher như evaluation. `baseline_matcher.py` đóng băng verified-evidence-v2 để so sánh, không dùng trong request runtime. Không đổi DB/event/revision schema.

`condition-evidence-v3` xác minh AND qua nhiều đoạn, OR đơn giản, phủ định theo mệnh đề, thời lượng cùng kỹ năng, bằng cấp/chuyên ngành nêu rõ. Mixed AND/OR, seniority/proficiency, điều kiện ngoài từ vựng hỗ trợ trả unsupported; không suy đoán. Một yêu cầu ghép vẫn là một điểm, chỉ met nhận1. Thêm `verificationStatus` tùy chọn verified/unverified/unsupported, giữ tương thích response cũ. Học vấn chỉ hỗ trợ các bằng/chuyên ngành khai báo trong verifier, chưa suy ra trường/ngày tốt nghiệp hoặc năng lực từ kỹ năng mềm. Đa ngôn ngữ chưa có ontology dịch đầy đủ.

## Local không cần cloud

Trong service5 chạy `python -m pytest -q`.

Từ root, chuẩn bị model nếu chưa có: `python services/5.matching_gap-analysis/scripts/prepare_model.py --output .local/models/multilingual-e5-small` (cần mạng lần đầu). Artifact revision/hash được kiểm tra; runtime offline.

Chạy `python services/5.matching_gap-analysis/scripts/evaluate_matching.py --model-path .local/models/multilingual-e5-small --output .local/matcher/accuracy-development-report.json`.

Dataset `tests/evaluation/development.json` có16 ca synthetic, family riêng và nhãn draft; `humanReviewed=false`. Báo cáo baseline/candidate gồm confusion matrix, macro-F1, false-met, missed-met, citation validity, supported-condition coverage, nhóm ngôn ngữ/điều kiện, latency inference và dataset SHA256. Không coi đây là held-out hoặc accuracy production. Đội đồ án cần duyệt nhãn và tạo tập held-out khác family trước khi tạo biến thể; đánh giá lại không chỉnh quy tắc theo held-out. Kích thước/ngưỡng rollout chất lượng cần chốt với người duyệt.

## Integration thật ở local

Từ root chạy `docker compose -f services/5.matching_gap-analysis/compose.integration.yaml up -d`, sau đó trong service5 chạy `python tests/integration/verify_v2.py`. Script chỉ áp migration vào DB fixture tách biệt. LocalTransport map HTTPS synthetic origin vào loopback PostgREST để cùng Backend/RPC code chạy, không bỏ validation HTTPS production. Kiểm tra cả hai mode, E5 thật, RabbitMQ, replay, ownership, claim race, outbox, superseded và tombstone. Đóng fixture bằng Compose down sau khi xong.

## Image ứng viên và rollout

Build tại root: `docker build -f services/5.matching_gap-analysis/Dockerfile -t cvision-matcher:accuracy-v3 .`. Model/wheel cache được prepare tại local để build; image hoàn tất chứa model và dependencies, máy deploy không cần cache cá nhân. Registry lưu image; deploy dùng digest bất biến và env của môi trường. Không gửi secret vào build context.

Kiểm thử đúng image, không mạng/cloud: `docker run --rm --network none --entrypoint python cvision-matcher:accuracy-v3 scripts/evaluate_matching.py --model-path /opt/model --output /tmp/evaluation.json`.

Sau khi nhãn/báo cáo chất lượng được người dùng duyệt, chạy staging smoke trong môi trường tách biệt rồi thay image digest của Matcher; frontend rebuild để hiện verificationStatus. Không chạy phiên Matcher staging nối broker production vì nó sẽ tranh consumer. Env/JWT/Supabase/RabbitMQ thay theo deployment, thuật toán giữ nguyên. Không tự migration/seed khi boot. Kết quả cũ giữ scoreVersion; bấm tạo lượt mới để dùng rubric mới. Rollback về image digest trước cùng config, không sửa điểm đã lưu.

## Trạng thái kiểm chứng

Local regression:55 tests đạt; E516 ca development: baseline false-met2/missed-met5, candidate false-met0/missed-met0; citation sai0. Nhãn chưa được người duyệt. Local integration PostgreSQL/PostgREST/RabbitMQ/E5 cả hai mode đạt. Frontend build/15 unit/7 browser tests đạt. UX judge độc lập không thấy blocker/major; còn hai minor: kết quả ở xa trên mobile, phân rã trọng số nằm trong phần mở rộng; chưa kiểm chứng toàn bộ keyboard flow. Không cam kết accuracy/latency production hay điều kiện chưa hỗ trợ. Candidate chưa rollout lên runtime cloud.

Image ứng viên kiểm chứng: `sha256:bafbde4733e467370ddc71b8449b9e9f2f6d2a2b67c239956daaa445f83b2813` (local image ID, không phải registry manifest digest). Khi push registry lấy manifest digest riêng để deploy. Dockerfile đặt model trước source để sửa thuật toán không phải copy/chown lại model; model/dependencies nằm trong image.
