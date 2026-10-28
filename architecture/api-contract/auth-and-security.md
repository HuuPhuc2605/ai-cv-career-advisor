# Auth và Service-to-Service Security

## Public

- Gateway xác thực JWT, kiểm tra route allowlist, Origin/CSRF và body limit.
- Service sở hữu dữ liệu xác thực lại JWT/owner; Gateway không thay thế owner check.
- Không nhận `userId` từ client để định tuyến hoặc quyết định quyền.
- Resource khác owner trả `404` để không tiết lộ tồn tại.

## Internal

Internal HTTP/RPC phải có service identity, audience cố định, timestamp/nonce hoặc HMAC tùy contract. Internal route không được expose qua Gateway.

CV Builder assertion dùng audience cố định, thời hạn ngắn, constant-time comparison và owner/source check lại trong service.

## Dữ liệu nhạy cảm

Không log hoặc đưa vào event: access/refresh token, GitHub OAuth token, raw CV/JD, prompt, câu trả lời riêng tư, PDF hoặc dữ liệu PII không cần thiết.
