# CV Builder từ bằng chứng GitHub

## Cập nhật yêu cầu lưu CV, mô tả repo và tải trước dữ liệu — 2026-10-22

- Draft CV đã lưu được nhận diện bằng tên ứng viên và vị trí mục tiêu
  (`profile.name`, `profile.targetRole`). Danh sách draft hiển thị cả hai; tên
  PDF tải xuống được tạo từ chúng sau chuẩn hóa ký tự an toàn. Storage key vẫn là
  khóa nội bộ ngẫu nhiên, không chứa PII.
- Mục dự án GitHub phải dựa trên nội dung thực đọc được tại SHA bất biến:
  README và các tệp mã/cấu hình chức năng liên quan qua GitHub API, không clone
  hoặc chạy mã. Mô tả ngắn nêu mục đích/chức năng quan sát được, kèm citation
  đường dẫn + SHA để người dùng xem, sửa và duyệt. Không đủ căn cứ thì hỏi người
  dùng bổ sung; không suy vai trò/thành tích. Quy tắc hiện tại cấm gửi code/diff
  cho Gemini tiếp tục có hiệu lực; chưa chọn mô hình ngoài để tóm tắt repository.
- Repo list tải trang đầu 5 mục và prefetch tuần tự tối đa tổng 15 mục trong
  phiên. Sau mục 15 chỉ tải trang GitHub kế tiếp khi người dùng bấm “Xem thêm”.
  Giữ cursor để retry; lỗi không làm mất trang đã tải.
- Menu Lịch sử, GitHub & CV, Tạo CV & PDF dùng cache trình bày trong bộ nhớ gắn
  tài khoản/phiên và làm mới nền. Không cache quyền/token, không lưu CV/repo vào
  localStorage/IndexedDB. Logout/đổi tài khoản xóa cache; mutation chỉ invalidate
  khóa liên quan sau xác nhận thành công của server. Mọi owner/source/approval
  check vẫn thực hiện khi đọc và mutation.

Đây là thiết kế, chưa triển khai. Nó thay ghi chú cũ về prefetch mọi trang và mô
tả dự án chỉ dựa trên metadata/dấu vết.

> Điều chỉnh theo phản hồi người dùng 2026-10-20: công nghệ level=technology
> được chọn và xác nhận vai trò mine/partial vẫn gửi trong facts với
> verification=user_confirmed, implementationVerified=false. Không nâng level
> hoặc mô tả như công việc đã triển khai. Unsure/notmine vẫn bị loại. Quy tắc này
> thay phần loại toàn bộ technology khỏi Builder trong mô tả triển khai trước.

Ngày: 2026-10-20. Phạm vi, hai luồng và ranh giới service đã được người dùng xác nhận.
Người dùng đã duyệt phần dữ liệu, duyệt phiên bản và xuất PDF trong bản thiết kế.
Stack, engine PDF, hợp đồng API/SQL cụ thể và chỉ tiêu nghiệm thu còn cần hoàn thiện;
chưa có implementation hoặc migration.

## Quyết định đã chốt

| Quyết định | Phương án khác | Lý do |
| --- | --- | --- |
| Tạo `services/7.cv-builder-service/` | Mở rộng Advisor; tạo CV trong chat | Phát triển, triển khai và bảo trì nghiệp vụ CV độc lập |
| Giữ bộ đọc GitHub tại Advisor giai đoạn đầu | Di chuyển connector cùng lúc | Tận dụng code hiện có, giới hạn phạm vi thay đổi |
| Builder sở hữu đối chiếu, xác nhận, bản nháp, phiên bản và PDF | Advisor tiếp tục sở hữu phiên bản/tệp xuất | Ranh giới nghiệp vụ rõ; Parser giữ tài liệu gốc và revision trích xuất |
| Hai đầu vào có/không có CV, cùng bộ biên soạn | Hai pipeline tạo CV riêng | Dùng chung quy tắc sự thật, duyệt và xuất |
| Dữ liệu có nguồn, tách nhãn CV/bằng chứng/vai trò tự khai; biểu mẫu bổ sung hồ sơ | Gán kỹ năng trực tiếp từ công nghệ trong repo | Người dùng đã duyệt; tránh biến sự hiện diện công nghệ thành xác minh năng lực |
| Snapshot/hash, revision bất biến; đổi đầu vào phải duyệt lại | Sửa trực tiếp bản đã duyệt | Người dùng đã duyệt; tránh xuất hoặc áp dụng nội dung cũ |
| PDF từ đúng revision approved, một mẫu A4 Việt–Anh, lưu private | Xuất từ bản nháp hoặc công khai object | Người dùng đã duyệt; kiểm soát nội dung và quyền tải |

Đối tượng: sinh viên IT/intern/fresher. Việt–Anh, một mẫu PDF, tối đa ba repo/lượt.
Không tự tạo kinh nghiệm/thành tích, suy mức thành thạo/số năm, chạy code repo,
gửi code/diff cho LLM, tự nộp hồ sơ hoặc tự thay điểm matching.

## Luồng và dữ liệu đã duyệt

- Có CV: chọn revision confirmed và repo → thu thập → đối chiếu → xác nhận vai trò/
  nội dung bổ sung → bản nháp → chỉnh sửa → duyệt phiên bản → PDF.
- Chưa có CV: chọn repo → thu thập → xác nhận kỹ năng/dự án → bổ sung hồ sơ →
  bản nháp → chỉnh sửa → duyệt phiên bản → PDF. Không tạo CV giả để qua validation.
- Nhãn đối chiếu: `present`, `not_found`, `needs_clarification`; không có CV dùng
  `not_applicable`. Nhãn nói về nội dung CV, không kết luận năng lực ứng viên.
- Tách trạng thái đối chiếu khỏi mức bằng chứng (`technology`, `implementation`,
  `contribution`) và vai trò tự khai (`mine`, `partial`, `unsure`, `notmine`).
- Mỗi nhận định có evidenceId, repo snapshot/SHA, CV sourceId nếu có, lý do,
  phạm vi đã quét và xác nhận người dùng. Dependency đơn lẻ không đủ để viết
  “đã triển khai”; vai trò chưa rõ cần hỏi thêm hoặc bỏ khỏi đề xuất tự động.
- Biểu mẫu hỏi tên, liên hệ, vị trí mục tiêu, học vấn, ngôn ngữ CV; hỏi thêm vai trò,
  phần việc và thời gian dự án. Kinh nghiệm, chứng chỉ, thành tích là tùy chọn;
  không ép ứng viên chưa đi làm cung cấp kinh nghiệm. Dữ liệu nhập là tự khai.
- CV cấu trúc gồm thông tin cá nhân, giới thiệu, học vấn, kỹ năng, dự án và các mục
  tùy chọn. Bản có CV giữ thông tin hợp lệ ngoài GitHub; không mất mục do schema hẹp.
- LLM chỉ đề xuất JSON theo schema từ dữ kiện đã duyệt. Kiểm tra nguồn từng nhận
  định, hiển thị thay đổi từng mục, cho sửa/bỏ; validator không bảo đảm hết bịa đặt.

## Hợp đồng và ownership đề xuất

Builder sở hữu bảng tiền tố `cv_builder_*`: hồ sơ làm việc, input snapshot,
xác nhận, revision bất biến, generation/export job và metadata object private.
Không ghi bảng Parser/Advisor; không coi generated revision là Parser revision.

Advisor cần hợp đồng nội bộ mới trả evidence snapshot owner-bound, schemaVersion,
jobId, snapshotHash, SHA, coverage và trạng thái quyền; không trả credential/code/diff.
Phải tách collection khỏi CV: JobInput, worker, RPC SQL002, preview và UI hiện
giả định có CV. Thêm nhánh repo-only có version rõ, giữ tương thích luồng cũ.
Không tái sử dụng consent gửi LLM cũ cho dữ liệu/đích mới.

Parser cung cấp revision confirmed qua hợp đồng chỉ đọc có xác thực. Builder kiểm
owner và tình trạng nguồn khi nhận, trước sinh, duyệt và xuất. Giao tiếp HTTP nội bộ
theo allowlist cố định, identity đã xác minh và credential nội bộ; không nhận URL tùy ý.
Workflow tiếp tục sở hữu workflow phân tích/xóa tài khoản; Builder sở hữu job cục bộ.
Nếu cần matching, tạo PDF đã duyệt rồi upload/confirm qua Parser theo luồng chuẩn;
chưa bổ sung cầu nối generated revision → Matcher trong MVP.

API dự kiến qua Gateway `/api/cv-builder`: tạo/xem/xóa hồ sơ, đối chiếu, xác nhận
bằng chứng, lưu revision, preview dữ liệu gửi LLM, generate, approve, export và đọc
job/download. URI/payload/status cụ thể chốt ở hợp đồng trước code. Client không
quyết userId/quyền; mutation dùng requestId và expectedRevision để chống ghi đè.

## Phiên bản, lỗi và quyền dữ liệu

Input snapshot gắn hash của CV, evidence, hồ sơ, lựa chọn và consent. Sửa đầu vào
hủy hiệu lực duyệt/sinh đang chạy; worker finish phải kiểm generation/lease và
tombstone. Retry cùng request trả cùng job, không tạo revision/PDF trùng.
Lỗi từng repo giữ phần thành công, công bố thiếu coverage và yêu cầu chấp nhận
phân tích một phần. Timeout/quota giữ nháp, retry hữu hạn, không giả thành công.

Ngắt/mất quyền GitHub: giữ lịch sử theo chính sách hiện có, chặn sinh/duyệt/xuất
mới từ nguồn đó; đổi repo/SHA yêu cầu phân tích và duyệt mới. Purge GitHub phải dọn
cả snapshot, nháp, revision và PDF dẫn xuất trong Builder; xóa tài khoản cũng vậy.
Xóa CV nguồn cần vô hiệu nguồn và dọn dữ liệu dẫn xuất theo hợp đồng xóa; không
cho job muộn tái tạo dữ liệu. Xóa chỉ hoàn tất khi metadata và object đã được dọn.
PDF đã được tải ra thiết bị không thể thu hồi; cần nêu rõ trên luồng xóa.

## Xuất PDF đã duyệt và đề xuất vận hành

Renderer nhận đúng revision approved/hash cùng templateVersion; escape dữ liệu,
không cho HTML tùy ý, không tải URL/font/ảnh từ repo hoặc người dùng. Một mẫu A4,
font Việt–Anh đóng gói nội bộ, chữ chọn/copy được, phân trang không cắt nội dung.
Engine PDF và thư viện chọn sau thử nghiệm container nhỏ; không chốt dependency
hoặc chi phí khi chưa đối chiếu tài liệu chính thức và kiểm tra môi trường.
Preview/tệp tải dùng cùng renderer và revision. Object private, download xác thực
owner, trạng thái nguồn và xóa; không dùng bucket công khai hoặc URL vĩnh viễn.

Đề xuất FastAPI/Python để dùng lại shared runtime; Supabase PostgREST/RPC và private
Storage, API/worker cùng code nhưng container riêng. Đây chưa là quyết định stack.
Demo 10 người đồng thời, nhóm tự vận hành, chưa 24/7; lưu bản nháp và phục hồi job.
Đo riêng collection/generation/export, 1 và 10 người, báo p50/p95 và tỷ lệ lỗi;
chưa cam kết số giây. Mặc định không training, không log CV/code/secret. Retention
provider, quota, TTL, queue limits và ngân sách cần chốt trước triển khai công khai.

## Kiểm chứng và điểm cần duyệt

Kiểm thử hai luồng với dữ liệu giả lập: alias/song ngữ, CV đã có/thiếu/mâu thuẫn,
fork/nhóm/dependency-only/partial repo; nguồn thiếu không được nâng thành kỹ năng.
Kiểm PostgreSQL thật cho owner, race revision/approval, lease/retry và xóa lúc job
đang chạy; kiểm payload LLM đúng hash/consent và không code/diff/credential.
PDF kiểm font Việt, nhiều trang, text extraction, nội dung dài, injection/SSRF,
đúng bản duyệt, tải khác owner bị chặn và dọn object sau xóa/purge.
Browser desktop/mobile sáng/tối dùng semantic tokens Stitch hiện có; mock PASS
không thay cloud E2E với GitHub, Supabase, LLM và storage thật.

Cơ chế dữ liệu/bằng chứng/biểu mẫu, duyệt phiên bản và xuất PDF đã được người dùng
chấp thuận. Không yêu cầu duyệt lại các quyết định này. Còn cần hoàn thiện hợp đồng
repo-only và xóa dẫn xuất ở mức API/SQL, chọn stack/renderer, tiêu chí chất lượng/
độ trễ và xác minh retention provider; các lựa chọn kỹ thuật chưa phải đã được duyệt.
Review độc lập ranh giới quyền/dữ liệu phải hoàn tất trước implementation theo
yêu cầu brainstorming của thiết kế GitHub hiện có; chưa thực hiện trong kế hoạch này.

## Kinh nghiệm công nghệ theo repo — 2026-12-07

Người dùng duyệt: sau khi xác nhận công nghệ (mine/partial), mỗi "Dự án nổi bật" có khối
"Kinh nghiệm công nghệ" gồm một bullet cho mỗi công nghệ: dùng để làm gì và ở tệp nào.
- Advisor giữ tối đa 5 vị trí `{path, level, features}` mỗi skill; mục đích suy luận bằng
  quy tắc (feature cùng tệp + vai trò mặc định của công nghệ). Dependency chỉ khai báo trong
  manifest có mục đích `dependency_declared`, không được viết thành công việc triển khai.
- Payload Gemini (`promptVersion` 3, cần preview/consent mới) thêm `projectUses` theo khóa mờ
  `repo-N`: skill, level, role, verification, purposes. Không gửi tên repo, repositoryId,
  đường dẫn, code hay diff.
- Gemini trả section `repo-uses-N`; Builder kiểm từng dòng (đúng một skill của repo đó, có
  citation, không số/đường dẫn, không động từ triển khai cho dependency). Dòng lỗi hoặc thiếu
  dùng câu mẫu cục bộ, nên mỗi fact đã xác nhận luôn có một bullet và job không thất bại vì
  một bullet. Sau đó Builder gắn tối đa 3 đường dẫn cục bộ và đổi id thành
  `repo-uses-<repositoryId>`.
- Frontend gộp bullet vào `repo-project-<id>` (sau mô tả README), không hiển thị
  `repo-uses-*` riêng, và giữ bullet đã lưu khi đổi lựa chọn/ngôn ngữ.
- Không tạo mục "Kinh nghiệm làm việc" từ repo (không công ty/thời gian).

### Bổ sung: chức năng có bằng chứng (2026-12-07)
- Advisor trích `resources` (tour, booking, …) từ route và tên tệp controller/router tại SHA đã
  pin; mỗi mục kèm tối đa 3 bằng chứng `{path, route}`; `httpRoutes` khi thấy route có HTTP method.
- Tên chức năng là nhãn gửi cho Gemini (`projectUses[].resources`, `restful`), chỉ khi repo có fact
  API đã triển khai. Gemini đánh dấu `[[tên]]`; Builder chỉ nhận tên thuộc repo đó, kiểm mọi mục
  trong danh sách, chặn "RESTful" khi không có route HTTP; lỗi → câu mẫu
  "Xây dựng RESTful API cho … bằng <framework>". `promptVersion` 4.
- Bullet trong CV không còn đường dẫn; màn duyệt hiển thị "Bằng chứng trong repo" (route/tệp, link
  GitHub tại commit) cho từng chức năng và công nghệ.

### Bổ sung: nơi áp dụng broker/CSDL — đợt 1 (2026-12-08)
- Advisor thêm RabbitMQ/Kafka vào danh mục (`TECH`, `USAGE`, mục đích `messaging`) và module
  `github_applications.py`: `repo.applications = {skill: {role, areas[{name, evidence[{kind, path,
  detail?}]}]}}`, tối đa 8 khu vực/skill, 3 bằng chứng/khu vực. Tên khu vực lấy từ tên queue/exchange/
  topic (lời gọi broker, annotation, hằng `*_QUEUE`), tệp Consumer/Producer/Listener, entity JPA/
  TypeORM/Sequelize/SQLAlchemy/Django, model Mongoose/`@Document`, bảng SQL (`CREATE TABLE`, `INSERT
  INTO`… trong tệp .sql hoặc tệp có `.query(`/`.execute(`). Tên qua cùng bộ chuẩn hóa với chức năng
  API; bỏ từ kỹ thuật (queue, event, created, entity…). Khu vực broker chỉ tính trong tệp vừa có lời
  gọi broker vừa nhắc thư viện. Entity/bảng chỉ gán khi repo có đúng một CSDL quan hệ.
- CSDL chỉ khai báo trong manifest nhưng có entity/bảng (hoặc broker có lời gọi) được nâng lên
  `implementation` (`contribution` nếu tệp do người dùng đổi); locations là các tệp đó.
- Ngân sách đọc 60 tệp, ưu tiên thêm tệp consumer/producer/config broker, entity/model, `.sql`.
- Migration `202612080001` cho RPC project evidence trả thêm `applications`; fence không đổi.
- Builder (`promptVersion` 5): fact implementation/contribution có `application` (messaging|database)
  và `areas`. Câu mẫu: "Áp dụng RabbitMQ để xử lý bất đồng bộ cho …", "Thiết kế lưu trữ dữ liệu MySQL
  cho …" (VI/EN, có biến thể "Tham gia"). Kiểm câu: tên `[[ ]]` phải thuộc areas của chính fact
  (resources chỉ cho fact API), dòng không phải API không được nói "API"/"RESTful", danh sách sau
  cho/for/trong/in không có từ ngoài danh mục. Tối đa 5 bullet/repo: API → có khu vực → triển khai →
  khai báo; skill dư vẫn nằm trong dòng công nghệ.
- Frontend: câu dự phòng `applicationSentences` khi chưa có bullet sinh; màn duyệt liệt kê
  "<Skill>: hàng đợi / topic" hoặc "entity / bảng dữ liệu" với link tệp tại SHA.
- Repo cần đọc lại để có `applications`; đợt 2 (Redis, JWT/Security, React) và đợt 3 (testing,
  Compose, Socket.IO) chưa làm.

### Bổ sung: đợt 2 — Redis, JWT/Spring Security, React (2026-12-08)
- Danh mục thêm `jwt` (jsonwebtoken, jjwt, PyJWT, python-jose, flask-jwt-extended, simplejwt) và
  `spring-security`; lời gọi `jwt.sign/verify`, `Jwts.builder`, `SecurityFilterChain`,
  `@EnableWebSecurity`, `@PreAuthorize`… là implementation; mục đích mặc định `authentication`.
- `applications` thêm vai trò:
  - `caching` (Redis): tên cache `@Cacheable/@CacheEvict/@CachePut` và tiền tố key (`cart:`, `product:`)
    trong tệp có client Redis. Key `session:`/`otp:` gộp vào khu vực `auth` ("xác thực").
  - `authentication` (JWT, nếu không có thì Spring Security): route Express có middleware xác thực,
    `requestMatchers(...).authenticated()/hasRole(...)`, controller có `@PreAuthorize`/`@Secured`/
    `Depends(get_current_user)`/`@UseGuards`; bỏ khu vực `auth` (chính là phần đăng nhập).
  - `ui` (React): tệp trong `pages|views|screens/`, `app/<seg>/page.tsx` và `path` của react-router;
    bỏ từ giao diện chung (page, list, detail, home, not found…).
- Chỉ `messaging`, `database`, `caching` được nâng mức khai báo lên implementation; route được bảo
  vệ và tên trang không nâng mức. Ngân sách đọc 70 tệp, ưu tiên thêm middleware/auth, cấu hình
  Security/Cache, `App.tsx`/router.
- Câu mẫu: "Sử dụng Redis để lưu đệm dữ liệu cho …", "Áp dụng JWT để xác thực truy cập cho …",
  "Xây dựng giao diện React cho …" (VI/EN, có biến thể "Tham gia"). Hình dạng payload không đổi nên
  `promptVersion` giữ 5; không cần migration mới.

### Bổ sung: đợt 3 — testing, Docker/Compose, Socket.IO (2026-12-08)
- `testing` (JUnit, Jest, Vitest, pytest): tên tệp test (`OrderServiceTest.java`, `booking.controller.spec.ts`,
  `test_refund.py`, `__tests__/Cart.tsx`), bỏ từ chung (service, controller, application, context…).
  Tệp Java → JUnit, .py → pytest, JS/TS → Jest hoặc Vitest (cả hai thì theo import `vitest`). Tên tệp
  không nâng mức; tệp test được ưu tiên đọc sau tệp chức năng để thấy `@Test`/`describe(`.
- `containerization` (Docker): service trong `services:` của `docker-compose*.yml`/`compose*.yaml` (đọc
  không cần thư viện YAML) và thư mục có `Dockerfile`; bỏ service hạ tầng (mysql, redis, rabbitmq, nginx,
  kafka, …). Tệp compose được đọc và tính là khai báo Docker; Dockerfile trong thư mục con nay được nhận.
- `realtime` (skill mới `socketio`: socket.io, python-socketio, flask-socketio): tên sự kiện
  `socket.on/emit`, `io.to(...).emit`, `@socketio.on` và namespace `io.of('/x')`; bỏ connection,
  disconnect, join, typing…
- containerization và realtime được nâng mức khai báo lên implementation; testing thì không.
- Câu mẫu: "Viết kiểm thử tự động bằng JUnit cho …", "Đóng gói container cho … bằng Docker",
  "Áp dụng Socket.IO để cập nhật thời gian thực cho …". Mục đích thêm `realtime`. Không migration mới,
  `promptVersion` giữ 5.

