# Document Parser Service — Project Structure

**Port:** 8001 | **Framework:** FastAPI | **Language:** Python 3.11

## Cấu trúc thư mục

```
app/
├── main.py
├── core/
│   ├── config.py
│   └── logging.py
│
├── api/
│   └── internal_router.py          # GET /internal/parse/{cvId} (trạng thái, debug)
│
├── consumers/
│   └── parse_request_consumer.py   # consume "cv.parse.requested"
│
├── publishers/
│   └── parse_result_publisher.py   # publish "cv.parsed" / "cv.parse.failed"
│
├── services/
│   ├── file_validator.py
│   ├── text_extractor.py
│   ├── document_normalizer.py
│   ├── llm_client.py               # Structured CV Extractor (gọi AI/LLM Provider)
│   └── skill_normalizer.py         # chuẩn hoá tên skill về danh mục chuẩn
│
├── workers/
│   └── parse_worker.py             # Celery task chạy pipeline chính
│
├── repositories/
│   ├── cv_analysis_repository.py   # SQLAlchemy (không dùng pgvector)
│   └── skill_catalog_repository.py # tra cứu skill chuẩn + alias trong bảng `skills`
│
├── storage/
│   └── object_storage_client.py    # S3/MinIO client
│
└── models/
    └── cv_analysis.py
```

## API Endpoints (internal)

| Method | Path                           | Mô tả                                     |
| ------ | ------------------------------ | ----------------------------------------- |
| GET    | `/internal/parse/{cvId}`       | Debug/kiểm tra trạng thái parse của 1 CV  |
| POST   | `/internal/parse/{cvId}/retry` | Kích hoạt parse lại thủ công (vd sau lỗi) |

> Luồng chính không đi qua REST — được kích hoạt bởi message `cv.parse.requested` từ Workflow Orchestrator (xem tech.md).

## Component mới: Skill Normalizer

Chuẩn hoá tên skill trước khi lưu, để Matcher & Gap Analysis có thể exact-match dễ dàng hơn (giảm phụ thuộc vào BERT cho các trường hợp chỉ khác cách viết):

```
Skill Normalizer:
- Chuẩn hoá chữ hoa/thường, khoảng trắng
- Xử lý alias (bảng ánh xạ hoặc tra bảng `skills`)
- Loại bỏ skill trùng trong cùng 1 CV
- Map về skill chuẩn có sẵn trong database
```

Ví dụ:

```
ReactJS       → React
React.js      → React
SpringBoot    → Spring Boot
RESTful API   → REST API
My SQL        → MySQL
```

## Luồng dữ liệu — Pipeline xử lý một CV

```
Workflow Orchestrator --cv.parse.requested--> RabbitMQ --event--> Parse Request Consumer
Parse Request Consumer --dispatch--> Celery Worker --execute--> File Downloader
File Downloader --file content--> File Validation
File Validation --valid file--> Checksum & Duplicate Check
Checksum & Duplicate Check --new file--> Raw File Upload --raw file--> Object Storage
Checksum & Duplicate Check --duplicate checksum--> Reuse Previous Result
File Validation / LLM failure --cv.parse.failed--> Result Publisher
Celery Worker --process--> Text Extraction --plain text--> Document Normalizer
Document Normalizer --normalized document--> LLM Client (extraction request)
LLM Client --extraction request--> AI/LLM Provider (external)
AI/LLM Provider --structured data--> LLM Client (Structured CV Extractor)
LLM Client --raw skills--> Skill Normalizer
Skill Normalizer --normalized skills--> Parser Result Store --metadata/result--> PostgreSQL
Parser Result Store / Reuse Previous Result --cv.parsed--> Result Publisher --result event--> RabbitMQ --> Workflow Orchestrator
```

## Giao tiếp với service khác

- Workflow Orchestrator ↔ Document Parser: **async event** (parse job / result event "Parsed").
- Document Parser → AI/LLM Provider: **sync request** ra ngoài hệ thống (external dependency).
- Document Parser → Object Storage: lưu raw file (external dependency).
- Document Parser đọc bảng `skills` (danh mục skill chuẩn) để Skill Normalizer tra cứu — **không** tạo/lưu embedding.

## Dữ liệu liên quan (data.sql)

- `cvs` (file_url, file_type, version, file_hash, uploaded_at)
- `cv_analyses` (task_id, status, `extracted_data` json, created_at) — **không còn cột `embedding`**
- `skills` (đọc để tra cứu skill chuẩn/alias)
