# CV Builder REST v1 — 2026-10-20

## Tên CV, mô tả repo có nguồn và tải trước — 2026-10-22

`profile.name` và `profile.targetRole` là nhãn bắt buộc của CV đã lưu. Danh sách
draft trả đủ hai trường cho các menu hiển thị tên + vị trí mục tiêu. Tên PDF tải
xuống được chuẩn hóa từ hai trường (loại separator/điều khiển), còn object key
trong storage dùng ID ngẫu nhiên.

Mục `repo-project-*` đọc nội dung GitHub thật tại SHA đã pin, gồm README và tệp
chức năng liên quan. Lưu citation đường dẫn/SHA và phạm vi đã đọc cạnh nội dung
draft để người dùng kiểm tra/chỉnh sửa; chỉ nội dung đã duyệt xuất PDF. Không
chạy mã repo, không đưa repo file/code/diff vào Gemini, và không khẳng định điều
mà nguồn không hỗ trợ. Nếu thiếu căn cứ thì yêu cầu người dùng bổ sung. Cấu trúc
snapshot, giới hạn byte/tệp và cách trình bày citation cần chốt trước code; không
nhét raw repo content vào profile.

`GET /github/repositories` tiếp tục trả 5 mục/cursor. Client prefetch tối đa 15
mục; cursor trang thứ tư chỉ được gọi sau thao tác “Xem thêm”. Các menu cá nhân
dùng cache volatile gắn account/session để hiển thị sẵn và làm mới nền. Cache
không bỏ qua owner/source/approval/version checks. Logout/đổi tài khoản xóa cache;
mutation thành công invalidates dữ liệu tương ứng. Chưa cần DDL cho tới khi schema
evidence repository được chốt.

## Thiết kế và xem trước PDF — 2026-10-21

Profile thêm `accentColor` (`#RRGGBB`, default `#094CB2`), `photoData` (default
chuỗi rỗng; data:image/jpeg;base64 hoặc data:image/png;base64, decoded <=24KB,
<=512px), `headlineDetails` (<=200 ký tự). Frontend crop160px; profile/hash/revision
lưu cùng các giá trị này, không DDL. `photoData` và `accentColor` loại khỏi Gemini.

`POST /cv-builder/drafts/{UUID}/pdf-preview` nhận
`{expectedVersion,profile,selections,sections}`. JWT/owner/citation/version kiểm
trước và sau render; nếu source GitHub tạm không khả dụng, endpoint chỉ dựng
snapshot draft owner-bound, còn generate/approve/export vẫn bắt buộc source hiện
tại. 200 application/pdf, no-store, inline. Không tạo revision,
job hoặc object và không thay approval. 409 nguồn/version đổi, 422 màu/ảnh/nội
dung/citation sai. Cùng renderer export; export vẫn chỉ dùng revision approved.
Gateway chỉ cho POST. Màu sáng được làm đậm cho chữ/icon, các nền dùng tint đồng bộ.
Thanh ngoại ngữ chỉ theo CEFR/bản ngữ tường minh; không suy năng lực từ repo.

Service 7 FastAPI/Python, Supabase RPC; worker polling durable queue, ReportLab A4.
Gateway `/api/cv-builder` → Builder8007 `/cv-builder`. JWT Supabase và user_access
ở cả Gateway/backend; userId suy từ JWT. Không có endpoint nội bộ qua Gateway.

| API | Nội dung |
| --- | --- |
| GET /cv-builder/drafts | 50 hồ sơ mới nhất của owner |
| DELETE /cv-builder/github-jobs | Optional `{ids:[UUID,...]}` (1–500) deletes selected owner jobs; no body deletes all. Validates the complete selection before mutation; returns `{deleted,all}`. Database triggers remove derived Builder drafts/PDF objects and Advisor chat context; requires Advisor `202610210004_github_bulk_delete.sql`. Keeps GitHub linked. |
| POST /cv-builder/drafts | id UUID, githubJobId UUID, cvRevisionId tùy chọn; 201/idempotent theo id+input |
| GET /cv-builder/drafts/{id} | Snapshot, đối chiếu, dữ liệu/phiên bản và jobs; chỉ owner |
| PUT /cv-builder/drafts/{id} | requestId UUID, expectedVersion integer, profile, selections, sections; cập nhật CAS và vô hiệu duyệt |
| POST /cv-builder/drafts/{id}/preview | expectedVersion; trả payload/hash đúng dữ liệu sẽ gửi LLM |
| POST /cv-builder/drafts/{id}/generate | requestId, expectedVersion, hash, acceptPartial; enqueue và consent cùng transaction |
| POST /cv-builder/drafts/{id}/approve | expectedVersion; tạo revision bất biến từ nội dung đang xem |
| POST /cv-builder/drafts/{id}/export | requestId, expectedVersion; enqueue PDF từ revision approved |
| GET /cv-builder/jobs/{id} | Trạng thái QUEUED/RUNNING/COMPLETED/FAILED, mã lỗi an toàn |
| GET /cv-builder/jobs/{id}/pdf | Owner/approval/version kiểm lại trước và sau đọc private storage; source snapshot được dùng khi GitHub tạm unavailable; application/pdf |
| DELETE /cv-builder/drafts/{id} | 202/deletionPending; xóa dữ liệu ngay, object cleanup bền vững sau lease; GET drafts bỏ hồ sơ đã xóa |
| GET /cv-builder/deletions/{id} | deleted/deletionPending sau storage cleanup, owner-bound |

Profile: name, contact, targetRole, education, language vi/en, projects (đều tự khai).
Sections: [{id,title,content,citations[]}], tối đa 30 mục/60000 ký tự; nguồn cv:*
hoặc user:* hoặc github:* đã chọn và mine/partial với implementation/contribution.
Technology-only chỉ để xem xét, không tự thêm như kỹ năng đã thực hiện.
Không có CV: nhãn not_applicable; có CV: present/not_found/needs_clarification.

400/422 input; 401 JWT; 403 blocked; 404 khác owner/xóa/mất nguồn; 409 CAS,
requestId xung đột, consent đổi, lease hoặc nguồn thay; 503 hạ tầng/LLM.
Source snapshotHash và version gắn generation; thay đổi đầu vào chặn finish muộn.
Retry mạng cùng requestId; job FAILED không retry vô hạn, tạo requestId mới để thử lại.

Advisor thêm `POST /internal/cv-builder/evidence` body {userId,jobId}, header
X-CV-Builder-Assertion `timestamp:HMAC-SHA256(cv-builder:userId:jobId:timestamp)`;
key bí mật >=32 ký tự, constant-time, hạn30s và audience cv-builder. Origin cố định Builder.
Kiểm user_access + quyền GitHub online, sau đó RPC advisor_builder_evidence kiểm
connection generation/state/owner. Snapshot schemaVersion1 chỉ enum facts, SHA,
coverage, generation và jobId; không path/name/code/diff/token. Builder so sánh snapshot
JSON server và hash payload, không nhận snapshotHash từ client. Builder dùng RPC
này để kiểm lại binding trong transaction; quyền online kiểm trước/sau LLM/PDF.

`POST /internal/cv-builder/project-evidence` (2026-12-07) dùng cùng body/assertion, kiểm
user_access rồi RPC `advisor_builder_project_evidence` (cùng điều kiện owner/connection/
xóa, không gọi GitHub online vì Builder đã fence bằng `/evidence` trong cùng luồng). Trả
per repo COMPLETED: repositoryId, name, sha, project (mô tả README), findings{id, skill,
level, locations[{path, level, features}] ≤5, purposes}. `purposes` theo quy tắc với từ
vựng đóng (api, testing, database, authentication, caching, ui, containerization, messaging,
realtime, application_logic, dependency_declared). Dữ liệu này chỉ ở Builder: không đổi snapshot fence
và path/name không vào payload Gemini.
Migration `202612070002` thêm `resources {httpRoutes, items[{name, evidence[{kind, path, route?}]}]}`
per repo; Builder chỉ gửi `items[].name` (nhãn) và `restful` cho Gemini, không gửi path/route.
Migration `202612080001` thêm `applications {<skill>: {role: messaging|database, areas[{name,
evidence[{kind: broker|file|entity|table|collection|cache|key|route|page, path, route?, detail?}]}]}}`
per repo. Cặp skill → role: rabbitmq/kafka → messaging; mysql/postgresql/mongodb → database;
redis → caching; jwt/spring-security → authentication; react → ui (đợt 2); junit/jest/vitest/pytest →
testing; docker → containerization; socketio → realtime (đợt 3; evidence kind thêm test|service|event|namespace;
không cần migration mới);
endpoint lọc cặp/tên không hợp lệ. Builder chỉ gửi
`facts[].application` và `facts[].areas` (nhãn), không gửi path/detail. Vocabulary purposes thêm `messaging`.
Parser đọc qua hợp đồng advisor_context(kind=cv), owner-bound confirmed/superseded.

Advisor migration004 thêm collection-only khi cvRevisionId null; generate/chat
GitHub cũ vẫn cần CV. Không chỉnh migration002 đã phát hành: wrapper version mới
delegate các action cũ và xử lý collection-only riêng.

Builder migration001 cài purge trigger khi GitHub job bị xóa/CV nguồn bị xóa và
account tombstone. Trigger ghi cleanup object bền vững và xóa payload/revision/jobs
cùng transaction, chỉ Builder định nghĩa/ghi dữ liệu Builder. Worker cleanup chờ
lease tối đa+network deadline trước xóa để chặn orphan upload muộn; báo pending
thay vì xóa hoàn tất khi storage chưa xác nhận. Registry tombstone giữ lại sau dọn
để quét lại mỗi giờ; worker upload/finalize thất bại đăng ký cleanup lại kể cả job đã xóa.
Metadata bằng chứng file/repo/commit phục vụ UI lấy từ endpoint GitHub owner-bound,
tách khỏi payload LLM. Ngắt GitHub không purge giữ lịch sử,
chặn generation/approve/export/download mới; purge xóa cả lịch sử dẫn xuất.

Giới hạn: 2 active jobs/owner, lease120s, LLM timeout35s, storage15s, PDF<=6MB,
draft input<=64KB, worker1; provider errors không ghi nội dung/secret. Các giới hạn
đây là cấu hình bản đầu, chưa là benchmark/SLA. Không tự áp SQL cloud.

Tham khảo chọn renderer: [Unicode TTFont](https://docs.reportlab.com/reportlab/userguide/ch3_fonts/),
[Platypus](https://docs.reportlab.com/reportlab/userguide/ch5_platypus/),
[private buckets](https://supabase.com/docs/guides/storage/buckets/fundamentals).


## Pagination and profile/PDF format update (2026-10-21)

`GET /github/repositories?cursor=...` returns five repositories per page and an opaque continuation cursor. `GET /chat/contexts?kind=cv&before=<revisionId>` returns the next 20 confirmed CV revisions. The browser shows the first page and prefetched pages progressively; prefetch is volatile owner-session UI data and is not an authorization cache.

Profile v2 JSON: `{name,contact:{phone,email,address,github,linkedin,website,other},targetRole,summary,experience,education,projects,achievements,languages,skills:[{name,category,source,evidenceId?,evidenceLevel?,activityMonths?}],language}`. Legacy string `contact` is accepted and migrated in memory as `contact.other`. Contact and all content fields are optional; name and targetRole are required to generate. Skill categories are `programming_language`, `framework_technology`, and `tool_other`. GitHub skill entries require a currently selected evidence ID and are source-checked on save/generate.

PDF template is A4, two-column infographic with a contact/skills/languages sidebar and main CV sections, local Noto Sans and vector icons. Existing confirmed CV data is read as source segments into a new Builder draft; the original Parser revision is not changed. Structured Parser fields (name, target role, contact, summary, education, experience, projects, achievements, skills and language) are copied into the editable Builder profile, while unstructured source text remains cited sections. Repository activity months count distinct YYYY-MM values among dated references for a skill within collector limits. This is observed activity, not employment duration or professional experience. GitHub project text is a factual editable starter; it does not infer purpose or user role.

Privacy detail: locally generated `repo-project-*` sections are excluded from the Gemini payload. They are added to the reviewed Builder draft after generation using owner-bound repository metadata and selected skill evidence; the PDF link/name stays local unless the user chooses to include those values in their own `profile.projects` text.

## Dự án nổi bật từ repo — 2026-10-21

CV mới tự thêm mục Dự án nổi bật cho repo có kỹ năng đã được xác nhận mine/partial,
ngay khi chọn vai trò. Nội dung gồm tên repo, mô tả từ các dấu vết triển khai/chức năng
đã đọc, ngôn ngữ, công nghệ/công cụ và URL GitHub hợp lệ. Không suy diễn mục tiêu
sản phẩm, thành tích hoặc phần đóng góp từ dependency. Bản nháp chỉ có technology
nêu rõ công nghệ được ghi nhận và xác nhận, không khẳng định đã triển khai.
Giữ nội dung người dùng đã sửa khi tập citation không đổi; repo-project-* vẫn được
loại khỏi payload Gemini và phải lưu/duyệt trước khi xuất PDF.
