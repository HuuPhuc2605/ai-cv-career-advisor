# Document Parser Service — Product & Workflow

## Mô tả sản phẩm

**Document Parser Service** biến một file CV thô (PDF/DOCX) thành dữ liệu có cấu trúc (học vấn, kinh nghiệm, kỹ năng đã chuẩn hoá), phục vụ cho Matcher & Gap Analysis và Advisor Chatbot.

> Lưu ý mô hình AI: service này **không sinh embedding/vector**. Phần semantic matching (BERT) thuộc về Matcher & Gap Analysis Service — Document Parser chỉ dùng LLM để trích xuất + chuẩn hoá tên kỹ năng.

### Quy tắc nghiệp vụ

| Điều kiện                  | Giá trị cho phép                          |
| ---------------------------- | -------------------------------------------- |
| Định dạng file               | `.pdf`, `.docx`                               |
| Kích thước tối đa            | 10 MB                                         |
| Checksum trùng (đã upload)   | Trả lại kết quả phân tích cũ, không parse lại |
| Timeout gọi AI/LLM Provider  | 30s, quá hạn → publish `cv.parse.failed`        |

## Workflow 1: Nhận & Validate CV

```
RabbitMQ --consume "cv.parse.requested"--> ParseConsumer
    │
    ▼
FileValidator.validate(cv)
    ├── Kiểm tra file_type ∈ {pdf, docx}
    ├── Kiểm tra size <= 10MB
    └── Tính file_hash, so khớp với cvs.file_hash đã có
    │
    ├─→ Không hợp lệ: publish "cv.parse.failed" { reason: "CV_FILE_TYPE_NOT_SUPPORTED" }
    │
    └─→ Hợp lệ: tiếp tục Workflow 2
```

## Workflow 2: Extract → Normalize → Gọi AI/LLM → Chuẩn hoá skill

```
ParseWorker.process(cvId)
    │
    ├─→ 1. Upload raw file lên Object Storage (S3/MinIO), lưu file_url
    │
    ├─→ 2. TextExtractor.extract(file)
    │       ├── PDF: pdfplumber
    │       └── DOCX: python-docx
    │       → plain_text
    │
    ├─→ 3. DocumentNormalizer.normalize(plain_text)
    │       → normalized_text (loại header/footer lặp, khoảng trắng thừa)
    │
    ├─→ 4. LLMClient.extractStructuredData(normalized_text)
    │       ├── Gọi AI/LLM Provider với prompt trích xuất JSON
    │       │   { education: [...], experience: [...], skills: [...] }
    │       └── Timeout 30s → nếu quá hạn: publish "cv.parse.failed" { reason: "LLM_TIMEOUT" }
    │
    ├─→ 5. SkillNormalizer.normalize(extractedData.skills)
    │       ├── Chuẩn hoá tên skill, xử lý alias (vd "ReactJS" → "React")
    │       ├── Loại bỏ skill trùng
    │       └── Map về skill chuẩn có sẵn trong bảng `skills`
    │
    ├─→ 6. Lưu vào cv_analyses (extracted_data đã gồm skills chuẩn hoá, status = "done" ở bước parse)
    │
    └─→ 7. Publish "cv.parsed" { taskId, extractedData }
```

## API/Event Response Example

### Event `cv.parsed`

```json
{
  "taskId": "task_9f21",
  "cvId": "cv_5567",
  "extractedData": {
    "education": [{ "school": "IUH", "degree": "Kỹ sư CNTT", "year": 2026 }],
    "experience": [{ "company": "Arito", "role": "Developer", "years": 1 }],
    "skills": ["Java", "Spring Boot", "MySQL", "REST API"]
  }
}
```

### Event `cv.parse.failed`

```json
{
  "taskId": "task_9f21",
  "cvId": "cv_5567",
  "reason": "CV_FILE_TYPE_NOT_SUPPORTED",
  "message": "Only PDF and DOCX files are supported"
}
```
