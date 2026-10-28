# API Contract Standards

## Version và đường dẫn

- Giữ public prefix `/api` để tương thích runtime hiện tại.
- `X-API-Version: 1` là version mặc định nếu header vắng mặt.
- Chỉ tạo `/api/v2` cho breaking change không thể xử lý bằng field tùy chọn hoặc adapter.
- Internal API không expose qua Gateway.

## Header

| Header | Bắt buộc | Quy tắc |
|---|---:|---|
| `Authorization` | Có, trừ public auth | Bearer access token |
| `X-Request-Id` | Không | Gateway tạo UUID nếu thiếu |
| `Idempotency-Key` | Theo mutation | UUID, gắn owner và request fingerprint |
| `X-API-Version` | Không | Mặc định `1` |
| `X-CSRF-Protection` | Theo topology | Bắt buộc với cookie mutation |
| `Origin` | Theo route | Kiểm tra allowlist |

## JSON response

```json
{
  "success": true,
  "data": {},
  "meta": {
    "requestId": "uuid",
    "timestamp": "2026-10-27T10:00:00Z",
    "version": 1
  }
}
```

Binary response như PDF không bọc JSON; phải có `X-Request-Id` và `Cache-Control: no-store`.

## Naming và thời gian

- Resource ID dùng UUID.
- Timestamp dùng ISO-8601 UTC.
- JSON public giữ camelCase khi frontend đã dùng camelCase; payload lưu trữ snake_case không tự động trở thành public contract.
- Không đưa token, secret, raw CV, prompt hoặc provider exception vào response/log/event.
