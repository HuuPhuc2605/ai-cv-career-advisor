# Logic Fix All: xem trước thiết kế → lưu → duyệt CV

Phạm vi giới hạn ở CvBuilderPanel/CvAppearance, API lưu/preview/approve và browser
test của luồng này. Không audit toàn repository. Quyền chạy skill đã được người
dùng xác nhận trước đó trong cùng phiên; không chấm điểm do bản cài thiếu shared
common.md quy định cách tính Logic Score.

## Phát hiện và sửa

Một Warning, xác nhận bằng trace: xem trước là read-only, nhưng đổi màu/ảnh đặt
dirty=true và khóa final consent/approve. Nút lưu nằm phía trên editor, không có
hành động lưu cạnh preview hoặc tại bước duyệt, khiến luồng này bị hiểu là lỗi.
Log runtime không có lỗi API approve trong lần kiểm tra; không coi đây là bằng
chứng một request duyệt thật đã thành công.

Đã thêm Lưu CV và thiết kế ngay panel thiết kế; tại bước duyệt, dirty state có
thông báo lý do và Lưu thay đổi trước khi duyệt. Cả ba lối lưu dùng chung một
handler với requestId/CAS, đọc lại version server sau thành công rồi mới cho
phép xác nhận. Patch thiết kế giống dữ liệu hiện tại không làm dirty.

Không bỏ dirty/version/source fence, tự lưu khi xem trước hoặc tự approve. Lỗi
lưu giữ trạng thái chưa lưu, không mở checkbox duyệt. Xem trước thuần túy không
thay trạng thái approval. Người dùng vẫn xác nhận riêng sau khi lưu.

## Kiểm chứng

Browser bao phủ mở preview không chỉnh sửa, đổi màu làm khóa xác nhận, lỗi save
503 không gọi approve, retry cùng requestId, save/read version mới rồi xác nhận
và approve khi preview còn mở. Desktop/mobile sáng/tối. TypeScript/Vite build.
Kết quả cuối: 4/4 browser PASS; bổ sung fixture GitHub job-status đúng hợp đồng
để tránh timer giả lập ghi đè thông báo lỗi save. Frontend Docker đã rebuild và
healthy tại127.0.0.1:8080. Chưa chạy authenticated browser với dữ liệu CV thật.
Một vòng sửa và rà soát lại đường lưu/preview/approve; không có phát hiện mới
ngoài phạm vi đã sửa. Không sửa backend/schema/dữ liệu CV hoặc gọi LLM.
