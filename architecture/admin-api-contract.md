# Admin HTTP/RPC contract

Mọi route `/api/admin/*` yêu cầu bearer JWT hợp lệ, tài khoản active và quyền admin được đọc lại từ User owner. Mutation cần `X-CSRF-Protection: 1` và Origin allowlist; không nhận actor/role từ header tùy ý. Lỗi401 thiếu/sai JWT,403 khóa/thiếu quyền,409 phiên bản cũ/chuyển trạng thái không hợp lệ,422 payload sai,503 dependency/migration thiếu. Phản hồi no-store. Không proxy RPC/internal/admin legacy tùy ý.

| Gateway | Owner |
| --- | --- |
| GET /api/admin/access | User: quyền hiện tại |
| GET /api/admin/users?q=&page=1&limit=20 | User: danh sách thông tin cơ bản |
| PUT /api/admin/users/{UUID} | User: role, blocked, expectedVersion, reason |
| GET /api/admin/overview | Gateway: health các upstream; frontend lấy stats owner riêng |
| GET /api/admin/{user,parser,workflow,matcher,advisor}/stats | Service tương ứng: counts trạng thái, không nội dung cá nhân |
| GET /api/admin/{user,matcher}/audit?before=&limit=20 | Owner: nhật ký chỉ đọc giảm dần theo id |
| GET /api/admin/catalog?kind=&q=&page=&limit= | Matcher: nháp và phiên bản nguồn |
| POST /api/admin/catalog | Matcher: tạo nháp mới hoặc phiên bản từ nguồn hiện có |
| PUT /api/admin/catalog/{id} | Matcher: lưu nháp với expectedVersion và reason |
| POST /api/admin/catalog/{id}/{approve,publish,withdraw} | Matcher: chuyển trạng thái với expectedVersion và reason |
| GET /api/admin/skills?q=&page=&limit= | Matcher: kỹ năng |
| POST /api/admin/skills | Matcher: tạo kỹ năng |
| PUT /api/admin/skills/{id} | Matcher: sửa/ngừng với expectedVersion và reason |

Catalog payload: careerId, title, sourceKind(catalog/sample_jd), language(vi/en), sourceUri(HTTPS chỉ metadata, không fetch), collectedAt, level(intern/fresher/reference), requirements[{description, skillId?, relationType?(ESSENTIAL/OPTIONAL)}]. JD mẫu bắt buộc ít nhất một requirement; catalog nghề dùng kỹ năng đang active. Snapshot `data` theo schema JD hiện tại được dựng ở Matcher, bao gồm evidence và tên kỹ năng tại thời điểm xuất bản. `version` là phiên bản nguồn; `edit_version` dùng optimistic concurrency. Không nhận arbitrary data JSON cho snapshot.

Page size1–50, q tối đa120 ký tự, page tối đa10000; response `{items,total,page,limit}`. Audit `{items,nextCursor}`; mỗi owner riêng, cursor id bigint biểu diễn string để không mất precision. Không gộp/sắp xếp giả khi owner lỗi. Reason tối đa300 ký tự, không nhập dữ liệu cá nhân; audit lưu action/target/actor, version và state trước/sau, không lưu reason/raw nội dung để tránh ghi CV/chat/token vô tình.

Khóa chặn request kế tiếp qua Gateway và direct backend, login/refresh/current. Không hủy worker đã nhận hoặc xóa dữ liệu; không có API xóa tài khoản Admin trong phạm vi này. Thu hồi admin có hiệu lực ngay ở mutation SQL tiếp theo, kể cả JWT chưa hết hạn. Database global advisory transaction lock bảo vệ active Admin cuối cùng và recheck actor. Tạo Admin đầu tiên là thao tác DBA riêng, không qua endpoint công khai.

Ngừng tham chiếu chặn tất cả phiên bản cùng careerId/sourceKind cho lựa chọn mới; phiên bản cũ không tự trở lại. Kết quả lịch sử và workflow đã gắn reference vẫn đọc snapshot đã được duyệt, không tính lại score hoặc resolve skill hiện tại. Nếu người dùng đang chọn reference đã ngừng trước khi tạo workflow, backend từ chối và yêu cầu chọn lại.
