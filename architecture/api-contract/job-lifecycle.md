# Job Lifecycle Contract

## Trạng thái dùng chung cho hiển thị

| State | Ý nghĩa | Terminal |
|---|---|---:|
| `PENDING` | Đã nhận, chưa xếp hàng | Không |
| `QUEUED` | Đang chờ worker | Không |
| `RUNNING` | Worker đang xử lý | Không |
| `REVIEW` | Cần người dùng xem/xác nhận | Không |
| `COMPLETED` | Hoàn tất và có kết quả hợp lệ | Có |
| `FAILED` | Kết thúc do lỗi | Có |
| `STOPPED` | Bị dừng do owner/source/policy | Có |
| `CANCELLED` | Bị hủy theo request hợp lệ | Có |

Service được phép có state nội bộ riêng như `GENERATING`, nhưng adapter public phải giải thích state đó. Không hiển thị phần trăm tiến trình nếu backend không cung cấp tiến độ thật.

## Quy tắc

- Job response phải có `id`, `state`, `createdAt`, `updatedAt` và `errorCode` khi thất bại.
- Worker dùng lease; kết quả đến muộn phải kiểm tra owner, tombstone, input version và source/approval fence.
- PDF chỉ tải được khi job `COMPLETED` và đúng approved/input version.
