# Service 5 — Matcher & Gap Analysis

Kiểm chứng cuối ngày2026-10-14: runtime cloud:8005 ready200, hai mode với fixtures
giả lập qua JWT Supabase/Workflow/Matcher/broker đã COMPLETED. Dữ liệu test đã dọn;
chưa frontend/upload-Gemini E2E hoặc quality evaluation. [Báo cáo](docs/runtime-verification.md).

Runtime mặc định: `app.main:app` (alias `app.jd_main:app`), Python 3.12, E5-small CPU,
Supabase RPC, RabbitMQ. `app.legacy_main` và SQLAlchemy còn để tái hiện baseline cũ;
không dùng cho luồng người dùng mới.

## Chạy

Từ root, chuẩn bị model pin revision và SHA-256:

```powershell
python -m pip install -e ./packages
python -m pip install -r ./services/5.matching_gap-analysis/requirements-runtime.lock
python ./services/5.matching_gap-analysis/scripts/prepare_model.py --output .local/models/multilingual-e5-small
./scripts/start-matcher.ps1
```

Điền `.env` riêng theo `.env.example`, dùng cùng Supabase/broker với Workflow.
Nhận cả `RABBITMQ_URL` hoặc `SPRING_RABBITMQ_*`; `MATCHER_EXCHANGE=career_matching`
không dùng giá trị `RABBITMQ_EXCHANGE` có thể được sao chép từ Parser.
Launcher giữ process hiện có, `-Restart` nạp lại code; `-Install` cài dependencies.
Preflight chỉ đọc từ thư mục service: `python scripts/doctor.py`.
Model chỉ được tải ở bước chuẩn bị, runtime dùng artifact offline đã kiểm checksum.

Docker Linux amd64 dùng cùng artifact:

```powershell
docker compose -f services/5.matching_gap-analysis/compose.yaml build
docker compose -f services/5.matching_gap-analysis/compose.yaml up -d
```

Lưu image digest sau build và dùng cùng image trên EC2. Docker port 8005 bind loopback;
triển khai EC2 qua gateway/reverse proxy có TLS. Không đưa `.env` vào image.
File lock hiện pin dependencies trực tiếp; digest image pin toàn bộ environment sau build.
Build có thể dùng CPU wheel Linux/Python3.12 trong `.local/wheels/` để tránh tải lại;
SHA-256 được kiểm với digest từ index PyTorch chính thức. Không có cache thì tải CPU
torch từ index chính thức. Cần chạy prepare_model trước build để tạo thư mục artifact/cache.

## Migration

Không áp `data.sql`. Review schema thực tế trước khi chạy lần đầu:

1. Parser001–004 và Workflow001–004 phải có sẵn.
2. Parser006 `202610120006_document_roles.sql`.
3. Workflow005 `202610120005_jd_matching.sql`.
4. Matcher001 `202610120001_jd_matching.sql`.
5. Matcher002 `202610140002_catalog.sql`.
6. Workflow006 `202610140006_matching_modes.sql`.
7. Matcher003 `202610140003_runtime.sql`.

Chạy từng transaction theo thứ tự; các migration mới không phải script reset hoặc script
chạy lặp. Không seed fixture vào cloud. Backend `service_role` chỉ đọc/ghi qua backend;
RLS không cấp quyền trực tiếp cho `anon/authenticated` trên bảng Matcher.
`matcher_jd_health()` phải trả `contractVersion:2` trước khởi động runtime.

Catalog: tạo bản draft có source/ngày thu thập/language/requirements/evidence; người
review duyệt bằng service_role và ghi reviewer/timestamp. Bản đã duyệt không sửa nội
dung, thay đổi tạo version mới hoặc withdrawn. Môi trường thật ban đầu không tự có
catalog đã duyệt. `sourceKind=sample_jd` chỉ là yêu cầu của JD mẫu đó, không phải chuẩn
chung của nghề; kết quả giữ metadata nguồn và phiên bản.

## API và luồng

- Public: `GET /health`, `GET /ready` (503 khi DB/broker/worker không sẵn sàng).
- JWT Supabase: `GET /careers`, `GET /matches/{taskId}`.
- Tạo công việc tại Workflow: `POST /internal/workflows/matches` với JWT.

Sau Parser upload/extraction, dùng `jobId` làm parent để tạo revision chứa dữ liệu
người dùng đã kiểm tra, giữ `documentType/sourceSegments`, rồi confirm revision.
JD upload: `POST /documents?filename=jd.docx&documentType=jd`.
Matcher không đọc CV mới nhất của user và không tự tiếp tục từ JD chưa xác nhận.

CV–JD:

```json
{"requestId":"11111111-1111-4111-8111-111111111111","cvRevisionId":"cv_revision","jdRevisionId":"jd_revision"}
```

Chỉ CV: người dùng chọn nghề/reference đã duyệt từ `/careers` trước khi yêu cầu:

```json
{"requestId":"22222222-2222-4222-8222-222222222222","cvRevisionId":"cv_revision","referenceId":"approved_reference"}
```

Mode suy ra từ đích; không gửi cả JD/reference. RequestId replay phải giữ nguyên input;
sửa input/reference tạo requestId mới. Kết quả có evidence, 3 outcome, điểm rubric,
mandatory gaps, model/score version và reference metadata. Điểm không phải xác suất
tuyển; semantic relatedness chỉ partial. Số năm chỉ met khi cùng đoạn nêu trực tiếp
thời lượng và kỹ năng; chứng chỉ/mức độ phức tạp giữ partial nếu chưa xác minh.

## Kiểm thử

Chạy unit tests riêng theo service để tránh xung đột tên package `app`:

```powershell
Set-Location services/5.matching_gap-analysis
python -m pytest -q -p no:cacheprovider
```

Integration từ root, chỉ dùng database/broker Docker riêng, cổng loopback
55435/5675/3005, fixtures giả lập. Đây là component integration thật, không phải
upload/Gateway/auth Supabase cloud E2E:

```powershell
docker compose -f services/5.matching_gap-analysis/compose.integration.yaml up -d --wait
python services/5.matching_gap-analysis/tests/integration/verify_v2.py
```

Kết quả trong `.local/matcher/verification.json`. Bộ fixture PostgreSQL tối thiểu tái
hiện contract upstream, không thay thế preflight schema cloud. Nếu đổi migration sau
khi đã tạo database test, dùng database test mới. Không tự reset database dùng chung.

API kiểm chứng local riêng (không phải JWT Supabase thật): chạy `python
services/5.matching_gap-analysis/tests/integration/fixture_api.py` từ root để tạo
fixture/token ký riêng, rồi từ service chạy `python -m uvicorn fixture_api:app
--app-dir tests/integration --host 127.0.0.1 --port 18005`. Token giả lập và taskId
trong `.local/matcher/fixture/`; không đưa API này vào Gateway hoặc triển khai public.

## Reliability

Claim kiểm owner, revision confirmed, attempt, workflow state/tombstone. Một inference
slot mỗi process, lease120s; tối đa3 lỗi kỹ thuật rồi failure permanent. Claim/finish
result/outbox atomic; không ACK thành công trước commit. Recovery hoạt động dù message
request thất lạc. Publisher confirm + mandatory, stable eventId, không mark gửi nếu
unroutable/nack. Duplicate delivery có thể xảy ra và consumer phải idempotent.
Cleanup xóa Matcher result/outbox khi tài khoản đã có tombstone/input bị xóa; FK
Workflow revision cascade cho phép Parser cleanup. Đây không thay ACK xóa toàn hệ thống.

Ngưỡng .82 và trọng số là baseline cần đánh giá riêng. Chưa đo p95/10 phiên/EC2;
Đã đo burst10 job tiny synthetic warm1.491s; không thay phép đo CV thật.
không gán SLO Parser15s cho Matcher. Xem `docs/runtime-verification.md`.

## Tiêu chí nghề từ DB — 2026-10-14

Người dùng xác nhận ánh xạ careers → career_skills → skills: ESSENTIAL là bắt buộc, OPTIONAL là tiêu chí bổ sung; không suy ra required_level đang NULL. Đã xuất 83 snapshot ESCO approved vào matcher_catalog_versions theo xác nhận này, giữ source_uri và version bất biến. 925 skills/5322 liên kết nguồn được đọc, không sửa bảng nguồn. scripts/sync_career_catalog.py --approved-by <reviewer> là thao tác vận hành có chủ đích; không chạy tự động khi user mở frontend. Chạy lại dữ liệu không đổi không tạo version; thay đổi tạo version mới. Giữ rubric evidence-v1.1, OPTIONAL vẫn tham gia điểm theo rubric; mandatory gaps chỉ gồm ESSENTIAL chưa đáp ứng. Tối đa 300 yêu cầu/kết quả để không cắt nghề có 116 liên kết. Frontend GET careers hiện có 83 nghề để chọn và match. Không JD thì chọn reference; JD vẫn là nguồn chính khi có JD. Không suy ra năng lực chỉ từ skill label; Matcher cần nguồn CV và bằng chứng. Phương án đọc trực tiếp dữ liệu biến động khi match không dùng vì phá tính ổn định phiên bản. ESCO snapshot phản ánh catalog, không phải một JD hay mức tuyển dụng intern đã được hiệu chỉnh.

## Matcher accuracy local-first — 2026-10-14

Người dùng duyệt tách lõi xác minh và yêu cầu thực hiện kế hoạch. Đã tách text_rules/requirement_verifier khỏi truy hồi E5 trong JdMatcher, giữ JobProcessor/API/RPC và deploy env. Rubric condition-evidence-v3: AND nhiều đoạn, OR đơn giản, phủ định mệnh đề, thời lượng cùng kỹ năng, bằng cấp/chuyên ngành nêu rõ; điều kiện mơ hồ/seniority/proficiency unsupported, không cộng điểm từ cosine. verificationStatus optional giữ response cũ tương thích. Baseline v2 đóng băng để evaluation local dùng cùng E5 pin. Dataset16 ca synthetic development, humanReviewed=false; baseline false-met2/missed-met5, candidate0/0, citation sai0; không phải held-out accuracy. 52 tests, local PostgreSQL/PostgREST/RabbitMQ/E5 hai mode/replay/ownership/lease/superseded/tombstone đạt. Artifact ứng viên cvision-matcher:accuracy-v3, không rollout cloud trước khi người duyệt nhãn/báo cáo quality. Runbook services/5.matching_gap-analysis/docs/accuracy-local-deploy.md. API fixture HTTPS transport chỉ test, không hạ validation production. Quyết định không thêm LLM, không sửa dữ liệu/điểm lịch sử. Giai đoạn quality held-out và ngưỡng còn cần đội đồ án; không đánh dấu hoàn tất hoặc tạo nhãn tự duyệt.


## Admin — 2026-10-19

Draft/catalog/skill APIs và metadata stats/audit theo root architecture/admin-api-contract.md.
Migration202610190005 sau UserAdmin002; publication_status tách khỏi approved snapshot.
Quyền/khóa được kiểm trực tuyến. Script sync_career_catalog --approved-by nay yêu cầu
UUID Admin đang active và dùng audited RPC create/approve/publish; mỗi bước transaction
riêng, lỗi giữ nháp để xem lại. Dockerfile.admin dùng image hiện chạy giữ core/model,
không rollout candidate v3. Runbook doc/admin-implementation.md; chưa cloud migration/deploy.

## Lọc tiêu chí nghề — 2026-12-07

`catalog/career_curation.json` loại liên kết ESCO không phản ánh nghề thực tế (mỗi mục có mã quy tắc và lý do),
áp dụng khi dựng snapshot; bảng nguồn giữ nguyên, snapshot cũ bất biến. Xem trước không ghi DB:
`python scripts/sync_career_catalog.py --dry-run --report docs/career-curation-report.md`. Publish thật cần
`--approved-by <admin-uuid>` và tạo version mới cho nghề có thay đổi; kết quả đối chiếu cũ giữ version cũ.

## Nhãn tiêu chí nghề cụ thể — 2026-12-07

`catalog/career_labels.json` (`it-vn-labels-2026-12-07`) diễn đạt nhãn ESCO trừu tượng bằng từ khóa CV
(vd. `debug software` → `debugging or debug or bug fixing or …`); 2971/3772 tiêu chí đã đổi, 336 kỹ năng
mềm/tổ chức giữ nhãn ESCO (danh sách trong `docs/career-curation-report.md`). Mỗi nhãn được test là xác minh
được từ từng lựa chọn. Runtime cần `condition-evidence-v3.0.3`; đã publish v2/v3 cho 83 nghề.
