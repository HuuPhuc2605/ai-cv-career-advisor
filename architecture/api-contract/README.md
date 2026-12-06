# System API Contract

Đây là lớp contract chung cho public REST, Admin API, internal RPC và event.

## Nguyên tắc sử dụng

1. Contract riêng của service mô tả nghiệp vụ và ownership chi tiết.
2. Tài liệu trong thư mục này mô tả chuẩn dùng chung, schema, compatibility và giao tiếp liên service.
3. Chưa bật validation runtime chỉ vì thêm tài liệu; mỗi contract phải có provider/consumer test trước khi enforce.
4. Thay đổi breaking phải có migration note và compatibility period.

## Bản đồ contract

| Khu vực | Nguồn hiện tại | Contract chuẩn |
|---|---|---|
| Gateway | `services/1.api-gateway/architecture/01-api-gateway-contract.md` | `public/gateway.openapi.yaml` |
| Admin | `architecture/admin-api-contract.md` | `public/admin.openapi.yaml` |
| Workflow/Parser/Matcher | contract riêng và RabbitMQ | `events/asyncapi.yaml` |
| CV Builder | `architecture/cv-builder-api-contract.md` | service contract + shared schemas |
| Auth/security | các contract service | `auth-and-security.md` |

## Trạng thái

- Foundation và schema: đã tạo.
- Runtime enforcement: chưa bật.
- Contract tests: triển khai theo từng domain.
- OpenAPI/AsyncAPI: inventory ban đầu, mở rộng theo provider contract.
