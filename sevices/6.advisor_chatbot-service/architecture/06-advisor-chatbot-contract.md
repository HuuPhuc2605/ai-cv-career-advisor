# Advisor Chatbot Service — Architecture Contract

## 1. Responsibility

Advisor Chatbot Service chịu trách nhiệm:

- Tạo và quản lý phiên chat (`chat_sessions`) cho từng user.
- Nhận tin nhắn từ user (REST hoặc WebSocket).
- Xây dựng ngữ cảnh (Context Builder) từ `user_profiles`, `cv_analyses`, `career_recommendations`, `skill_gaps`.
- Xây dựng prompt (Prompt Builder) kết hợp ngữ cảnh + tin nhắn + lịch sử hội thoại gần nhất.
- Gọi AI/LLM Provider để sinh câu trả lời (hỗ trợ cả chế độ trả 1 lần và streaming).
- Áp dụng Guardrails để lọc/định dạng câu trả lời trước khi trả về.
- Lưu lịch sử hội thoại (`chat_messages`).

## 2. Out of Scope

Advisor Chatbot Service **không** chịu trách nhiệm:

- Parse CV, trích xuất dữ liệu (thuộc Document Parser Service).
- Tính matching score, phân tích skill gap, xếp hạng career (thuộc Matcher & Gap Analysis Service) — service này **chỉ đọc** kết quả đã có, không tự tính lại.
- Quản lý trạng thái workflow upload/phân tích CV (thuộc Workflow Orchestrator).
- Ghi/sửa dữ liệu vào `career_recommendations`, `skill_gaps`, `cv_analyses`, `cvs`.

## 3. Input Contract

**REST:**

```json
POST /internal/chat/sessions
{ "userId": "usr_123", "cvId": "cv_5567" }

POST /internal/chat/messages
{ "sessionId": "sess_01A", "message": "Tôi nên học thêm kỹ năng gì?" }
```

**WebSocket** (`/ws/chat/{sessionId}`, message JSON):

```json
{ "message": "Tôi nên học thêm kỹ năng gì?" }
```

| Field       | Bắt buộc | Ghi chú                              |
| ------------- | -------- | ----------------------------------------- |
| `sessionId`   | ✅       | Phải thuộc về user đang gọi (kiểm tra ownership) |
| `message`     | ✅       | Không rỗng, giới hạn độ dài (config)          |

## 4. Output Contract

**REST response:**

```json
{
  "success": true,
  "data": { "sessionId": "sess_01A", "reply": "..." },
  "meta": { "timestamp": "..." }
}
```

**WebSocket stream:**

```json
{ "event": "chat.chunk", "sessionId": "sess_01A", "delta": "..." }
{ "event": "chat.done" }
```

Service này **không publish event RabbitMQ** — toàn bộ giao tiếp là request/response (REST) hoặc kết nối trực tiếp (WebSocket), không phải một bước trong async workflow của Orchestrator.

## 5. Data Contract

**Read:**
- `user_profiles`
- `cv_analyses` (`extracted_data`)
- `career_recommendations`
- `skill_gaps`

**Write:**
- `chat_sessions`
- `chat_messages`

**Ràng buộc:** chỉ đọc (read-only) các bảng thuộc Matcher & Gap Analysis / Document Parser — không được cập nhật/ghi đè bất kỳ trường nào trong đó.

## 6. Communication Contract

| Từ              | Đến                         | Cách thức                   |
| ---------------- | ------------------------------ | -------------------------------- |
| API Gateway        | Advisor Chatbot Service          | Sync HTTP (REST) hoặc relay WebSocket |
| Advisor Chatbot     | AI/LLM Provider                   | Sync HTTP, có timeout + fallback message |
| Advisor Chatbot     | PostgreSQL                         | SQLAlchemy                           |

Advisor Chatbot **không** giao tiếp qua RabbitMQ và **không** gọi trực tiếp Document Parser hay Matcher & Gap Analysis Service — chỉ đọc dữ liệu kết quả đã lưu sẵn trong PostgreSQL.

## 7. Architecture Constraints

- Architecture style: **Pipeline** (Context → Prompt → LLM → Guardrails), có Conversation Orchestrator điều phối cả REST và WebSocket.
- Stack bắt buộc: Python 3.11 + FastAPI (native WebSocket).
- Mọi lời gọi AI/LLM Provider **phải** có timeout (khuyến nghị 20s) và fallback message cố định khi timeout/lỗi — không được để request treo vô thời hạn.
- Guardrails **bắt buộc** chạy trước khi trả bất kỳ câu trả lời nào về client (kể cả streaming — áp dụng lên full reply sau khi ghép xong các chunk).
- Không được truy vấn/join trực tiếp vào bảng của Matcher & Gap Analysis để tự tính lại matching score — chỉ đọc kết quả đã lưu sẵn.
- Không đưa logic parse CV hay matching vào service này dưới bất kỳ hình thức nào (kể cả gọi "hộ" service khác qua HTTP).
- Thêm event WebSocket mới hoặc đổi format REST phải cập nhật lại Input/Output Contract này trước khi merge code.
