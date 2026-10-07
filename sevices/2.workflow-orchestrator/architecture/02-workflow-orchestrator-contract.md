# Workflow Orchestrator — Architecture Contract

> **Service:** Workflow Orchestrator  
> **Pattern:** Event-Driven Orchestration Saga  
> **Stack:** Java 17 + Spring Boot 3.2 + Spring StateMachine + Spring AMQP

---

## 1. Responsibility

Workflow Orchestrator chịu trách nhiệm:

- ✅ Nhận yêu cầu start workflow từ API Gateway, tạo `taskId` (UUID) và khởi tạo state = `PENDING`.
- ✅ Quản lý vòng đời workflow qua State Machine với 8 states: `PENDING → PARSING → MATCHING → ANALYZING_GAP → COMPLETED/FAILED`.
- ✅ Publish event `cv.parse.requested` cho Document Parser Service, chờ kết quả `cv.parsed` / `cv.parse.failed`.
- ✅ Publish event `match.requested` cho Matcher Service, chờ kết quả `career.matched` / `career.match.failed`.
- ✅ Retry với exponential backoff khi lỗi tạm thời; đẩy DLQ khi vượt quá 3 lần retry.
- ✅ Đảm bảo **idempotency** — không xử lý trùng event cho cùng `taskId + step`.
- ✅ Ghi audit log mọi transition vào bảng `workflow_histories`.
- ✅ Gửi thông báo qua Notification Adapter khi workflow hoàn thành/thất bại.
- ✅ Cung cấp API để client poll trạng thái theo `taskId`.

---

## 2. Out of Scope

Workflow Orchestrator **KHÔNG** chịu trách nhiệm:

- ❌ Trích xuất/chuẩn hoá nội dung CV → Document Parser Service
- ❌ Tính matching score, skill gap, xếp hạng career → Matcher Service
- ❌ Gọi trực tiếp AI/LLM Provider hay BERT model
- ❌ Xử lý chat/tư vấn → Advisor Chatbot Service
- ❌ HTTP call đồng bộ tới Document Parser hoặc Matcher — mọi điều phối phải qua event bus
- ❌ Chứa business logic (parse/match) — chỉ điều phối + theo dõi trạng thái

---

## 3. Input Contract

### 3.1. Từ API Gateway (Sync HTTP)

**Endpoint:** `POST /internal/workflows`

**Request:**

```json
{
  "userId": "usr_123",
  "cvId": "cv_5567",
  "requestedAt": "2026-10-02T10:00:00Z"
}
```

{
"success": true,
"data": {
"taskId": "task_9f21",
"status": "QUEUED",
"createdAt": "2026-10-02T10:00:00Z"
},
"meta": {
"timestamp": "2026-10-02T10:00:00Z",
"requestId": "req_01K..."
}
}
{
"taskId": "task_9f21",
"cvId": "cv_5567",
"event": "cv.parsed",
"success": true,
"extractedData": {
"skills": [
{ "name": "Java", "level": "ADVANCED" }
],
"experiences": [
{ "company": "ABC", "role": "Backend Dev", "years": 3 }
],
"education": [
{ "degree": "Bachelor", "major": "IT" }
]
},
"timestamp": "2026-10-02T10:01:30Z"
}
{
"taskId": "task_9f21",
"cvId": "cv_5567",
"event": "cv.parse.failed",
"success": false,
"reason": "LLM_TIMEOUT",
"message": "Gemini API timeout after 30s",
"timestamp": "2026-10-02T10:01:30Z"
}
{
"taskId": "task_9f21",
"event": "career.matched",
"success": true,
"recommendations": [
{ "careerId": "cr_001", "score": 0.87, "rank": 1 }
],
"gaps": [
{ "skillId": "sk_042", "currentLevel": "BEGINNER", "requiredLevel": "ADVANCED" }
],
"timestamp": "2026-10-02T10:03:00Z"
}
{
"taskId": "task_9f21",
"event": "career.match.failed",
"success": false,
"reason": "BERT_ENCODING_ERROR",
"message": "Failed to load BERT model",
"timestamp": "2026-10-02T10:03:00Z"
}
POST /api/admin/workflows/{taskId}/cancel
POST /api/admin/workflows/{taskId}/force-retry
GET /internal/workflows/{taskId}
{
"success": true,
"data": {
"taskId": "task_9f21",
"status": "PROCESSING",
"currentState": "MATCHING",
"progress": 60,
"startedAt": "2026-10-02T10:00:00Z",
"updatedAt": "2026-10-02T10:01:30Z"
}
}
{
"success": true,
"data": {
"taskId": "task_9f21",
"status": "DONE",
"currentState": "COMPLETED",
"progress": 100,
"startedAt": "2026-10-02T10:00:00Z",
"completedAt": "2026-10-02T10:05:00Z"
}
}
{
"success": true,
"data": {
"taskId": "task_9f21",
"status": "FAILED",
"currentState": "FAILED",
"retryCount": 3,
"lastError": "LLM_TIMEOUT",
"startedAt": "2026-10-02T10:00:00Z",
"completedAt": "2026-10-02T10:15:00Z"
}
}
