# Document Parser Service — Architecture Contract

## 1. Responsibility

Document Parser Service chịu trách nhiệm:

- Nhận yêu cầu parse CV (qua event từ Workflow Orchestrator).
- Validate file (định dạng PDF/DOCX, kích thước, checksum).
- Lưu raw file lên Object Storage.
- Trích xuất văn bản thô (Text Extraction) từ CV.
- Chuẩn hoá nội dung văn bản (Document Normalization).
- Gọi AI/LLM Provider để trích xuất Structured CV Data (education / experience / skills).
- Chuẩn hoá tên skills (Skill Normalization — alias, loại trùng, map về skill chuẩn).
- Lưu kết quả phân tích vào PostgreSQL.
- Publish kết quả (thành công hoặc lỗi) cho Workflow Orchestrator.

## 2. Out of Scope

Document Parser Service **không** chịu trách nhiệm:

- Matching CV với Career.
- Tính Matching Score.
- Phân tích Skill Gap.
- Career Recommendation.
- BERT Semantic Matching.
- Embedding / Vector Database.
- Advisor Chatbot / trả lời tư vấn.
- Quản lý trạng thái tổng thể của Workflow (đó là trách nhiệm của Workflow Orchestrator — service này chỉ xử lý 1 bước và báo kết quả).

## 3. Input Contract

Nhận event:

**`cv.parse.requested`**

```json
{
  "taskId": "task_001",
  "cvId": "cv_001",
  "fileUrl": "...",
  "fileType": "pdf"
}
```

| Field      | Type   | Bắt buộc | Ghi chú                                                   |
| ---------- | ------ | -------- | --------------------------------------------------------- |
| `taskId`   | string | ✅       | Dùng để trace xuyên suốt workflow                         |
| `cvId`     | string | ✅       | Tham chiếu bảng `cvs`                                     |
| `fileUrl`  | string | ✅       | Vị trí file gốc (chưa qua Object Storage của service này) |
| `fileType` | string | ✅       | `pdf` \| `docx`                                           |

## 4. Output Contract

### Success — Event `cv.parsed`

```json
{
  "taskId": "task_001",
  "cvId": "cv_001",
  "extractedData": {
    "education": [],
    "experience": [],
    "skills": []
  }
}
```

`extractedData.skills` **phải** là danh sách đã qua Skill Normalization (không trả skill thô chưa chuẩn hoá).

### Failure — Event `cv.parse.failed`

```json
{
  "taskId": "task_001",
  "cvId": "cv_001",
  "reason": "LLM_TIMEOUT",
  "message": "..."
}
```

`reason` dùng mã cố định (enum), không dùng câu tự do — hiện có: `CV_FILE_TYPE_NOT_SUPPORTED`, `CV_FILE_TOO_LARGE`, `LLM_TIMEOUT`, `LLM_RESPONSE_INVALID`. Thêm mã mới phải cập nhật lại contract này.

## 5. Data Contract

**Read**

- `skills` — tra cứu skill chuẩn/alias cho Skill Normalizer.

**Write**

- `cvs` — cập nhật metadata file (file_url, file_hash…) sau khi lưu Object Storage.
- `cv_analyses` — lưu `task_id`, `status`, `extracted_data` (json), `created_at`.

**Ràng buộc:**

- `cv_analyses.extracted_data` lưu Structured CV Data đã chuẩn hoá.
- **Không** có cột/field `embedding` — service này không sinh vector.
- Không được ghi vào bất kỳ bảng nào thuộc phạm vi Matcher & Gap (`career_recommendations`, `skill_gaps`, `career_skills`…).

## 6. Communication Contract

| Từ                    | Đến                       | Cách thức                                          |
| --------------------- | ------------------------- | -------------------------------------------------- |
| Workflow Orchestrator | Document Parser           | RabbitMQ event (`cv.parse.requested`)              |
| Document Parser       | Workflow Orchestrator     | RabbitMQ event (`cv.parsed` / `cv.parse.failed`)   |
| Document Parser       | AI/LLM Provider           | Synchronous HTTP API call (timeout 30s)            |
| Document Parser       | Object Storage (S3/MinIO) | SDK client (boto3)                                 |
| Document Parser       | PostgreSQL                | SQLAlchemy (đọc `skills`, ghi `cvs`/`cv_analyses`) |

Document Parser **không** gọi trực tiếp Matcher & Gap Analysis Service hay Advisor Chatbot Service — mọi điều phối đi qua Workflow Orchestrator.

## 7. Architecture Constraints

- Architecture style: **Pipeline**.
- Stack bắt buộc: Python 3.11 + FastAPI + Celery.
- RabbitMQ dùng cho giao tiếp bất đồng bộ (không gọi REST đồng bộ tới Workflow Orchestrator).
- **Không** sử dụng Vector DB / pgvector.
- **Không** sử dụng BERT trong Document Parser Service (BERT Semantic Matching thuộc Matcher & Gap Analysis Service).
- **Không** đưa logic Matching / Gap Analysis / Career Recommendation vào service này.
- Mọi thay đổi input/output event (thêm field, đổi tên event, đổi `reason` enum) phải cập nhật lại file contract này trước khi merge code.
