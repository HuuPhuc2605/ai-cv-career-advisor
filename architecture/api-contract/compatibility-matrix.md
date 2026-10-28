# Compatibility Matrix — Initial

| Contract | Runtime hiện tại | Chuẩn mục tiêu | Chiến lược |
|---|---|---|---|
| Gateway prefix | `/api` | `/api` + `X-API-Version: 1` | Giữ nguyên, thêm version metadata |
| JSON response | Có route envelope, có route shape riêng | Envelope cho API mới | Adapter theo endpoint, không đổi hàng loạt |
| Parser/Workflow | REST + RabbitMQ | Schema event versioned | Validate cảnh báo trước, enforce sau |
| Matcher command/result | `match.requested` → `matching.completed/failed` | Tách command và result rõ ràng | Không đổi routing key đang chạy |
| Advisor chat | REST | REST | Không khôi phục WebSocket nếu chưa có use case |
| CV Builder PDF | Binary `application/pdf` | Binary no-store + request ID | Giữ nguyên, bổ sung contract test |
| Job states | Khác nhau theo service | Shared display adapter | Không ép chung database enum |
| Legacy payload | Đang được đọc ở một số service | Versioned schema | Chấp nhận/migrate in-memory trước khi loại bỏ |

## Điều kiện loại bỏ tương thích

Chỉ bỏ field/path cũ khi đã có route map, `rg` consumer audit, provider/consumer tests, E2E và thông báo migration rõ ràng.
