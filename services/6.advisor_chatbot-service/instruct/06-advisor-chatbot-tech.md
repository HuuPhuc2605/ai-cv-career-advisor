> Cập nhật 2026-10-17: tài liệu này là thiết kế cũ. Phạm vi Advisor bản đầu đã
> được thay bằng [thiết kế đã duyệt](../../../architecture/advisor-chatbot-design.md):
> chỉ tư vấn trong chat, REST đầy đủ, chưa streaming/duyệt sửa/phiên bản CV/PDF.
> Ngữ cảnh qua hợp đồng đọc có owner/version; các tên bảng và ví dụ API dưới đây
> chưa phải hợp đồng triển khai mới. Đối chiếu thiết kế mới trước khi code.

# Advisor Chatbot Service — Tech

## Giao tiếp & convention
- Hỗ trợ cả REST và **WebSocket** cho chat (đúng theo C3 "chat REST / WebSocket") — REST phù hợp gửi 1 tin nhắn/nhận 1 phản hồi, WebSocket phù hợp trải nghiệm streaming/real-time.
- Vẫn tuân theo response convention chung khi dùng REST (`success/data/meta`).
- Timestamp ISO 8601, `id` UUID cho session/message như toàn hệ thống.

## Đề xuất công nghệ
- **Realtime transport:** WebSocket (Socket.IO / native ws) hoặc Server-Sent Events nếu chỉ cần stream một chiều câu trả lời AI.
- **Retrieval:** truy vấn trực tiếp PostgreSQL cho profile/match context (dữ liệu có cấu trúc, không cần vector search phức tạp ở bước này — khác với Matcher & Gap).
- **LLM Client:** tích hợp AI/LLM Provider (OpenAI/Claude/Gemini…), có cấu hình **timeout + fallback message** ("Xin lỗi, hiện chưa thể trả lời, vui lòng thử lại") để tránh treo kết nối chat.
- **Guardrails:** lớp kiểm duyệt nội dung đầu ra (lọc nội dung nhạy cảm/không liên quan tới tư vấn nghề nghiệp) trước khi format trả về client.
- **Lưu trữ hội thoại:** PostgreSQL (`chat_sessions`, `chat_messages`); có thể cache vài lượt hội thoại gần nhất (Redis) để giảm số lần truy vấn khi build lại context liên tục trong một phiên dài.
