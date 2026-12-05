# Pagination và Idempotency

## Cursor pagination

API list dùng cursor opaque khi dữ liệu có thể thay đổi trong lúc phân trang:

```json
{
  "items": [],
  "nextCursor": "opaque-or-null"
}
```

Cursor gắn với owner, filter và sort. Cursor lỗi không làm mất trang đã tải; client được retry lại cursor gần nhất.

## Idempotency

- Áp dụng cho upload, tạo workflow, GitHub collection, generate và export.
- Cùng owner + key + fingerprint giống nhau trả kết quả cũ.
- Cùng key nhưng fingerprint khác trả `409 CONFLICT_IDEMPOTENCY`.
- Key hết hạn phải được ghi rõ trong contract endpoint.
- Không retry tự động mutation không có idempotency.

## Optimistic concurrency

Mutation chỉnh sửa nhận `expectedVersion`. Sai version trả `409 CONFLICT_VERSION` với ID resource và version hiện tại khi an toàn; không trả toàn bộ nội dung CV.
