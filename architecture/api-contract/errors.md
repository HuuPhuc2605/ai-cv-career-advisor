# Error Contract

## Shape

```json
{
  "success": false,
  "error": {
    "code": "CONFLICT_VERSION",
    "message": "Dữ liệu đã thay đổi, vui lòng tải lại.",
    "details": {}
  },
  "meta": {
    "requestId": "uuid",
    "timestamp": "2026-10-27T10:00:00Z",
    "version": 1
  }
}
```

## Mã lỗi chuẩn

| Nhóm | Mã mẫu | HTTP |
|---|---|---:|
| Auth | `AUTH_UNAUTHORIZED`, `AUTH_FORBIDDEN` | 401/403 |
| Owner | `OWNER_NOT_FOUND` | 404 |
| Validation | `VALIDATION_INVALID`, `VALIDATION_FILE_TYPE` | 400/422 |
| Conflict | `CONFLICT_VERSION`, `CONFLICT_IDEMPOTENCY`, `CONFLICT_SOURCE` | 409 |
| Job | `JOB_NOT_READY`, `JOB_FAILED`, `JOB_LEASE_EXPIRED` | 409/422 |
| Source | `SOURCE_STALE`, `SOURCE_REVOKED` | 409/422 |
| Dependency | `DEPENDENCY_UNAVAILABLE`, `DEPENDENCY_TIMEOUT` | 503 |
| Storage | `STORAGE_UNAVAILABLE`, `STORAGE_CLEANUP_PENDING` | 503/409 |
| Internal | `INTERNAL_ERROR` | 500 |

Service được phép thêm mã domain-specific, nhưng phải ghi trong contract sở hữu và không làm lộ chi tiết nội bộ.
