# Workflow Orchestrator — Product

> **Service:** Workflow Orchestrator  
> **System:** AI CV Career Advisor  
> **Version:** 1.0

---

## 1. Vai trò trong hệ thống

Workflow Orchestrator là **"nhạc trưởng"** của toàn bộ hệ thống AI CV Career Advisor. Service này điều phối **tiến trình bất đồng bộ** kể từ khi ứng viên upload CV cho tới khi có kết quả phân tích + gợi ý nghề nghiệp + lộ trình học tập.

**Nguyên tắc cốt lõi:** Các service nghiệp vụ (Document Parser, Matcher & Gap Analysis, Advisor Chatbot) **KHÔNG tự gọi lẫn nhau**. Mọi điều phối đều đi qua Workflow Orchestrator thông qua Event Bus (RabbitMQ).

---

## 2. Người dùng / Bên gọi

| Bên gọi                        | Mục đích                               | Giao thức      |
| ------------------------------ | -------------------------------------- | -------------- |
| API Gateway                    | Start workflow khi user upload CV      | Sync REST      |
| API Gateway                    | Poll trạng thái workflow theo `taskId` | Sync REST      |
| Document Parser Service        | Gửi event kết quả parse                | Async RabbitMQ |
| Matcher & Gap Analysis Service | Gửi event kết quả matching             | Async RabbitMQ |
| Notification Adapter           | Nhận event để gửi email                | Async RabbitMQ |
| Admin                          | Cancel / Force retry workflow          | Sync REST      |

---

## 3. Nghiệp vụ chính (Business Flow)

### 3.1. Happy Path (Luồng thành công)

### 3.2. Failure Path (Luồng thất bại)

---

## 4. Trạng thái workflow

### 4.1. Trạng thái kỹ thuật (Workflow States)

| State           | Ý nghĩa                        | Chuyển tiếp sang        |
| --------------- | ------------------------------ | ----------------------- |
| `PENDING`       | Vừa tạo, chờ dispatch task     | PARSING                 |
| `PARSING`       | Đang chờ Document Parser xử lý | MATCHING, RETRYING      |
| `MATCHING`      | Đang chờ Matcher tính toán     | ANALYZING_GAP, RETRYING |
| `ANALYZING_GAP` | Đang phân tích skill gap       | COMPLETED, RETRYING     |
| `COMPLETED`     | Workflow thành công            | (kết thúc)              |
| `FAILED`        | Workflow thất bại vĩnh viễn    | (kết thúc)              |
| `RETRYING`      | Đang trong quá trình retry     | PARSING, FAILED         |
| `CANCELLED`     | Bị admin hủy                   | (kết thúc)              |

### 4.2. Trạng thái nghiệp vụ (cho Client Polling)

| Status       | Ý nghĩa        | Map từ State                               |
| ------------ | -------------- | ------------------------------------------ |
| `QUEUED`     | Đang chờ xử lý | PENDING                                    |
| `PROCESSING` | Đang xử lý     | PARSING, MATCHING, ANALYZING_GAP, RETRYING |
| `DONE`       | Hoàn thành     | COMPLETED                                  |
| `FAILED`     | Thất bại       | FAILED, CANCELLED                          |

---

## 5. Input / Output nghiệp vụ

### 5.1. Input

| Nguồn           | Dữ liệu                              | Format     |
| --------------- | ------------------------------------ | ---------- |
| API Gateway     | CV metadata (userId, cvId, file ref) | JSON sync  |
| Document Parser | Kết quả parse hoặc lỗi               | JSON async |
| Matcher Service | Kết quả matching hoặc lỗi            | JSON async |
| Admin           | Cancel/Force retry request           | JSON sync  |

### 5.2. Output

| Đích                 | Dữ liệu                           | Format     |
| -------------------- | --------------------------------- | ---------- |
| API Gateway          | `taskId` + trạng thái workflow    | JSON sync  |
| Document Parser      | Command `cv.parse.requested`      | JSON async |
| Matcher Service      | Command `match.requested`         | JSON async |
| Notification Adapter | Event `workflow.completed/failed` | JSON async |
| User cuối            | Email thông báo                   | Email      |

---

## 6. Không thuộc phạm vi (Out of Scope)

Orchestrator **KHÔNG** chịu trách nhiệm:

- ❌ Trích xuất/chuẩn hoá nội dung CV → Document Parser Service
- ❌ Tính matching score, skill gap, ranking career → Matcher Service
- ❌ Gọi trực tiếp AI/LLM Provider hay BERT model → Python AI Service
- ❌ Xử lý chat/tư vấn với user → Advisor Chatbot Service
- ❌ Gọi HTTP đồng bộ tới Document Parser/Matcher (mọi điều phối qua event)
- ❌ Chứa business logic parse/match (chỉ điều phối + theo dõi trạng thái)

---

## 7. Business Rules

| Rule             | Chi tiết                                                                                      |
| ---------------- | --------------------------------------------------------------------------------------------- |
| **Retry**        | Tối đa 3 lần, backoff exponential: 5s → 30s → 2m                                              |
| **DLQ**          | Sau 3 lần retry vẫn fail → đẩy vào `dlq.workflow` + status = FAILED                           |
| **Idempotency**  | Key theo `taskId + step` (Redis TTL 24h); không xử lý trùng event                             |
| **Timeout**      | Mỗi bước tối đa 5 phút; vượt → coi như fail → retry                                           |
| **Notification** | Gửi email bất đồng bộ, KHÔNG block workflow chính nếu email lỗi                               |
| **Compensation** | Nếu parse xong nhưng match fail → giữ kết quả parse, không rollback                           |
| **Progress**     | Progress = 0% (PENDING), 20% (PARSING), 60% (MATCHING), 80% (ANALYZING_GAP), 100% (COMPLETED) |

---

## 8. Acceptance Criteria

| #   | Tiêu chí                                          | Cách kiểm tra                |
| --- | ------------------------------------------------- | ---------------------------- |
| 1   | Upload CV → nhận `taskId` trong < 200ms           | Load test với 100 concurrent |
| 2   | Poll status trả về đúng state hiện tại            | Integration test             |
| 3   | Retry đúng 3 lần khi Parser fail                  | Mock Parser fail 3 lần       |
| 4   | Vào DLQ sau 3 lần fail                            | Check queue `dlq.workflow`   |
| 5   | Idempotent — gửi cùng event 2 lần chỉ xử lý 1 lần | Gửi duplicate event          |
| 6   | Email gửi khi workflow COMPLETED                  | Mock Notification Adapter    |
| 7   | Admin cancel → state = CANCELLED                  | Call API cancel              |
| 8   | Audit log đầy đủ trong `workflow_histories`       | Query DB                     |
