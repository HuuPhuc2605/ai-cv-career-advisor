# AI CV Career Advisor

## Chạy đăng nhập → upload PDF/DOCX → JSON

Hướng dẫn chạy toàn bộ runtime bằng Docker: **[DOCKER_README.md](DOCKER_README.md)**. Hướng dẫn frontend: **[frontend/docs/local-demo.md](frontend/docs/local-demo.md)**.

Frontend đã nối User, Gateway, Workflow, Parser và Matcher. Sau đăng nhập, mở **Đối chiếu CV**, tải CV và JD tùy chọn, kiểm tra/xác nhận nội dung; khi không có JD, chọn nghề đã duyệt trong DB trước khi chấm. Kết quả có điểm, khoảng thiếu và dẫn chứng. Xem [hướng dẫn matching](frontend/docs/matching-guide.md) về điều kiện dữ liệu và kiểm chứng. Chat/chỉnh sửa bằng Advisor vẫn là demo.

Hệ thống **phân tích CV và định hướng nghề nghiệp bằng AI**, giúp người dùng hiểu rõ năng lực hiện tại, tìm kiếm những vị trí nghề nghiệp phù hợp, xác định các kỹ năng còn thiếu và xây dựng lộ trình học tập phù hợp với mục tiêu nghề nghiệp.

---

## 📌 Giới thiệu

Việc lựa chọn nghề nghiệp phù hợp có thể gặp nhiều khó khăn, đặc biệt đối với sinh viên và người mới bắt đầu đi làm. Người dùng thường không biết CV của mình đang phù hợp với vị trí nào, còn thiếu kỹ năng gì và nên học gì tiếp theo.

**AI CV Career Advisor** được xây dựng nhằm hỗ trợ giải quyết vấn đề này bằng cách kết hợp **AI và các kỹ thuật phân tích dữ liệu** để phân tích nội dung CV và đưa ra các đề xuất nghề nghiệp.

Hệ thống không chỉ đưa ra kết quả nghề nghiệp phù hợp mà còn giải thích mức độ phù hợp, xác định **Skill Gap** và đề xuất **Learning Path** cho người dùng.

---

## 🎯 Mục tiêu dự án

- Phân tích thông tin từ CV của người dùng.
- Tự động trích xuất các kỹ năng, học vấn, kinh nghiệm và dự án.
- Đề xuất các nghề nghiệp phù hợp với hồ sơ người dùng.
- Tính toán mức độ phù hợp giữa CV và nghề nghiệp.
- Xác định các kỹ năng người dùng còn thiếu.
- Đề xuất lộ trình học tập để cải thiện kỹ năng.
- Hỗ trợ người dùng định hướng nghề nghiệp dựa trên dữ liệu CV.

---

## ✨ Chức năng chính

### 👤 Quản lý người dùng

- Đăng ký tài khoản.
- Đăng nhập và đăng xuất.
- Quản lý thông tin cá nhân.
- Quản lý CV.

### 📄 Phân tích CV

- Upload CV.
- Đọc và trích xuất nội dung CV.
- Phân tích thông tin cá nhân.
- Phân tích học vấn.
- Phân tích kinh nghiệm.
- Trích xuất kỹ năng.
- Phân tích các dự án và chứng chỉ.

### 🤖 AI Analysis

Hệ thống sử dụng AI/LLM để hỗ trợ hiểu và phân tích nội dung CV.

Quy trình dự kiến:

```text
CV
 ↓
Text Extraction
 ↓
LLM
 ↓
Structured CV Data
 ↓
Skill Extraction
 ↓
Embedding
 ↓
Semantic Matching
```

### 💼 Career Recommendation

Hệ thống so sánh thông tin trong CV với dữ liệu nghề nghiệp để:

- Xác định các nghề nghiệp phù hợp.
- Tính Matching Score.
- Xếp hạng các nghề nghiệp.
- Giải thích lý do đề xuất.

Ví dụ:

```text
Backend Developer        87%
Fullstack Developer      78%
DevOps Engineer          65%
Data Analyst             42%
```

### 📊 Skill Gap Analysis

Hệ thống so sánh:

```text
Kỹ năng hiện tại
        +
Kỹ năng yêu cầu của nghề nghiệp
        ↓
     Skill Gap
```

Ví dụ:

```text
Có:
✓ Java
✓ Spring Boot
✓ MySQL
✓ REST API

Còn thiếu:
△ Docker
△ Redis
△ Microservices
```

### 🛣️ Learning Path

Dựa trên mục tiêu nghề nghiệp và Skill Gap, hệ thống đề xuất các kỹ năng nên học theo thứ tự phù hợp.

Ví dụ:

```text
Java
 ↓
Spring Boot
 ↓
REST API
 ↓
Docker
 ↓
Redis
 ↓
Microservices
 ↓
AWS
```

---

## 🧠 Công nghệ AI

Dự án không tập trung vào việc tự huấn luyện một mô hình LLM từ đầu.

Thay vào đó, hệ thống dự kiến sử dụng các mô hình AI/LLM có sẵn để xử lý ngôn ngữ và phân tích nội dung CV.

Các thành phần AI dự kiến:

- **LLM** – hiểu và phân tích nội dung CV.
- **CV Parsing** – chuyển nội dung CV thành dữ liệu có cấu trúc.
- **Skill Extraction** – trích xuất kỹ năng.
- **Embedding** – biểu diễn CV và nghề nghiệp dưới dạng vector.
- **Semantic Matching** – xác định mức độ tương đồng.
- **Matching Score** – tính mức độ phù hợp.

---

## 🏗️ Định hướng kiến trúc

Hệ thống được thiết kế theo hướng phân tách các thành phần để dễ phát triển, bảo trì và mở rộng.

Kiến trúc tổng quan dự kiến:

```text
                    ┌──────────────┐
                    │     User     │
                    └──────┬───────┘
                           │
                           ▼
                    ┌──────────────┐
                    │   Frontend   │
                    └──────┬───────┘
                           │
                           ▼
                    ┌──────────────┐
                    │   Backend    │
                    └──────┬───────┘
                           │
             ┌─────────────┼─────────────┐
             │             │             │
             ▼             ▼             ▼
        User/CV       Career/Skill    AI Service
        Management     Management         │
                                         │
                                  ┌──────┴──────┐
                                  ▼             ▼
                                 LLM        Embedding
             │             │             │
             └─────────────┴─────────────┘
                           │
                           ▼
                    Business Logic
                           │
             ┌─────────────┼─────────────┐
             ▼             ▼             ▼
        Career          Skill Gap    Learning Path
     Recommendation
```

---

## 🧪 Testing

Dự án dự kiến áp dụng nhiều cấp độ kiểm thử:

- Unit Testing
- Integration Testing
- API Testing
- System Testing
- Security Testing
- Performance Testing
- AI Evaluation

Đối với AI, nhóm sẽ xây dựng các CV mẫu và kết quả mong đợi để đánh giá chất lượng phân tích và đề xuất của hệ thống.

---

## 🚀 DevOps

Dự án định hướng áp dụng các quy trình DevOps trong quá trình phát triển:

- Git / GitHub
- Branch Strategy
- Pull Request
- Code Review
- Docker
- CI/CD
- Automated Testing
- Logging
- Monitoring

---

## 🔄 Quy trình phát triển

Dự án được phát triển theo phương pháp **Agile/Scrum**.

Quá trình phát triển được chia thành các Sprint, trong đó mỗi Sprint tập trung hoàn thành một nhóm chức năng cụ thể.

Quy trình dự kiến:

```text
Product Backlog
      ↓
Sprint Planning
      ↓
Development
      ↓
Testing
      ↓
Sprint Review
      ↓
Retrospective
      ↓
Sprint tiếp theo
```

---

## 📚 Tài liệu dự án

Các tài liệu của dự án được tổ chức theo các nhóm:

```text
docs/
├── requirements/
├── architecture/
├── ai/
├── testing/
├── devops/
├── agile/
├── diagrams/
└── report/
```

Các sơ đồ dự kiến bao gồm:

- Use Case Diagram
- Activity Diagram
- Sequence Diagram
- Class Diagram
- ERD
- Architecture Diagram
- C4 Diagram
- Deployment Diagram

---

## 🛠️ Công nghệ dự kiến

> Công nghệ có thể được điều chỉnh trong quá trình phân tích và thiết kế.

### Frontend

- React / React Native

### Backend

- Java
- Spring Boot
- REST API

### Database

- MySQL

### AI

- LLM API
- Embedding
- Semantic Matching

### DevOps

- Git / GitHub
- Docker
- GitHub Actions

---

## 👥 Thành viên

| Thành viên | Vai trò |
|---|---|
| Phúc | Software Engineer |
| Tín | Software Engineer |

---

## 🚧 Trạng thái dự án

**Đang phát triển**

Dự án được thực hiện trong thời gian **15 tuần**, tập trung vào việc xây dựng một hệ thống Software Engineering hoàn chỉnh có tích hợp AI.

---

## 🎯 Định hướng phát triển

Trong tương lai, hệ thống có thể được mở rộng với:

- Phân tích CV theo từng ngành nghề.
- So sánh CV với Job Description.
- Theo dõi tiến độ học tập.
- AI Career Chatbot.
- Gợi ý việc làm phù hợp.
- Phân tích và cải thiện CV.
- Theo dõi sự thay đổi kỹ năng theo thời gian.

---

## 📌 Project Statement

> **AI CV Career Advisor là hệ thống ứng dụng AI nhằm phân tích CV, đánh giá mức độ phù hợp với các nghề nghiệp, xác định khoảng cách kỹ năng và đề xuất lộ trình học tập phù hợp, giúp người dùng có cơ sở rõ ràng hơn trong việc định hướng nghề nghiệp.**
