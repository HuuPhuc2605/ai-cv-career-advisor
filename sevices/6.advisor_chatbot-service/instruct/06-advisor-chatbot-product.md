> Cập nhật 2026-10-17: tài liệu này là thiết kế cũ. Phạm vi Advisor bản đầu đã
> được thay bằng [thiết kế đã duyệt](../../../architecture/advisor-chatbot-design.md):
> chỉ tư vấn trong chat, REST đầy đủ, chưa streaming/duyệt sửa/phiên bản CV/PDF.
> Ngữ cảnh qua hợp đồng đọc có owner/version; các tên bảng và ví dụ API dưới đây
> chưa phải hợp đồng triển khai mới. Đối chiếu thiết kế mới trước khi code.

# Advisor Chatbot Service — Product

## Vai trò trong hệ thống
Cung cấp trải nghiệm **chat tư vấn nghề nghiệp bằng AI**, dựa trên chính hồ sơ CV và kết quả matching/skill-gap của người dùng — trả lời có ngữ cảnh cá nhân hoá thay vì trả lời chung chung.

## Người dùng / bên gọi
- API Gateway (route "provides chat advice" từ Web/Mobile Client, hỗ trợ cả REST và WebSocket cho trải nghiệm chat thời gian thực).

## Nghiệp vụ chính (theo Business Flow)
1. Nhận câu hỏi từ user (`Câu hỏi từ User`).
2. Lấy ngữ cảnh liên quan: hồ sơ/CV, kết quả matching, skill gap (`Lấy context (CV/hồ sơ)`).
3. Retrieve dữ liệu liên quan từ PostgreSQL (`Retrieve dữ liệu liên quan`).
4. Gửi câu hỏi + ngữ cảnh cho AI/LLM Provider, nhận câu trả lời.
5. Áp dụng guardrail/format câu trả lời cho an toàn & đúng chuẩn trước khi trả về user.
6. Trả lời user, lưu lại lịch sử hội thoại.

## Input / Output nghiệp vụ
- **Input:** tin nhắn của user (REST hoặc WebSocket), user/session hiện tại.
- **Output:** câu trả lời tư vấn cá nhân hoá (final response), có lưu lại lịch sử chat để dùng cho các lượt hỏi tiếp theo trong cùng phiên.

## Đặc điểm khác biệt so với chat AI thông thường
Không phải chatbot chung chung — mọi câu trả lời đều được "neo" vào dữ liệu thật của người dùng: CV đã parse, điểm matching, skill gap — nhằm đưa ra lời khuyên nghề nghiệp/lộ trình học tập sát với hồ sơ thực tế.
