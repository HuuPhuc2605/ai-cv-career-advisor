# Frontend API adapter rollout

## Phạm vi

Frontend dùng `src/shared/api/client.ts` làm adapter duy nhất cho các request tới
Auth và Gateway. Lớp này giữ tương thích với payload legacy trong khi tiêu thụ
envelope chuẩn của Gateway.

## Hợp đồng đã bật

- Mỗi logical request gửi một `X-Request-Id` UUID; lần retry sau refresh token
  dùng lại cùng ID để nối được một luồng trong log.
- `ApiError` giữ `status`, `code`, `details` và `requestId`.
- Error envelope chuẩn `{ error: { code, message, details }, meta: { requestId } }`
  được ưu tiên; `detail`, `message` và chuỗi `error` legacy vẫn được đọc.
- Request ID từ response body được ưu tiên hơn header khi hai giá trị khác nhau;
  header vẫn được dùng cho lỗi không có JSON hoặc binary response lỗi.
- Không lưu access token vào storage trình duyệt; retry và CSRF behavior hiện tại
  không thay đổi.

## Kiểm tra

Chạy tại `frontend/`:

```text
npm run typecheck
npm test
npm run build
```

Các kiểm tra bao phủ correlation qua retry, structured error, download PDF,
upload binary, idempotency key và các luồng refresh hiện có.
