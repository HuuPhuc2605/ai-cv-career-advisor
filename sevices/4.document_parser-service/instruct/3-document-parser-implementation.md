\# Document Parser Service — Implementation Guide



\## 1. Mục đích tài liệu



Tài liệu này là hướng dẫn triển khai dành cho Developer/Copilot.



Developer phải đọc các tài liệu sau trước khi viết code:



1\. `03-document-parser-product.md`

2\. `03-document-parser-structure.md`

3\. `03-document-parser-tech.md`

4\. `03-document-parser-contract.md`

5\. `03-document-parser-implementation.md`



Trong đó:



\* `product.md` xác định nghiệp vụ và workflow.

\* `structure.md` xác định cấu trúc service.

\* `tech.md` xác định technology stack và thư viện.

\* `contract.md` xác định các contract và architecture constraints.

\* File này xác định cách triển khai các component.



Nếu có mâu thuẫn giữa code hiện tại và các tài liệu trên, không tự ý thay đổi architecture. Phải báo lại Architect trước.



\---



\# 2. Vai trò của Document Parser Service



Document Parser chịu trách nhiệm biến CV dạng PDF/DOCX thành Structured CV Data.



Input:



```text

cv.parse.requested

```



Output thành công:



```text

cv.parsed

```



Output thất bại:



```text

cv.parse.failed

```



Pipeline chính:



```text

RabbitMQ

&#x20;   │

&#x20;   ▼

Parse Request Consumer

&#x20;   │

&#x20;   ▼

Parse Worker

&#x20;   │

&#x20;   ├── File Validator

&#x20;   │

&#x20;   ├── Object Storage

&#x20;   │

&#x20;   ├── Text Extractor

&#x20;   │

&#x20;   ├── Document Normalizer

&#x20;   │

&#x20;   ├── LLM Client

&#x20;   │

&#x20;   ├── Skill Normalizer

&#x20;   │

&#x20;   ├── PostgreSQL

&#x20;   │

&#x20;   └── Result Publisher

```



Document Parser là một pipeline processor.



Service chỉ xử lý bước parse CV.



\---



\# 3. Những việc Developer được phép triển khai



Developer được triển khai:



\* Nhận `cv.parse.requested`.

\* Validate input event.

\* Download file từ `fileUrl`.

\* Kiểm tra loại file.

\* Kiểm tra kích thước file.

\* Tính SHA-256 checksum.

\* Kiểm tra CV trùng checksum.

\* Upload raw file vào S3/MinIO.

\* Extract text từ PDF.

\* Extract text từ DOCX.

\* Normalize text.

\* Gọi LLM Provider.

\* Validate JSON response của LLM.

\* Normalize skills.

\* Lưu kết quả vào PostgreSQL.

\* Publish `cv.parsed`.

\* Publish `cv.parse.failed`.

\* Retry task khi được yêu cầu.

\* Cung cấp health check.

\* Cung cấp API internal để kiểm tra trạng thái parse.

\* Viết unit test.

\* Viết integration test.

\* Viết contract test.

\* Dockerize service.



\---



\# 4. Những việc Developer KHÔNG được triển khai



Không implement các logic sau trong Document Parser:



```text

Matching Score

Skill Gap Analysis

Career Recommendation

Career Ranking

BERT Semantic Matching

Embedding Generation

Vector Database

pgvector

Advisor Chatbot

Career Skill Matching

```



Không tạo các bảng thuộc Matcher \& Gap Analysis.



Không gọi trực tiếp:



```text

Document Parser → Matcher \& Gap Analysis

Document Parser → Advisor Chatbot

```



Communication với các service workflow phải thông qua event contract.



\---



\# 5. Input Event



Document Parser nhận RabbitMQ event:



```text

cv.parse.requested

```



Payload:



```json

{

&#x20; "taskId": "task\_001",

&#x20; "cvId": "cv\_001",

&#x20; "fileUrl": "http://storage/input/cv\_001.pdf",

&#x20; "fileType": "pdf"

}

```



Schema:



| Field    | Type   | Required | Description                   |

| -------- | ------ | -------: | ----------------------------- |

| taskId   | string |      Yes | ID dùng để trace workflow     |

| cvId     | string |      Yes | ID của CV                     |

| fileUrl  | string |      Yes | URL/location của file đầu vào |

| fileType | string |      Yes | `pdf` hoặc `docx`             |



Developer phải tạo Pydantic schema để validate event.



Ví dụ:



```python

class CvParseRequested(BaseModel):

&#x20;   task\_id: str

&#x20;   cv\_id: str

&#x20;   file\_url: str

&#x20;   file\_type: Literal\["pdf", "docx"]

```



Tên field trong Python có thể dùng `snake\_case`, nhưng JSON event phải giữ contract:



```json

{

&#x20; "taskId": "...",

&#x20; "cvId": "...",

&#x20; "fileUrl": "...",

&#x20; "fileType": "..."

}

```



Không tự ý đổi contract.



\---



\# 6. Parse Request Consumer



File:



```text

app/consumers/parse\_request\_consumer.py

```



Responsibility:



1\. Connect RabbitMQ.

2\. Consume event `cv.parse.requested`.

3\. Parse JSON.

4\. Validate bằng Pydantic.

5\. Dispatch task cho Celery.

6\. Acknowledge message sau khi dispatch thành công.



Flow:



```text

RabbitMQ

&#x20;   │

&#x20;   │ cv.parse.requested

&#x20;   ▼

ParseRequestConsumer

&#x20;   │

&#x20;   ├── Validate Event

&#x20;   │

&#x20;   ▼

Celery process\_cv.delay(...)

```



Consumer không thực hiện toàn bộ parsing.



Consumer không gọi LLM.



Consumer không xử lý PDF/DOCX.



Consumer chỉ nhận message và dispatch background task.



\---



\# 7. Celery Worker



File:



```text

app/workers/parse\_worker.py

```



Task chính:



```python

process\_cv(task\_id, cv\_id, file\_url, file\_type)

```



Worker chịu trách nhiệm chạy pipeline.



Flow bắt buộc:



```text

process\_cv

&#x20;   │

&#x20;   ▼

Download File

&#x20;   │

&#x20;   ▼

Validate File

&#x20;   │

&#x20;   ▼

Calculate SHA-256

&#x20;   │

&#x20;   ▼

Check Duplicate

&#x20;   │

&#x20;   ├── Duplicate → Publish existing result

&#x20;   │

&#x20;   └── New File

&#x20;         │

&#x20;         ▼

&#x20;     Upload S3/MinIO

&#x20;         │

&#x20;         ▼

&#x20;     Extract Text

&#x20;         │

&#x20;         ▼

&#x20;     Normalize Text

&#x20;         │

&#x20;         ▼

&#x20;     Call LLM

&#x20;         │

&#x20;         ▼

&#x20;     Validate Structured Data

&#x20;         │

&#x20;         ▼

&#x20;     Normalize Skills

&#x20;         │

&#x20;         ▼

&#x20;     Save cv\_analysis

&#x20;         │

&#x20;         ▼

&#x20;     Publish cv.parsed

```



\---



\# 8. File Validation



File:



```text

app/services/file\_validator.py

```



Validator phải kiểm tra:



\### 8.1 File type



Cho phép:



```text

pdf

docx

```



Không cho phép:



```text

txt

jpg

png

xls

xlsx

zip

...

```



Nếu không hợp lệ:



```text

CV\_FILE\_TYPE\_NOT\_SUPPORTED

```



\### 8.2 File size



Maximum:



```text

10 MB

```



Nếu vượt quá:



```text

CV\_FILE\_TOO\_LARGE

```



\### 8.3 Checksum



Tính:



```text

SHA-256

```



Checksum được dùng để phát hiện CV đã upload trước đó.



Không dùng checksum để tạo embedding.



\---



\# 9. Duplicate CV



Business rule:



```text

Checksum trùng

&#x20;       ↓

Không parse lại

&#x20;       ↓

Lấy kết quả phân tích cũ

&#x20;       ↓

Publish cv.parsed

```



Không gọi:



```text

TextExtractor

LLM

SkillNormalizer

```



cho CV đã có kết quả hợp lệ.



Ví dụ:



```text

CV A

hash = abc123

analysis = DONE

```



User upload lại cùng nội dung:



```text

CV B

hash = abc123

```



System phải sử dụng kết quả của CV A thay vì gọi LLM lại.



Nếu không tìm thấy analysis hợp lệ tương ứng với checksum, tiếp tục pipeline bình thường.



\---



\# 10. Object Storage



File:



```text

app/storage/object\_storage\_client.py

```



Sử dụng:



```text

S3 / MinIO

```



SDK:



```text

boto3

```



Responsibility:



\* Upload raw CV.

\* Download file nếu cần.

\* Trả về storage URL/key.



Không đưa business logic parse vào storage client.



Storage client chỉ xử lý storage.



Ví dụ:



```python

class ObjectStorageClient:



&#x20;   def upload(

&#x20;       self,

&#x20;       file\_content: bytes,

&#x20;       object\_key: str,

&#x20;       content\_type: str

&#x20;   ) -> str:

&#x20;       ...

```



Object key nên có cấu trúc rõ ràng, ví dụ:



```text

cvs/{cv\_id}/{file\_hash}.{extension}

```



Developer có thể điều chỉnh implementation nhưng không thay đổi business contract.



\---



\# 11. Text Extractor



File:



```text

app/services/text\_extractor.py

```



Responsibility:



```text

PDF/DOCX

&#x20;  ↓

Plain Text

```



PDF:



```text

pdfplumber

```



DOCX:



```text

python-docx

```



Interface đề xuất:



```python

class TextExtractor:



&#x20;   def extract(

&#x20;       self,

&#x20;       file\_content: bytes,

&#x20;       file\_type: str

&#x20;   ) -> str:

&#x20;       ...

```



Không đưa LLM vào TextExtractor.



Không normalize skill trong TextExtractor.



Không thực hiện matching trong TextExtractor.



\---



\# 12. Document Normalizer



File:



```text

app/services/document\_normalizer.py

```



Input:



```text

plain\_text

```



Output:



```text

normalized\_text

```



Mục đích:



\* Loại bỏ khoảng trắng dư thừa.

\* Chuẩn hóa newline.

\* Loại bỏ header/footer lặp nếu có thể xác định.

\* Giữ lại nội dung có ý nghĩa của CV.

\* Không làm thay đổi nội dung skill thành canonical skill.



Ví dụ:



```text

"Java   Spring Boot\\n\\n\\n MySQL"

```



có thể trở thành:



```text

"Java Spring Boot\\nMySQL"

```



DocumentNormalizer không được làm:



```text

ReactJS → React

```



Việc này thuộc SkillNormalizer.



\---



\# 13. LLM Client



File:



```text

app/services/llm\_client.py

```



Responsibility:



```text

Normalized CV Text

&#x20;       ↓

LLM

&#x20;       ↓

Structured CV Data

```



LLM chỉ thực hiện extraction.



Expected structure:



```json

{

&#x20; "education": \[],

&#x20; "experience": \[],

&#x20; "skills": \[]

}

```



LLM không thực hiện:



```text

Matching

Gap Analysis

Career Recommendation

BERT Matching

Embedding

```



\---



\# 14. Structured CV Data



Structured CV Data tối thiểu phải có:



```json

{

&#x20; "education": \[],

&#x20; "experience": \[],

&#x20; "skills": \[]

}

```



Ví dụ:



```json

{

&#x20; "education": \[

&#x20;   {

&#x20;     "school": "Industrial University of Ho Chi Minh City",

&#x20;     "degree": "Software Engineering",

&#x20;     "year": 2026

&#x20;   }

&#x20; ],

&#x20; "experience": \[

&#x20;   {

&#x20;     "company": "Arito",

&#x20;     "role": "Developer",

&#x20;     "years": 1

&#x20;   }

&#x20; ],

&#x20; "skills": \[

&#x20;   "Java",

&#x20;   "Spring Boot",

&#x20;   "MySQL",

&#x20;   "ReactJS"

&#x20; ]

}

```



Sau Skill Normalizer:



```json

{

&#x20; "education": \[

&#x20;   {

&#x20;     "school": "Industrial University of Ho Chi Minh City",

&#x20;     "degree": "Software Engineering",

&#x20;     "year": 2026

&#x20;   }

&#x20; ],

&#x20; "experience": \[

&#x20;   {

&#x20;     "company": "Arito",

&#x20;     "role": "Developer",

&#x20;     "years": 1

&#x20;   }

&#x20; ],

&#x20; "skills": \[

&#x20;   "Java",

&#x20;   "Spring Boot",

&#x20;   "MySQL",

&#x20;   "React"

&#x20; ]

}

```



`skills` trong output cuối cùng không được chứa alias nếu alias đó đã map được về canonical skill.



\---



\# 15. LLM Response Validation



Không được tin tưởng trực tiếp response của LLM.



Flow:



```text

LLM Response

&#x20;    │

&#x20;    ▼

Parse JSON

&#x20;    │

&#x20;    ▼

Validate Pydantic Schema

&#x20;    │

&#x20;    ├── Valid → Continue

&#x20;    │

&#x20;    └── Invalid → Failure

```



Developer phải xử lý tối thiểu:



```text

Invalid JSON

Missing education

Missing experience

Missing skills

Wrong data type

Null response

Empty response

```



Không được dùng:



```python

json.loads(response.text)

```



mà không có validation phía sau.



Nên sử dụng Pydantic schema.



Ví dụ:



```python

class Education(BaseModel):

&#x20;   school: str | None = None

&#x20;   degree: str | None = None

&#x20;   year: int | None = None





class Experience(BaseModel):

&#x20;   company: str | None = None

&#x20;   role: str | None = None

&#x20;   years: float | None = None





class ExtractedCvData(BaseModel):

&#x20;   education: list\[Education]

&#x20;   experience: list\[Experience]

&#x20;   skills: list\[str]

```



Nếu schema LLM thay đổi, phải cập nhật contract trước.



\---



\# 16. LLM Timeout



Timeout:



```text

30 seconds

```



Nếu LLM không trả kết quả trong 30 giây:



```text

cv.parse.failed

```



với:



```json

{

&#x20; "reason": "LLM\_TIMEOUT"

}

```



Không publish `cv.parsed`.



Không lưu status `done`.



\---



\# 17. Skill Normalizer



File:



```text

app/services/skill\_normalizer.py

```



Responsibility:



```text

Raw Skills

&#x20;   ↓

Normalize

&#x20;   ↓

Canonical Skills

```



Các bước:



1\. Trim whitespace.

2\. Normalize case.

3\. Normalize common formatting.

4\. Resolve alias.

5\. Lookup skill catalog.

6\. Remove duplicate.

7\. Return canonical skill list.



Ví dụ:



```text

ReactJS

React.js

react js

```



→



```text

React

```



Ví dụ:



```text

SpringBoot

spring boot

```



→



```text

Spring Boot

```



Ví dụ:



```text

My SQL

mysql

MySQL

```



→



```text

MySQL

```



\---



\# 18. Skill Catalog



Repository:



```text

app/repositories/skill\_catalog\_repository.py

```



Document Parser chỉ đọc:



```text

skills

```



Không tạo skill mới trong quá trình parse.



Không tự động insert skill mới từ LLM vào database.



Nếu skill không tồn tại trong catalog:



```text

canonical = None

```



Developer phải tuân theo business rule đã thống nhất cho unknown skill.



Không được tự ý đưa unknown skill vào Matcher database.



\---



\# 19. PostgreSQL Repository



Repositories:



```text

app/repositories/

├── cv\_analysis\_repository.py

└── skill\_catalog\_repository.py

```



Document Parser cần:



\### Read



```text

skills

```



\### Write



```text

cvs

cv\_analyses

```



Không truy cập:



```text

career\_skills

skill\_gaps

career\_recommendations

```



hoặc các bảng thuộc Matcher \& Gap Analysis.



\---



\# 20. cv\_analyses



Repository chịu trách nhiệm lưu:



```text

task\_id

cv\_id

status

extracted\_data

created\_at

```



`extracted\_data` phải là Structured CV Data sau khi normalize skill.



Ví dụ:



```json

{

&#x20; "education": \[...],

&#x20; "experience": \[...],

&#x20; "skills": \[

&#x20;   "Java",

&#x20;   "Spring Boot",

&#x20;   "MySQL"

&#x20; ]

}

```



Không lưu:



```text

embedding

vector

matching\_score

gap\_score

career\_score

```



\---



\# 21. Parse Status



Tối thiểu cần hỗ trợ:



```text

processing

done

failed

```



Flow:



```text

processing

&#x20;   │

&#x20;   ├── success → done

&#x20;   │

&#x20;   └── failure → failed

```



Không dùng status của `cv\_analyses` để quản lý toàn bộ workflow.



Workflow status thuộc Workflow Orchestrator.



\---



\# 22. Event Publisher



File:



```text

app/publishers/parse\_result\_publisher.py

```



Publisher có 2 loại message.



\## Success



Event:



```text

cv.parsed

```



Payload:



```json

{

&#x20; "taskId": "task\_001",

&#x20; "cvId": "cv\_001",

&#x20; "extractedData": {

&#x20;   "education": \[],

&#x20;   "experience": \[],

&#x20;   "skills": \[]

&#x20; }

}

```



\## Failure



Event:



```text

cv.parse.failed

```



Payload:



```json

{

&#x20; "taskId": "task\_001",

&#x20; "cvId": "cv\_001",

&#x20; "reason": "LLM\_TIMEOUT",

&#x20; "message": "LLM request timed out after 30 seconds"

}

```



\---



\# 23. Error Codes



Các error code hiện tại:



```text

CV\_FILE\_TYPE\_NOT\_SUPPORTED

CV\_FILE\_TOO\_LARGE

LLM\_TIMEOUT

```



Không dùng:



```text

reason = "something went wrong"

```



`reason` phải là enum.



Nếu cần thêm error code:



1\. Xác định business requirement.

2\. Cập nhật `contract.md`.

3\. Cập nhật implementation.

4\. Cập nhật test.

5\. Cập nhật documentation.



Không tự ý thêm error code chỉ vì implementation gặp exception.



\---



\# 24. Unexpected Exception



Các exception kỹ thuật như:



```text

S3 unavailable

RabbitMQ unavailable

PostgreSQL unavailable

PDF parser exception

DOCX parser exception

Invalid JSON

```



không được tự ý biến thành một business error code mới.



Developer phải:



\* log exception.

\* giữ correlation/task information.

\* xử lý retry nếu phù hợp.

\* đảm bảo message không bị mất.

\* báo Architect nếu cần một error code nghiệp vụ mới.



\---



\# 25. Retry



Celery task có thể retry các lỗi hạ tầng transient.



Ví dụ:



```text

Temporary S3 error

Temporary PostgreSQL connection error

Temporary RabbitMQ error

```



Không retry vô hạn.



Maximum:



```text

3 retries

```



Các lỗi business validation như:



```text

CV\_FILE\_TYPE\_NOT\_SUPPORTED

CV\_FILE\_TOO\_LARGE

```



không retry.



LLM timeout hiện tại publish:



```text

cv.parse.failed

```



Nếu sau này muốn retry LLM timeout tự động, phải cập nhật architecture/contract trước.



\---



\# 26. Idempotency



Message RabbitMQ có thể được giao lại.



Do đó processing phải idempotent.



Identity chính của một processing request:



```text

taskId + cvId

```



Nếu request đã hoàn thành:



```text

taskId + cvId

```



thì không được tạo thêm một analysis duplicate.



Developer phải kiểm tra trạng thái trước khi thực hiện các bước có side effect.



Các side effect cần chú ý:



```text

S3 upload

cv update

cv\_analysis insert/update

event publish

```



\---



\# 27. Internal API



File:



```text

app/api/internal\_router.py

```



API:



```http

GET /internal/parse/{cvId}

```



Dùng để:



\* kiểm tra trạng thái parse.

\* debug nội bộ.



Không dùng API này làm workflow chính.



API:



```http

POST /internal/parse/{cvId}/retry

```



Dùng để:



\* kích hoạt parse lại thủ công.

\* chủ yếu phục vụ trường hợp parse failed.



Retry phải tạo/dispatch lại parse request theo đúng event contract.



Không gọi trực tiếp `process\_cv()` từ API bằng cách bypass kiến trúc event nếu không có lý do rõ ràng.



\---



\# 28. FastAPI



`main.py` chịu trách nhiệm:



\* Create FastAPI application.

\* Register internal router.

\* Health check.

\* Initialize dependencies cần thiết.



FastAPI không thực hiện pipeline parsing trực tiếp.



Không viết:



```python

@app.post("/parse")

async def parse():

&#x20;   # extract PDF

&#x20;   # call LLM

&#x20;   # save DB

```



vì điều này làm REST trở thành workflow chính.



Workflow chính phải đi qua:



```text

RabbitMQ → Consumer → Celery Worker

```



\---



\# 29. Configuration



Không hard-code credentials.



Các giá trị cần lấy từ environment variables:



```text

DATABASE\_URL

RABBITMQ\_URL

REDIS\_URL

S3\_ENDPOINT

S3\_ACCESS\_KEY

S3\_SECRET\_KEY

S3\_BUCKET

LLM\_API\_KEY

LLM\_MODEL

LLM\_TIMEOUT\_SECONDS

MAX\_FILE\_SIZE\_MB

```



Default:



```text

LLM\_TIMEOUT\_SECONDS=30

MAX\_FILE\_SIZE\_MB=10

```



Không commit API key/password vào Git.



\---



\# 30. Logging



Mỗi processing request phải log tối thiểu:



```text

taskId

cvId

step

status

duration

error

```



Ví dụ:



```text

taskId=task\_001

cvId=cv\_001

step=TEXT\_EXTRACTION

status=SUCCESS

duration=1.24s

```



LLM request log không được ghi toàn bộ CV hoặc API key vào log.



\---



\# 31. Dependency Direction



Các component nên phụ thuộc theo hướng:



```text

Consumer

&#x20;  ↓

Worker

&#x20;  ↓

Services

&#x20;  ↓

Repositories / Storage / External Provider

```



Không để:



```text

Repository → Worker

Storage → Consumer

LLMClient → Workflow Orchestrator

TextExtractor → Database

```



Service business logic không được phụ thuộc trực tiếp vào FastAPI request object.



\---



\# 32. Suggested Interfaces



Developer nên tạo interface rõ ràng cho các dependency chính.



Ví dụ:



```python

class TextExtractor:

&#x20;   def extract(

&#x20;       self,

&#x20;       file\_content: bytes,

&#x20;       file\_type: str

&#x20;   ) -> str:

&#x20;       ...





class DocumentNormalizer:

&#x20;   def normalize(self, text: str) -> str:

&#x20;       ...





class LLMClient:

&#x20;   async def extract\_structured\_data(

&#x20;       self,

&#x20;       text: str

&#x20;   ) -> ExtractedCvData:

&#x20;       ...





class SkillNormalizer:

&#x20;   def normalize(

&#x20;       self,

&#x20;       skills: list\[str]

&#x20;   ) -> list\[str]:

&#x20;       ...





class ObjectStorageClient:

&#x20;   def upload(

&#x20;       self,

&#x20;       content: bytes,

&#x20;       object\_key: str,

&#x20;       content\_type: str

&#x20;   ) -> str:

&#x20;       ...

```



Mục tiêu là từng component có trách nhiệm rõ ràng và dễ unit test.



\---



\# 33. Dependency Injection



Không khởi tạo trực tiếp toàn bộ dependency bên trong business logic.



Không nên:



```python

def process\_cv():

&#x20;   db = create\_database()

&#x20;   s3 = boto3.client(...)

&#x20;   llm = GeminiClient(...)

```



Nên sử dụng dependency/configuration layer để dễ:



\* testing.

\* thay provider.

\* mock dependency.

\* thay database/storage.



\---



\# 34. Testing Requirements



Developer phải viết test cho các trường hợp chính.



\## File Validator



```text

PDF hợp lệ

DOCX hợp lệ

TXT không hợp lệ

File > 10MB

File <= 10MB

```



\## Skill Normalizer



```text

ReactJS → React

React.js → React

SpringBoot → Spring Boot

My SQL → MySQL

Duplicate skills → một skill

```



\## Text Extractor



```text

PDF → text

DOCX → text

Unsupported type → error

```



\## LLM Client



```text

Valid JSON

Invalid JSON

Missing field

Wrong type

Timeout

Empty response

```



\## Duplicate



```text

Same checksum + existing analysis

→ không gọi LLM

→ trả lại kết quả cũ

```



\## Pipeline



```text

Success

Validation failure

LLM timeout

Unexpected exception

```



\## Contract Test



Verify:



```text

cv.parse.requested

cv.parsed

cv.parse.failed

```



đúng schema.



\---



\# 35. Definition of Done



Document Parser chỉ được xem là hoàn thành khi:



\* \[ ] Service chạy được bằng Python 3.11.

\* \[ ] FastAPI startup thành công.

\* \[ ] Health check hoạt động.

\* \[ ] RabbitMQ consumer hoạt động.

\* \[ ] `cv.parse.requested` được consume.

\* \[ ] Event schema được validate.

\* \[ ] Celery worker hoạt động.

\* \[ ] PDF được validate.

\* \[ ] DOCX được validate.

\* \[ ] File > 10MB bị reject.

\* \[ ] SHA-256 checksum được tính.

\* \[ ] Duplicate CV được phát hiện.

\* \[ ] Raw file được upload lên S3/MinIO.

\* \[ ] PDF text extraction hoạt động.

\* \[ ] DOCX text extraction hoạt động.

\* \[ ] Document normalization hoạt động.

\* \[ ] LLM structured extraction hoạt động.

\* \[ ] LLM timeout 30s được xử lý.

\* \[ ] LLM response được validate bằng schema.

\* \[ ] Skill normalization hoạt động.

\* \[ ] `cv\_analyses` được lưu đúng cấu trúc.

\* \[ ] Không sinh embedding.

\* \[ ] Không sử dụng Vector DB.

\* \[ ] Không sử dụng BERT.

\* \[ ] `cv.parsed` được publish khi thành công.

\* \[ ] `cv.parse.failed` được publish khi thất bại.

\* \[ ] Internal status API hoạt động.

\* \[ ] Retry API hoạt động.

\* \[ ] Unit tests pass.

\* \[ ] Integration tests pass.

\* \[ ] Contract tests pass.

\* \[ ] Docker build thành công.

\* \[ ] Không có secret/API key trong source code.



\---



\# 36. Thứ tự triển khai



Developer không nên viết toàn bộ service một lần.



Triển khai theo thứ tự:



\### Phase 1 — Project Setup



```text

FastAPI

Celery

RabbitMQ

Redis

SQLAlchemy

Pydantic

configuration

logging

```



\### Phase 2 — Database



```text

SQLAlchemy models

database connection

repositories

```



\### Phase 3 — Messaging



```text

RabbitMQ consumer

event schemas

publisher

```



\### Phase 4 — File Processing



```text

File Validator

Object Storage

Text Extractor

Document Normalizer

```



\### Phase 5 — AI



```text

LLM Client

Structured CV Schema

LLM timeout

LLM response validation

```



\### Phase 6 — Skill



```text

Skill Catalog Repository

Skill Normalizer

```



\### Phase 7 — Pipeline



```text

Celery process\_cv

duplicate handling

status handling

error handling

```



\### Phase 8 — Internal API



```text

GET /internal/parse/{cvId}

POST /internal/parse/{cvId}/retry

```



\### Phase 9 — Testing



```text

Unit

Integration

Contract

```



\### Phase 10 — Docker



```text

Dockerfile

environment configuration

local integration

```



\---



\# 37. Quy tắc khi Copilot gặp yêu cầu chưa rõ



Nếu Developer/Copilot gặp một requirement chưa được định nghĩa rõ:



Không tự suy đoán business rule.



Ví dụ không tự quyết định:



```text

Có nên lưu unknown skill không?

Có nên retry LLM timeout không?

Có nên tạo skill mới không?

Có nên publish event khác không?

Có nên thêm database column không?

```



Thay vào đó:



```text

1\. Xác định ambiguity.

2\. Ghi rõ assumption nếu cần để tiếp tục development.

3\. Báo Architect.

4\. Chỉ implement sau khi decision được xác nhận.

```



\---



\# 38. Architecture Invariants



Các rule sau được xem là bất biến trong phiên bản hiện tại:



```text

Document Parser = CV Parsing Pipeline



RabbitMQ = asynchronous communication



Celery = background processing



PostgreSQL = parser result persistence



S3/MinIO = raw CV storage



LLM = structured CV extraction



Skill Normalizer = canonical skill mapping



BERT = Matcher \& Gap Analysis



Embedding = không sử dụng trong phiên bản hiện tại



Vector DB = không sử dụng trong phiên bản hiện tại



Workflow Orchestrator = quản lý workflow tổng thể

```



Developer không được phá vỡ các invariant này khi implement.



\---



\# 39. Expected Final Architecture



Sau khi implementation hoàn thành, architecture phải tương ứng với:



```text

&#x20;                 ┌─────────────────────────┐

&#x20;                 │ Workflow Orchestrator   │

&#x20;                 └────────────┬────────────┘

&#x20;                              │

&#x20;                              │ cv.parse.requested

&#x20;                              ▼

&#x20;                      ┌───────────────┐

&#x20;                      │    RabbitMQ   │

&#x20;                      └───────┬───────┘

&#x20;                              │

&#x20;                              ▼

&#x20;                   ┌─────────────────────┐

&#x20;                   │ ParseRequestConsumer│

&#x20;                   └──────────┬──────────┘

&#x20;                              │

&#x20;                              ▼

&#x20;                   ┌─────────────────────┐

&#x20;                   │    Celery Worker    │

&#x20;                   │    process\_cv()     │

&#x20;                   └──────────┬──────────┘

&#x20;                              │

&#x20;             ┌────────────────┼─────────────────┐

&#x20;             │                │                 │

&#x20;             ▼                ▼                 ▼

&#x20;      FileValidator     TextExtractor     ObjectStorage

&#x20;             │                │                 │

&#x20;             │                ▼                 │

&#x20;             │       DocumentNormalizer         │

&#x20;             │                │                 │

&#x20;             │                ▼                 │

&#x20;             │           LLM Client             │

&#x20;             │                │                 │

&#x20;             │                ▼                 │

&#x20;             │        Skill Normalizer          │

&#x20;             │                │                 │

&#x20;             └────────────────┼─────────────────┘

&#x20;                              │

&#x20;                              ▼

&#x20;                        PostgreSQL

&#x20;                              │

&#x20;                              ▼

&#x20;                     ParseResultPublisher

&#x20;                              │

&#x20;                              │ cv.parsed

&#x20;                              ▼

&#x20;                 ┌─────────────────────────┐

&#x20;                 │ Workflow Orchestrator   │

&#x20;                 └─────────────────────────┘

```



Đây là architecture mà implementation phải hướng tới.



Không được tự ý chuyển pipeline thành:



```text

REST → Document Parser → Matcher

```



hoặc:



```text

Document Parser → BERT

```



hoặc:



```text

Document Parser → Vector DB

```



\---



\# 40. Developer Instruction



Developer/Copilot phải thực hiện theo nguyên tắc:



```text

READ

&#x20; ↓

UNDERSTAND

&#x20; ↓

CHECK EXISTING REPOSITORY

&#x20; ↓

IDENTIFY AMBIGUITIES

&#x20; ↓

PROPOSE IMPLEMENTATION PLAN

&#x20; ↓

IMPLEMENT

&#x20; ↓

TEST

&#x20; ↓

VERIFY AGAINST CONTRACT

```



Trước khi viết code lớn, Developer phải kiểm tra:



```text

\- Existing repository

\- Existing database schema

\- Existing Docker configuration

\- Existing environment configuration

\- Existing RabbitMQ configuration

\- Existing PostgreSQL configuration

```



Không tạo lại infrastructure đã tồn tại nếu có thể tái sử dụng.



Không thay đổi service khác chỉ để làm Document Parser dễ implement hơn.



Nếu cần thay đổi contract hoặc architecture, phải dừng và báo Architect.



\---



\# 41. Final Developer Goal



Mục tiêu cuối cùng của Developer là tạo ra một Document Parser Service có thể:



```text

Receive CV Parse Request

&#x20;       ↓

Validate CV

&#x20;       ↓

Store Raw CV

&#x20;       ↓

Extract Text

&#x20;       ↓

Normalize Document

&#x20;       ↓

Extract Structured CV Data using LLM

&#x20;       ↓

Normalize Skills

&#x20;       ↓

Persist Result

&#x20;       ↓

Publish Parse Result

```



và đảm bảo:



```text

Correct

Testable

Idempotent

Observable

Maintainable

Contract-compliant

```



Trong mọi trường hợp, Developer phải ưu tiên các tài liệu architecture contract làm source of truth thay vì tự đưa ra quyết định kiến trúc mới.



