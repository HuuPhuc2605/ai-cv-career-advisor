# Đối chiếu CV với JD hoặc nghề trong DB

Chạy stack theo [Docker README](../../DOCKER_README.md), truy cập http://127.0.0.1:8080. Khi chạy bằng script local, frontend ở http://127.0.0.1:5173.

1. Đăng nhập và mở **Đối chiếu CV**. CV vừa trích xuất ở màn hình cũ có thể chuyển sang đây.
2. Chọn CV PDF/DOCX tối đa 10 MB; thêm JD nếu cần đối chiếu vị trí cụ thể. Bấm trích xuất cho từng tài liệu.
3. Kiểm tra các trường và nguồn gốc, sửa nội dung đúng với hồ sơ rồi xác nhận từng tài liệu. Yêu cầu JD phải có trích dẫn thuộc JD.
4. Nếu không có JD, chọn nghề từ danh mục đã duyệt. Hiển thị phiên bản, nguồn và ngày thu thập để xác nhận mục tiêu.
5. Chạy đối chiếu và xem điểm trên 100, ba nhóm mức đáp ứng, yêu cầu bắt buộc cần thêm bằng chứng và trích dẫn CV/JD. Bộ lọc giúp xem từng nhóm.

JD lỗi không tự chuyển sang nhánh nghề. Có thể thử lại hoặc bấm **Bỏ JD** rõ ràng. Sửa tài liệu hoặc đổi nghề làm mất hiệu lực kết quả cũ và cần xác nhận lại. Lỗi mạng giữ identity của request để thử lại; workflow đã dừng tạo lượt trích xuất mới. Không lưu CV/JD hoặc token vào localStorage.

## Điều kiện vận hành

Các migration Parser/Workflow/Matcher trong runbook phải được áp dụng; Parser cần worker, Gemini và storage; Matcher cần model E5 và broker. Danh mục đã có 83 nghề ESCO từ `careers`, `career_skills`, `skills`, xuất thành reference có phiên bản theo xác nhận của người dùng. ESSENTIAL là yêu cầu bắt buộc; OPTIONAL là tiêu chí bổ sung và vẫn tham gia rubric điểm. Nguồn ESCO hiển thị bên cạnh nghề. Không suy ra mức thành thạo từ các trường đang trống. Khi quản trị viên thay dữ liệu nguồn, chạy script sync trong Matcher với `--approved-by` để tạo phiên bản mới; không sửa tiêu chí của kết quả cũ.

Điểm thuộc rubric backend, không phải xác suất được tuyển. Chỉnh trường cấu trúc không tự tạo bằng chứng mới: Matcher vẫn kiểm tra nguồn gốc. Chat, Advisor và xuất CV chưa được nối vào luồng matching thật.

JD DOCX có thể có đoạn nguồn rỗng do xuống dòng. Giao diện giữ nguyên đoạn/ID để bảo toàn revision, nhưng chỉ cho chọn đoạn có nội dung làm nguồn yêu cầu. Không loại bỏ cả kết quả JD vì đoạn rỗng; dẫn chứng vẫn phải là trích dẫn hợp lệ.

## API qua Gateway

Tất cả endpoint dưới `/api` dùng `Authorization: Bearer <access token>`; frontend gọi client chung có refresh cookie. ID tài liệu/revision/task phải thuộc chủ sở hữu; không có quyền ghi danh mục từ frontend.

| Endpoint | Dữ liệu/hành vi |
| --- | --- |
| `POST /api/documents?filename=cv.pdf&documentType=cv` | Binary PDF/DOCX, `Idempotency-Key` UUID; JD dùng `documentType=jd`; trả `cvId` |
| `POST /api/workflows` | `{cvId, requestId}`; trả `data.taskId` |
| `GET /api/workflows/{taskId}` | Đọc `data.currentState`, phát hiện lượt dừng chưa tạo parser job |
| `GET /api/documents/{cvId}?taskId={taskId}` | `state`, `jobId`, `result.extractedData`; 404 khi job chưa tồn tại |
| `POST /api/documents/{cvId}/revisions` | `{parentId, data, requestId}`; trả `revisionId`; retry giữ requestId |
| `POST /api/documents/revisions/{revisionId}/confirm` | Trả `{revisionId, confirmed: true}` sau khi xác nhận thành công |
| `GET /api/careers` | Danh sách reference đã duyệt: referenceId, careerId, title, version, language, sourceKind, sourceUri, collectedAt |
| `POST /api/workflows/matches` | `{requestId, cvRevisionId, jdRevisionId}` hoặc `{requestId, cvRevisionId, referenceId}`; trả `data.taskId` |
| `GET /api/matches/{taskId}` | Mode/revision/reference, state, superseded, result và errorCode; result gồm score, requirements, evidence, jdEvidence, mandatoryGaps, categoryScores, warnings |
| `POST /api/workflows/comparisons` | `{requestId, cvRevisionId, jdRevisionIds: [...]}` với 1–5 JD, hoặc `{referenceId}`, hoặc `{allCareers: true}`; trả `data.comparisonId` |
| `GET /api/comparisons/{comparisonId}` | Tiến trình tổng hợp, số mục tiêu hoàn tất/thất bại và các item; item completed có score/result đầy đủ, item lỗi có errorCode |

Client kiểm tra payload khi chạy; chặn response sai task/revision hoặc dẫn chứng không thuộc nguồn CV. 401 yêu cầu xác thực; 404 không tìm thấy/không được phép đọc; 409 xung đột phiên bản; 422 đầu vào sai; 503 dịch vụ chưa sẵn sàng. Lỗi không fallback sang mock.

Với nhiều JD, giao diện hiển thị một tab cho mỗi JD đã chọn và tự sắp xếp các tab theo score giảm dần khi tất cả item kết thúc. Với `allCareers`, server có thể xử lý tối đa 15 nghề shortlist nhưng giao diện chỉ hiển thị top 5. Kết quả đã hoàn tất được hiển thị ngay trong lúc các item còn lại đang chờ; không cần giữ màn hình trắng đến khi toàn bộ comparison kết thúc.

## Kiểm chứng ngày 2026-10-14

Build/typecheck, 14 unit tests, 15 browser tests dùng API giả lập và 5 Gateway tests đạt. Browser bao phủ hai chế độ, xác nhận/replay, đổi đầu vào, danh mục trống, JD lỗi, workflow chưa có job, nhập kỹ năng nhiều dòng, desktop/mobile và sáng/tối. Ảnh render lưu tại `.local/ui-review/matching`.

Cloud smoke thực tế chạy Supabase Auth/JWKS, Workflow, RabbitMQ và Matcher cho cả `specific_jd` và `career_reference`: COMPLETED, kiểm tra ownership/replay/outbox đạt, dữ liệu thử đã dọn. Smoke dùng nội dung trích xuất giả lập đã xác nhận và reference tạm, không gọi Gemini hoặc kiểm chứng toàn luồng upload mới qua trình duyệt. Không coi thời gian smoke là SLA upload → kết quả.

## Sửa điểm từ bằng chứng chưa xác minh — 2026-10-14

Người dùng báo tất cả outcome partial nhưng score50. Nguyên nhân rubric cũ cộng0.5 mỗi partial gồm cả semantic relatedness. Rubric verified-evidence-v2 chỉ met nhận1; partial/not_evidenced nhận0, giữ category weights và mẫu số toàn yêu cầu. Partial chỉ giữ dẫn chứng liên quan để kiểm tra, không suy ra đã đáp ứng. Version mới gắn kết quả mới; không ghi đè kết quả lịch sử. UI giải thích quy tắc và cho tạo lượt đối chiếu mới trên revision đã xác nhận. Kiểm thử cosine0.99 với yêu cầu senior/10years vẫn score0; một met/một partial nhận50. Không tuyên bố baseline xác minh được mọi yêu cầu phức tạp.
