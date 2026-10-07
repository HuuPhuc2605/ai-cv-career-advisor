# Matcher & Gap Analysis Service — Architecture Contract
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
