> Cập nhật 2026-10-17: tài liệu này là thiết kế cũ. Phạm vi Advisor bản đầu đã
> được thay bằng [thiết kế đã duyệt](../../../architecture/advisor-chatbot-design.md):
> chỉ tư vấn trong chat, REST đầy đủ, chưa streaming/duyệt sửa/phiên bản CV/PDF.
> Ngữ cảnh qua hợp đồng đọc có owner/version; các tên bảng và ví dụ API dưới đây
> chưa phải hợp đồng triển khai mới. Đối chiếu thiết kế mới trước khi code.

# Advisor Chatbot Service — Structure

## Kiểu kiến trúc
**Pipeline**, có thêm một lớp **Conversation Orchestrator** đứng giữa API và pipeline xử lý, để hỗ trợ cả REST lẫn WebSocket.

## Các thành phần bên trong
- **Chat API / WebSocket:** nhận `message` từ Web/Mobile Client (qua API Gateway) — hỗ trợ cả REST và WebSocket cho trải nghiệm chat real-time.
- **Conversation Orchestrator:** điều phối một lượt hội thoại — load context, gọi pipeline, trả final response, lưu conversation state.
- **Context Builder:** tổng hợp ngữ cảnh cần thiết cho câu hỏi hiện tại.
- **Retrieval / Profile Context:** truy vấn PostgreSQL lấy profile + match context (kết quả từ Matcher & Gap).
- **Prompt Builder:** ghép câu hỏi + context thành prompt gửi cho LLM.
- **LLM Client (+ Timeout/Fallback):** gọi AI/LLM Provider (external), có cơ chế timeout/fallback nếu provider chậm/lỗi.
- **Response Guardrails / Formatter:** kiểm duyệt & định dạng lại câu trả lời an toàn trước khi trả về client.
- **Conversation Store → PostgreSQL:** lưu lịch sử hội thoại.

## Luồng dữ liệu nội bộ
```
API Gateway --chat REST/WebSocket--> Chat API/WebSocket --message--> Conversation Orchestrator
Conversation Orchestrator --load context--> Context Builder --retrieve--> Retrieval/Profile Context
Matcher & Gap --profile context / match result--> Retrieval/Profile Context   (external input)
Retrieval/Profile Context --profile + match context--> Prompt Builder --prompt--> LLM Client
LLM Client --provider call--> AI/LLM Provider (external) --response--> LLM Client
   (nếu timeout/lỗi --> fallback)
LLM Client --success/fallback--> Response Guardrails/Formatter --safe response--> Chat API/WebSocket
Conversation Orchestrator --conversation state--> Conversation Store --> PostgreSQL
Chat API/WebSocket --final response--> API Gateway --> Web/Mobile Client
```

## Giao tiếp với service khác
- API Gateway ↔ Advisor Chatbot: **sync request** (REST) hoặc kênh giữ kết nối (WebSocket) cho chat.
- Matcher & Gap → Advisor Chatbot: cung cấp "profile context"/"match result" làm dữ liệu nền cho tư vấn (đọc dữ liệu, không đồng bộ nghiêm ngặt như event workflow).
- Advisor Chatbot → AI/LLM Provider: **external dependency**, sync request có timeout/fallback.

## Dữ liệu liên quan (data.sql)
- `chat_sessions` (user_id, cv_id, title, created_at)
- `chat_messages` (session_id, role, content, created_at)
- Đọc thêm (không sở hữu): `user_profiles`, `cv_analyses`, `career_recommendations`, `skill_gaps`
