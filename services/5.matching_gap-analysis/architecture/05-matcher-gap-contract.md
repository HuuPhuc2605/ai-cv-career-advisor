# Matcher & Gap Analysis Service — Architecture Contract

## Runtime v2 — 2026-10-14 (thay các giả định runtime cũ dưới đây)

### History — 2026-10-15

Migration004 thêm index và RPC service_role-only `matcher_history`; phụ thuộc Parser history007 (original_filename). GET `/matches?mode=&status=&cursor=&limit=` trả metadata `{items,nextCursor}`,20 mặc định/50 tối đa; state/score gắn attempt hiện tại của task. GET `/matches/{taskId}/history` trả metadata và envelope `matcher_jd_read` gốc. Superseded vẫn xem result/rubric cũ; không dùng revision mới để validate evidence. Đầu vào đã xóa/tombstone/cross-owner không đọc được. Không chạy E5 hoặc ghi kết quả khi xem. Đây là lịch sử lượt matching theo task, không snapshot riêng từng retry kỹ thuật; dữ liệu gốc không có kho từng attempt để khôi phục. Workflow sở hữu tiến trình, Parser sở hữu document/revision.

`app.main`/`app.jd_main`: Python3.12, E5-small CPU pin revision/checksum, offline;
Supabase RPC thay SQLAlchemy cho luồng người dùng. SQL/skill-ranking cũ chỉ còn baseline
ở `legacy_main`. Không tự phân tích nghề chưa được người dùng xác nhận.

Input: DIRECT `career_matching`, `matching.jd.requested` hoặc
`matching.reference.requested`, `{taskId,attempt}` (integer >=0). Metadata input chỉ
là hint; RPC claim đọc revision confirmed/owner, đích JD hoặc catalog version đã duyệt,
workflow MATCHING/attempt/tombstone. Queue `matcher.v2.requested`, malformed đi
`matcher.v2.invalid`. Legacy `match.requested` không được runtime v2 tự nhận vì chưa
có exact revision/target confirmation; tạo input qua Workflow API mới.

Output: `matching.completed`/`matching.failed`, `{taskId,attempt,resultId,eventId,
recommendations:[],gaps:[],reason,permanent}`. Các array compatibility trong event
không phải dữ liệu chi tiết; GET `/matches/{taskId}` trả result có requirements,
outcome met/partial/not_evidenced, sourceId/quote, jdEvidence, mandatoryGaps, score,
scoreVersion/modelRevision, mode và reference metadata. Không suy proficiency từ
cosine. Duration chỉ met khi nêu trực tiếp cùng kỹ năng; multiple durations không
suy đoán. Điểm evidence-v1.1/rubric và threshold .82 cần evaluation riêng.

Failure codes: MATCH_INPUT_INVALID, MATCH_INPUT_UNAVAILABLE,
MATCH_REFERENCE_UNAVAILABLE, INPUT_SUPERSEDED, MATCH_RETRY_EXHAUSTED. Failure này
permanent; Workflow ghi MATCHING→RETRYING→FAILED trong một transaction, không dispatch
parse lại. Lỗi kỹ thuật runtime release/backoff, lease120s, tối đa3 failures/attempt.

Data: Matcher sở hữu matcher_catalog_versions/matcher_jd_runs/matcher_jd_outbox.
Workflow sở hữu workflow_jd_inputs và workflow state; Parser sở hữu cvs/revisions.
Atomic result+outbox, publisher confirm/mandatory, stable eventId, at least once;
late/replayed command không tạo result mới. Account tombstone khóa claim/read/finish;
cleanup xóa Matcher result/outbox, không thay xác nhận xóa toàn hệ thống.

Public health/ready; authenticated Supabase JWT `/careers` và `/matches/{taskId}`.
Workflow POST `/internal/workflows/matches` tạo task owner-bound requestId; nhận đúng
một jdRevisionId/referenceId cùng cvRevisionId. RequestId đổi khi input đổi. Xem
[runbook/migration](../README.md) và [verification](../docs/runtime-verification.md).
## Matching Algorithm Rules

1. Normalize candidate skills và required skills trước khi matching.
2. Exact Match được thực hiện trước.
3. Chỉ các required skill chưa exact-match mới được đưa vào BERT.
4. BERT trả semantic_score từ 0–1 bằng cosine similarity.
5. Nếu semantic_score >= SEMANTIC_THRESHOLD → semantic match.
6. Matching Score:
   final_score =
   WEIGHT_EXACT * exact_score +
   WEIGHT_SEMANTIC * semantic_score
7. Threshold và weight phải lấy từ config.
8. Không tự suy diễn required_level hoặc importance nếu DB là NULL.
9. Không tự dùng BERT để xác định proficiency.
10. Gap Analysis dùng rule-based, không dùng AI để quyết định gap.

## 1. Responsibility

Matcher & Gap Analysis Service chịu trách nhiệm:

- Nhận yêu cầu matching cho một user đã có CV parse xong.
- Xây dựng danh sách skill của ứng viên (Candidate Profile Builder) từ Structured CV Data, upsert vào `user_skills`.
- Xây dựng danh sách skill yêu cầu của từng career (Job Requirement Builder) từ `careers`/`career_skills`.
- Chuẩn hoá skill (Skill Normalizer) để đảm bảo hai phía so sánh cùng chuẩn tên.
- So khớp bằng Exact Match + BERT Semantic Matching (chỉ cho skill không trùng chính xác).
- Tính Matching Score bằng Rule-based Scoring (kết hợp exact + semantic theo trọng số).
- Phân tích Skill Gap (kỹ năng thiếu, mức hiện tại vs yêu cầu, độ ưu tiên).
- Xếp hạng career theo điểm, lưu kết quả, publish sự kiện kết quả cho Workflow Orchestrator.

## 2. Out of Scope

Matcher & Gap Analysis Service **không** chịu trách nhiệm:

- Trích xuất/chuẩn hoá nội dung CV từ file gốc (thuộc Document Parser Service).
- Gọi AI/LLM Provider để trích xuất structured data (chỉ Document Parser mới gọi).
- Sinh/lưu embedding hay dùng Vector DB/pgvector cho toàn bộ CV.
- Xử lý chat/tư vấn (thuộc Advisor Chatbot Service).
- Quản lý trạng thái tổng thể của workflow (`queued/processing/done/failed` — thuộc Workflow Orchestrator).

## 3. Input Contract

Nhận event:

**`match.requested`**

```json
{ "taskId": "task_9f21", "userId": "usr_123" }
```

| Field     | Bắt buộc | Ghi chú                                             |
| ----------- | -------- | ------------------------------------------------------ |
| `taskId`    | ✅       | Dùng để publish lại kết quả đúng task                     |
| `userId`    | ✅       | Dùng để load `cv_analyses.extracted_data` mới nhất của user |

## 4. Output Contract

**Success — Event `career.matched`**

```json
{
  "taskId": "task_9f21",
  "recommendations": [
    { "careerId": "car_01", "title": "Backend Developer", "score": 0.87, "rank": 1 }
  ],
  "gaps": [
    {
      "careerId": "car_01",
      "skillId": "skl_12",
      "skillName": "Docker",
      "currentLevel": "none",
      "requiredLevel": "intermediate",
      "priority": 1
    }
  ]
}
```

**Failure — Event `match.failed`**

```json
{ "taskId": "task_9f21", "userId": "usr_123", "reason": "NO_CANDIDATE_SKILLS", "message": "..." }
```

`reason` dùng mã cố định (enum) — hiện có: `NO_CANDIDATE_SKILLS`, `CAREER_CATALOG_EMPTY`. Thêm mã mới phải cập nhật lại contract này.

## 5. Data Contract

**Read:**
- `cv_analyses` (`extracted_data.skills` — nguồn skill thô đã chuẩn hoá sơ bộ từ Document Parser)
- `skills`, `careers`, `career_skills`

**Write:**
- `user_skills` — upsert skill của ứng viên (map từ `extracted_data.skills` sang `skill_id`, `source = "cv"`)
- `career_recommendations` (matching_score, rank)
- `skill_gaps` (current_level, required_level, priority)

**Ràng buộc:** không ghi vào `cvs`, `cv_analyses` (chỉ đọc), `chat_sessions`, `chat_messages`.

## 6. Communication Contract

| Từ                     | Đến                        | Cách thức                  |
| ------------------------ | ------------------------------ | ------------------------------ |
| Workflow Orchestrator      | Matcher & Gap Analysis Service   | Async event (RabbitMQ, `match.requested`) |
| Matcher & Gap Analysis      | Workflow Orchestrator             | Async event (RabbitMQ, `career.matched`/`match.failed`) |
| Matcher & Gap Analysis      | Advisor Chatbot Service            | Đọc gián tiếp qua PostgreSQL (không gọi API trực tiếp) |
| Matcher & Gap Analysis      | PostgreSQL                         | SQLAlchemy                        |

Matcher & Gap Analysis **không** gọi AI/LLM Provider bên ngoài — BERT model chạy in-process (local inference), không qua network call.

## 7. Architecture Constraints

- Architecture style: **Layered**.
- Stack bắt buộc: Python 3.11 + FastAPI.
- BERT Semantic Matching chỉ chạy cho các cặp skill KHÔNG có exact match (tối ưu chi phí tính toán) — không chạy tràn lan cho mọi cặp.
- **Không** dùng Vector DB/pgvector — similarity tính on-demand, không lưu vector vào DB.
- Trọng số Rule-based Scoring (exact/semantic) và ngưỡng semantic threshold phải khai báo tập trung (config), không hard-code rải rác; thay đổi trọng số phải ghi chú lại trong `tech.md`.
- Không đưa logic trích xuất CV hay gọi LLM Provider vào service này.
- Model BERT cụ thể dùng chung một phiên bản duy nhất trong toàn service (không mix nhiều model khác nhau) để kết quả nhất quán.
- Thêm/đổi `reason` enum, event schema phải cập nhật lại contract này trước khi merge code.

## Sửa điểm từ bằng chứng chưa xác minh — 2026-10-14

Người dùng báo tất cả outcome partial nhưng score50. Nguyên nhân rubric cũ cộng0.5 mỗi partial gồm cả semantic relatedness. Rubric verified-evidence-v2 chỉ met nhận1; partial/not_evidenced nhận0, giữ category weights và mẫu số toàn yêu cầu. Partial chỉ giữ dẫn chứng liên quan để kiểm tra, không suy ra đã đáp ứng. Version mới gắn kết quả mới; không ghi đè kết quả lịch sử. UI giải thích quy tắc và cho tạo lượt đối chiếu mới trên revision đã xác nhận. Kiểm thử cosine0.99 với yêu cầu senior/10years vẫn score0; một met/một partial nhận50. Không tuyên bố baseline xác minh được mọi yêu cầu phức tạp.

## Matcher accuracy local-first — 2026-10-14

Người dùng duyệt tách lõi xác minh và yêu cầu thực hiện kế hoạch. Đã tách text_rules/requirement_verifier khỏi truy hồi E5 trong JdMatcher, giữ JobProcessor/API/RPC và deploy env. Rubric condition-evidence-v3: AND nhiều đoạn, OR đơn giản, phủ định mệnh đề, thời lượng cùng kỹ năng, bằng cấp/chuyên ngành nêu rõ; điều kiện mơ hồ/seniority/proficiency unsupported, không cộng điểm từ cosine. verificationStatus optional giữ response cũ tương thích. Baseline v2 đóng băng để evaluation local dùng cùng E5 pin. Dataset16 ca synthetic development, humanReviewed=false; baseline false-met2/missed-met5, candidate0/0, citation sai0; không phải held-out accuracy. 52 tests, local PostgreSQL/PostgREST/RabbitMQ/E5 hai mode/replay/ownership/lease/superseded/tombstone đạt. Artifact ứng viên cvision-matcher:accuracy-v3, không rollout cloud trước khi người duyệt nhãn/báo cáo quality. Runbook services/5.matching_gap-analysis/docs/accuracy-local-deploy.md. API fixture HTTPS transport chỉ test, không hạ validation production. Quyết định không thêm LLM, không sửa dữ liệu/điểm lịch sử. Giai đoạn quality held-out và ngưỡng còn cần đội đồ án; không đánh dấu hoàn tất hoặc tạo nhãn tự duyệt.


## Admin — 2026-10-19

Admin API theo root architecture/admin-api-contract.md: draft/version/approve/publish/
withdraw, kỹ năng, quan hệ snapshot và audit atomic. Published data bất biến,
publication_status chỉ chặn lựa chọn mới; pinned workflow dùng snapshot approved.
Không đổi model/score. RPC service_role kiểm user_require_admin sau global role lock.
MigrationAdmin005 sauUserAdmin002.

## Giải thích kết quả từng yêu cầu — 2026-12-06

`RequirementResult` thêm bốn trường **tùy chọn** (null hoặc vắng ở kết quả cũ, ở rubric v3 runtime):

| Trường | Giá trị | Ý nghĩa |
|---|---|---|
| `gap` | `missing_part`, `years_short`, `in_progress`, `degree_mismatch`, `level_unverifiable`, `condition_unverifiable`, `related_only`, `not_found` | Lý do chưa `met`; null khi `met` |
| `gapDetail` | chuỗi ≤ 300 | Ví dụ "Redux", "CV nêu 1 năm, yêu cầu 2 năm", "điều kiện thêm: tối ưu" |
| `basis` | `explicit`, `implied` | Cách xác lập `met`; null khi chưa `met` |
| `basisDetail` | chuỗi ≤ 300 | Suy luận đã dùng, ví dụ "ec2 ⇒ AWS" |

Chỉ rubric `condition-evidence-v3.1` (`app/services/jd_matcher_v31.py`) điền các trường này.
Với v3.0.3 chúng là null. Không đổi RPC/SQL (kết quả lưu JSON). Frontend kiểm tra giá
trị lúc chạy, sắp yêu cầu bắt buộc chưa đạt lên đầu và hiển thị "Còn thiếu…", "Suy ra từ CV…";
Advisor đưa các trường khác null vào ngữ cảnh nguồn `match:<id>`.

## Dẫn chứng: lọc dòng định danh và `evidenceKind` — 2026-12-07

Runtime đổi rubric thành `condition-evidence-v3.0.1` (kết quả cũ giữ `condition-evidence-v3`).
Trước khi truy xuất/xác minh, Matcher loại các dòng CV không phải nội dung: email, số điện thoại,
ngày tháng dạng d/m/y, link đứng riêng, dòng mở đầu bằng nhãn liên hệ ("Email:", "Địa chỉ:"…),
dòng không có từ, và dòng chứa `name`/`contact` do Parser trích xuất (trường tùy chọn của
`Document`). Citation vẫn là chuỗi con chính xác của nguồn.

`RequirementResult.evidenceKind` (tùy chọn): `verified` — đoạn do luật kiểm tra; `related` — chỉ
truy xuất E5 thấy gần nghĩa, không phải bằng chứng đáp ứng; null khi không có dẫn chứng. Frontend
hiển thị `related` là "Đoạn có thể liên quan (chưa xác minh)" và bỏ ký tự icon font (U+E000–U+F8FF)
khi hiển thị; Advisor nhận trường này trong ngữ cảnh `match:<id>`. Không đổi RPC/SQL.

`condition-evidence-v3.0.2` (2026-12-07): thêm bỏ tiêu đề mục CV khỏi dẫn chứng; dòng "liên quan" theo
E5 phải hơn dòng đứng thứ hai ít nhất `JD_RELATED_MARGIN` (mặc định 0.02). Không đổi cách tính điểm,
schema hay RPC.

`condition-evidence-v3.0.3` (2026-12-07): một kỹ năng chỉ xuất hiện bên trong tên kỹ năng dài hơn cùng
được liệt kê ("CSS" trong "LESS CSS", "SQL" trong "SQL Server", "AWS" trong "AWS CLI") không còn là điều
kiện riêng (khớp tên dài nhất). Kết quả benchmark JD đợt 1–3 không đổi so với v3.0.2. Tiêu chí nghề từ
catalog nay là danh sách từ khóa nối "or" (`catalog/career_labels.json`), mỗi dòng nguồn giữ `[ESCO: …]`.
Không đổi schema hay RPC; v3.1 (ứng viên) giữ quy tắc cũ.

## Đối chiếu JD cụ thể

Runtime mặc định bật `JD_USE_V31=true` cho job mới thuộc `specific_jd`.
Worker dùng bộ xác minh v3.1 với ngưỡng E5 0,87, không áp dụng margin.
Chỉ `met` được cộng điểm. Khi đổi từ `partial` sang `met`, tổng điểm có thể thay đổi.
Chế độ `career_reference` tiếp tục dùng v3.0.3 với ngưỡng và margin cấu hình riêng.
Không tính lại kết quả đã lưu. Để quay về v3.0.3, đặt `JD_USE_V31=false` trong
môi trường của Compose và tạo lại container matcher. Số liệu Silver chỉ phục vụ thử nghiệm, chưa có đánh giá chuyên gia.
