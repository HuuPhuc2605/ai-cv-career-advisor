# Admin — triển khai và vận hành

Ngày: 2026-10-19. Scope A và thiết kế tích hợp đã được người dùng duyệt. Review tuần tự Skeptic → Constraint Guardian → User Advocate → Arbiter: **APPROVED**; nhật ký ở `architecture/admin-design.md`. Kế hoạch: `admin-management-plan.md`. Contract: `architecture/admin-api-contract.md`.

## Chức năng đã hiện thực

- `/admin`: tổng quan 5 service, tài khoản, nghề/kỹ năng/quan hệ, JD mẫu, nhật ký. Điều hướng chỉ hiện khi server trả quyền Admin; truy cập URL trực tiếp vẫn kiểm quyền. Dashboard hiển thị lỗi từng nguồn; không lấy CV/chat.
- User owner quản lý `user_access_controls`, đọc/tìm tài khoản, cấp/thu hồi quyền, khóa/mở khóa và audit cùng transaction. Không có endpoint tự bootstrap. Global advisory lock bảo vệ Admin hoạt động cuối cùng và kiểm lại actor. Admin mới phải có email đã xác minh. Người dùng không được tự khóa.
- Gateway kiểm JWT rồi trạng thái User trực tuyến. User login/refresh/profile, Python Parser/Matcher/Advisor/GitHub và Workflow direct HTTP cũng kiểm trạng thái. Workflow CONNECT/SUBSCRIBE kiểm lại quyền. Không hứa dừng worker, hủy subscription đã nhận hoặc thu hồi dữ liệu đã tải.
- Matcher quản lý bản nháp bằng optimistic version, duyệt, xuất bản, ngừng; kỹ năng có trạng thái hoạt động và phiên bản sửa. Quan hệ nghề–kỹ năng nằm trong từng bản nháp/snapshot, không ghi ngược bảng import ESCO legacy. Bản published bất biến; thay đổi qua phiên bản mới. Ngừng chặn tất cả phiên bản cùng nhóm nguồn cho workflow mới; kết quả cũ và workflow đã gắn nguồn vẫn dùng snapshot cũ.
- Không thay mô hình/score, consent hoặc quyền đọc CV/chat. Form dùng semantic tokens Stitch hiện có; không đổi palette. Lý do nhập dùng xác nhận thao tác; audit lưu metadata cấu trúc, không lưu raw lý do/nội dung để tránh ghi dữ liệu cá nhân.

## Tiền điều kiện cloud và migration

Probe chỉ đọc xác nhận các cột `skills/careers/career_skills/matcher_catalog_versions/profiles` hiện có. `user_access_controls` và `matcher_admin_drafts` trả404/PGRST205: **chưa áp migration cloud**. Code mới fail closed nếu thiếu các RPC; không rollout API mới trước SQL.

Chạy từ root để tạo bundle review:

```powershell
./scripts/admin/build-migration-bundle.ps1
```

Mở `.local/admin/admin-reviewed.sql`, review rồi áp bằng Supabase SQL Editor với quyền DBA. Bundle chỉ chứa 5 migration mới, yêu cầu toàn bộ schema runtime hiện có (User001, Matcher001–004, Workflow005/006 và Parser/Advisor hiện hành). Thứ tự:

1. User `202610190002_admin.sql`.
2. Matcher `202610190005_admin.sql`.
3. Workflow `202610190008_admin.sql`.
4. Parser `202610190008_admin.sql`.
5. Advisor `202610190003_admin.sql`.

Mỗi migration có transaction riêng; nếu lỗi dừng và kiểm tra file đã commit, không chạy lại CREATE TABLE/FUNCTION tùy ý. Có thể áp riêng từng file theo thứ tự trên. Không đưa service secret hoặc token vào SQL/bundle. Không chạy `data.sql` trên cloud hiện có.

## Admin đầu tiên

Đăng ký và xác minh email bằng luồng tài khoản hiện hành. Lấy UUID của tài khoản dự định làm Admin từ Supabase Auth; sửa biến `target` trong `scripts/admin/bootstrap-first-admin.sql` rồi review/chạy thủ công bằng SQL Editor. Script từ chối UUID không hợp lệ/chưa xác minh và từ chối nếu Admin đã tồn tại; bootstrap có audit. Sau đó cấp Admin tiếp theo qua UI. Không cần mật khẩu cố định hoặc secret trong frontend. Chưa bootstrap tài khoản thật trong nhiệm vụ này.

## Build và rollout

Giữ service đang chạy trong lúc review SQL. Sau khi SQL đã sẵn sàng, cập nhật User, Gateway, Workflow, Parser/worker, Advisor/worker và frontend cùng bộ code; các image Python phải cài lại `packages` vì shared JWT gate đã đổi. Với local Python, dùng `python -m pip install -e ./packages --no-deps` tại root.

Matcher hiện có candidate accuracy-v3 trong source nhưng chưa được duyệt rollout. Để chỉ thêm Admin, dùng `Dockerfile.admin` trên image đang chạy, giữ core/model:

```powershell
./scripts/admin/build-matcher-image.ps1
```

Chỉ thay cấu hình image Matcher bằng artifact Admin đã kiểm tra; không dùng build lại Dockerfile chính để vô tình rollout model/core mới. Chưa đổi Compose hoặc image đang chạy trong nhiệm vụ này. Ghi lại image ID cũ trước rollout để có thể khôi phục image; giữ migration additive và dữ liệu/audit, không DROP bảng để rollback.

Script đối chiếu SHA-256 toàn bộ core Python và model của container đang chạy với base image, build image Admin rồi đối chiếu lại. Khác core/model thì dừng, không tự chọn candidate. Không dùng container commit để tránh đóng gói cấu hình bí mật runtime vào image.

Probe sau rollout: health/ready, User `GET /admin/access` với JWT; admin trảrole admin/blocked false, user thường không gọi được list/mutation Admin. Kiểm thử bằng tài khoản giả lập: khóa rồi dùng **cùng token cũ** qua Gateway và cổng backend phải403; dependency lỗi503; cấp/thu hồi quyền; draft→approve→publish→withdraw; history cũ không đổi; audit có action/version, không dữ liệu cá nhân. Mở web `/admin`, đăng nhập lại nếu cần; dùng thống kê partial failure để nhận biết nguồn thiếu RPC.

## Kiểm chứng đã chạy

| Phạm vi | Kết quả |
| --- | --- |
| PostgreSQL16.4, 5 migration thực + các RPC User/Matcher/Workflow/Parser/Advisor | 7 PASS: grants/RLS, token-state, cạnh tranh last-admin, optimistic version, audit rollback, immutable snapshot, ngừng nguồn không fallback, pinned workflow tiếp tục, kỹ năng ngừng chặn publish |
| User Service | 25 PASS, gồm direct profile/login/refresh bị khóa và Admin validation/CSRF |
| Gateway | 7 PASS, gồm gate trực tuyến token cũ/quyền thu hồi/dependency unavailable/allowlist |
| Workflow Java17 | 35 PASS, 3 SKIPPED live AWS/Parser; build thành công, gồm direct filter/account authority tests |
| Parser | 129 PASS, gồm direct signed-token live-state/blocked/outage |
| Matcher | 58 PASS, gồm Admin payload/evidence/auth/CSRF/paging |
| Advisor | 24 PASS, 2 SKIPPED PostgreSQL opt-in; shared signed-token status/outage kiểm chứng bằng mock |
| Frontend | TypeScript/Vite build và15 unit PASS; toàn bộ41 browser tests PASS, trong đó6 Admin |
| Matcher Docker | Image cvision-matcher:admin build và import route đạt; SHA-256 toàn bộ core/model khớp container đang chạy |

Browser dùng API mock và dữ liệu giả lập; PostgreSQL dùng container riêng loopback55439, không đụng database cloud. Các test DB tạo database `admin_test_*` riêng để xem lại. Bật test database bằng `docker run --name cvision-admin-test-db -e POSTGRES_PASSWORD=admin_local_fixture -e POSTGRES_DB=admin_test -p 127.0.0.1:55439:5432 -d postgres:16.4`, sau đó `python -m pytest scripts/test_admin_postgres.py -q` tại root. Mật khẩu này chỉ dành cho fixture local.

Core/model digest đã đối chiếu: `7ca62f9532e7af5ea8bdfadbaa61355ae1275061026488e4edd1a4d9fa505a13`. Build image không khởi động lại service. Lượt cuối bổ sung batch lookup kỹ năng để tránh một HTTP request cho mỗi tiêu chí; kiểm tra Admin API đạt lại. Workflow khóa chia sẻ dòng nguồn khi tạo phiên mới để tuần tự hóa với thao tác ngừng/xuất bản.

Ảnh render `.local/admin/screenshots/audit-{1440,390}-{light,dark}.png`; đã xem bố cục mobile tối và desktop sáng. Các output build/cache đã được tách khỏi thay đổi source. Không áp cloud SQL, không bootstrap Admin thật, không deploy runtime mới hoặc đo tải/p95. Không coi mock/browser hoặc local DB là authenticated cloud E2E.

Container test riêng được dừng sau kiểm chứng; dữ liệu fixture giữ để xem lại. Khi container đã tồn tại, dùng `docker start cvision-admin-test-db` trước khi chạy lại kiểm thử, không tạo container trùng tên.
