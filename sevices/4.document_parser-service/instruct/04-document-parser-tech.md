# Document Parser Service — Tech Stack

**Port:** 8001 | **Language:** Python 3.11 | **Framework:** FastAPI + Celery

## Ngôn ngữ & Runtime

**Python 3.11 + FastAPI + Celery** — lý do chọn:

- Hệ sinh thái xử lý văn bản/AI mạnh (pdfplumber, python-docx, các SDK LLM đều native Python).
- Celery + broker (RabbitMQ/Redis) phù hợp cho job nặng, chạy lâu (extract + gọi LLM) mà không block service.

> **Không dùng Vector DB/pgvector** ở service này (và cả hệ thống, cho phiên bản đồ án hiện tại). BERT semantic matching chỉ được dùng bên **Matcher & Gap Analysis Service** — xem `05-matcher-gap-tech.md`.

## Framework & Thư viện

| Thư viện             | Mục đích                                                                  |
| -------------------- | ------------------------------------------------------------------------- |
| **FastAPI**          | REST nội bộ (debug/retry) + healthcheck                                   |
| **Celery**           | Chạy pipeline parse dạng background task                                  |
| **aio-pika / kombu** | Consume/publish message RabbitMQ                                          |
| **pdfplumber**       | Trích xuất text từ PDF                                                    |
| **python-docx**      | Trích xuất text từ DOCX                                                   |
| **boto3**            | Upload/download file trên S3/MinIO                                        |
| **LLM Provider SDK** | Gemini API (hoặc LLM provider được chọn) để trích xuất Structured CV Data |
| **SQLAlchemy**       | ORM đọc/ghi `cv_analyses`, `skills` (không cần pgvector)                  |
| **pydantic**         | Validate schema `extracted_data`                                          |

## Cấu hình Celery + RabbitMQ

```python
# core/config.py
CELERY_BROKER_URL = "amqp://guest:guest@rabbitmq:5672//"
CELERY_RESULT_BACKEND = "redis://redis:6379/0"
OBJECT_STORAGE_BUCKET = "cv-raw-files"
LLM_TIMEOUT_SECONDS = 30
MAX_FILE_SIZE_MB = 10
```

## File Validator

File:

```text
app/services/file_validator.py
```

Document Parser không nhận file trực tiếp thông qua FastAPI `UploadFile`.

Luồng chính nhận `fileUrl` từ event:

```text
Workflow Orchestrator
        │
        │ cv.parse.requested
        ▼
RabbitMQ
        │
        ▼
ParseRequestConsumer
        │
        ▼
Celery Worker
        │
        ▼
Download file từ fileUrl
        │
        ▼
FileValidator
```

Vì vậy `FileValidator` phải validate file content đã được tải về, không sử dụng `FastAPI UploadFile`.

### Allowed file types

Chỉ cho phép:

```python
ALLOWED_FILE_TYPES = {"pdf", "docx"}
```

### Maximum file size

```python
MAX_FILE_SIZE_MB = 10
```

### ValidationResult

Có thể định nghĩa:

```python
from dataclasses import dataclass


@dataclass
class ValidationResult:
    ok: bool
    reason: str | None = None
```

### FileValidator

```python
class FileValidator:

    def validate(
        self,
        file_content: bytes,
        file_type: str
    ) -> ValidationResult:

        if file_type.lower() not in ALLOWED_FILE_TYPES:
            return ValidationResult(
                ok=False,
                reason="CV_FILE_TYPE_NOT_SUPPORTED"
            )

        file_size = len(file_content)

        if file_size > MAX_FILE_SIZE_MB * 1024 * 1024:
            return ValidationResult(
                ok=False,
                reason="CV_FILE_TOO_LARGE"
            )

        return ValidationResult(ok=True)
```

### Input

`FileValidator` nhận:

| Parameter      | Type     | Mô tả                                                |
| -------------- | -------- | ---------------------------------------------------- |
| `file_content` | `bytes`  | Nội dung file đã download                            |
| `file_type`    | `string` | Loại file từ `cv.parse.requested`: `pdf` hoặc `docx` |

Ví dụ:

```python
file_content = object_storage_client.download(file_url)

validation = file_validator.validate(
    file_content=file_content,
    file_type=file_type
)
```

### Validation flow

```text
fileUrl
   │
   ▼
Download File
   │
   ▼
file_content: bytes
   │
   ├── file_type không phải pdf/docx
   │       ↓
   │   CV_FILE_TYPE_NOT_SUPPORTED
   │
   ├── size > 10 MB
   │       ↓
   │   CV_FILE_TOO_LARGE
   │
   └── hợp lệ
           ↓
       Continue Pipeline
```

### Checksum

Sau khi file được tải về và vượt qua validation cơ bản, Worker tính SHA-256:

```python
import hashlib

file_hash = hashlib.sha256(file_content).hexdigest()
```

Checksum được sử dụng để kiểm tra CV đã tồn tại hay chưa.

Checksum không được sử dụng để tạo embedding hoặc vector.

### Important implementation rule

Không sử dụng:

```python
from fastapi import UploadFile
```

cho workflow parsing chính.

Không thiết kế:

```python
validate(file: UploadFile)
```

vì Document Parser không nhận multipart file upload từ Workflow Orchestrator.

Workflow chính phải sử dụng:

```text
fileUrl → download → bytes → validate
```

FastAPI chỉ cung cấp các internal API như health check, status và retry.

## LLM Client — trích xuất structured data (Structured CV Extractor)

```python
class LLMClient:
    def __init__(self, client, timeout: int = LLM_TIMEOUT_SECONDS):
        self.client = client
        self.timeout = timeout

    async def extract_structured_data(self, text: str) -> dict:
        prompt = f"""
        Trích xuất thông tin CV sau thành JSON với 3 khoá: education, experience, skills.
        Chỉ trả JSON, không thêm giải thích.

        CV:
        {text}
        """
        response = await asyncio.wait_for(
            self.client.generate_content(prompt),  # ví dụ dùng Gemini API
            timeout=self.timeout,
        )
        return json.loads(response.text)
```

## Skill Normalizer

```python
SKILL_ALIASES = {
    "reactjs": "React",
    "react.js": "React",
    "springboot": "Spring Boot",
    "restful api": "REST API",
    "my sql": "MySQL",
}

class SkillNormalizer:
    def __init__(self, skill_catalog_repo: SkillCatalogRepository):
        self.skill_catalog_repo = skill_catalog_repo

    def normalize(self, raw_skills: list[str]) -> list[str]:
        normalized = set()
        for raw in raw_skills:
            key = raw.strip().lower()
            canonical = SKILL_ALIASES.get(key) or self.skill_catalog_repo.find_canonical(key)
            if canonical:
                normalized.add(canonical)
        return sorted(normalized)
```

## Celery Task — pipeline chính

```python
@celery_app.task(bind=True, max_retries=3)
def process_cv(self, cv_id: str, task_id: str):
    validation = file_validator.validate(load_file(cv_id))
    if not validation.ok:
        publisher.publish_failed(task_id, cv_id, validation.reason)
        return

    file_url = object_storage_client.upload(cv_id)
    plain_text = text_extractor.extract(cv_id)
    normalized = document_normalizer.normalize(plain_text)

    try:
        extracted_data = asyncio.run(llm_client.extract_structured_data(normalized))
    except asyncio.TimeoutError:
        publisher.publish_failed(task_id, cv_id, "LLM_TIMEOUT")
        return
    except LlmResponseError:
        publisher.publish_failed(task_id, cv_id, "LLM_RESPONSE_INVALID")
        return

    extracted_data["skills"] = skill_normalizer.normalize(extracted_data["skills"])
    cv_analysis_repository.save(cv_id, extracted_data)
    publisher.publish_parsed(task_id, cv_id, extracted_data)
```

## Repository — lưu kết quả (không còn embedding)

```python
class CvAnalysisRepository:
    def save(self, cv_id: str, extracted_data: dict):
        with self.session() as db:
            db.execute(
                update(CvAnalysis)
                .where(CvAnalysis.cv_id == cv_id)
                .values(extracted_data=extracted_data, status="done")
            )
            db.commit()
```
