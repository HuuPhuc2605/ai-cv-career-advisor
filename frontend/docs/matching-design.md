# Matching thật trong workspace — thiết kế đã duyệt

Phạm vi và bố cục từng bước được người dùng xác nhận ngày2026-10-14.
CV bắt buộc, JD tùy chọn; không có bộ chọn mode. Có JD thì specific_jd, không JD
thì người dùng chọn reference đã duyệt từ Matcher. Dùng React/TypeScript/Vite và
Stitch tokens hiện có, hỗ trợ sáng/tối/mobile. Demo công khai giữ dữ liệu mẫu riêng.

## Luồng và thành phần

Workspace giữ màn hình trích xuất hiện có và thêm mục Đối chiếu CV. Có thể chuyển
CV vừa trích xuất sang đối chiếu; trong đối chiếu cũng có upload CV/JD trực tiếp.
Tài liệu → trích xuất → kiểm tra/sửa các trường cấu trúc → tạo/confirm revision →
chọn nghề nếu không có JD → Workflow matches → polling Matcher → kết quả/dẫn chứng.
Source segments không sửa; yêu cầu JD phải có citation thuộc nguồn đã trích xuất.

Feature matching gồm API với runtime validation, hooks điều khiển từng tài liệu,
hook chạy matching, review và kết quả. Dùng state cục bộ/hooks/ref thay thư viện
global mới: trạng thái phạm vi một workspace, API client refresh đã dùng chung.
Không lưu CV/token/JSON vào storage; đổi tài khoản remount workspace. Navigation
tài khoản giữ tiến trình; đổi file/revision/reference xóa kết quả cũ và đổi requestId.
Response muộn bị bỏ qua; lỗi mạng giữ identity, confirm revision idempotent/replay.

Gateway allowlist thêm revision/confirm, careers, matches và tạo matching Workflow;
Docker thêm upstream Matcher. Parser xác định documentType từ metadata được đăng ký,
không lấy loại mặc định CV từ event legacy. Không tự chạy SQL hoặc seed catalog.
Catalog trống hiển thị rõ và chặn nhánh career_reference; JD vẫn dùng được.

## Ràng buộc và kiểm chứng

Demo tối đa10 phiên; polling hữu hạn và có nút tiếp tục khi lỗi mạng. Chưa cam kết
latency/quality; điểm là rubric, không xác suất tuyển. Ba outcomes, mandatory gaps,
source kind/title/version/date và trích dẫn nguyên văn; không tự tạo kinh nghiệm.
Service6/chat/export không thuộc scope. Không cache hoặc gửi dữ liệu thật khi test.
Build/unit/Gateway/Parser regression, browser scenarios hai mode/empty/error/replay/
changed input/mobile/dark; cloud smoke dùng fixture synthetic khi khả dụng.

## Decision log

| Quyết định | Phương án khác | Lý do |
| --- | --- | --- |
| Luồng từng bước workspace | Trang matching riêng | Người dùng chọn; giữ trạng thái khi điều hướng |
| Hook/state phạm vi feature | Thêm Redux/Zustand/Query | Một workspace, chưa cần cache global; giữ client refresh chung |
| Sửa trường cấu trúc, nguồn readonly | JSON editor mặc định | Dễ kiểm tra, giữ provenance và citation |
| Reference đã duyệt qua API | Seed mẫu ngầm | Không coi dữ liệu thử là tiêu chí thật |
| Parser metadata định vai trò | Tin event/frontend | Event legacy thiếu documentType; backend là nguồn quyết định |

## Kế hoạch

1. Nối Gateway/Docker, metadata JD và replay revision.
2. API typed/validated, input hook, review, career selector, kết quả.
3. Tích hợp workspace và CV đã trích xuất; giữ demo và parser regression.
4. Kiểm thử, render mobile/dark, cập nhật hợp đồng/runbook và giới hạn thực tế.

## Tiêu chí nghề từ DB — 2026-10-14

Người dùng xác nhận ánh xạ careers → career_skills → skills: ESSENTIAL là bắt buộc, OPTIONAL là tiêu chí bổ sung; không suy ra required_level đang NULL. Đã xuất 83 snapshot ESCO approved vào matcher_catalog_versions theo xác nhận này, giữ source_uri và version bất biến. 925 skills/5322 liên kết nguồn được đọc, không sửa bảng nguồn. scripts/sync_career_catalog.py --approved-by <reviewer> là thao tác vận hành có chủ đích; không chạy tự động khi user mở frontend. Chạy lại dữ liệu không đổi không tạo version; thay đổi tạo version mới. Giữ rubric evidence-v1.1, OPTIONAL vẫn tham gia điểm theo rubric; mandatory gaps chỉ gồm ESSENTIAL chưa đáp ứng. Tối đa 300 yêu cầu/kết quả để không cắt nghề có 116 liên kết. Frontend GET careers hiện có 83 nghề để chọn và match. Không JD thì chọn reference; JD vẫn là nguồn chính khi có JD. Không suy ra năng lực chỉ từ skill label; Matcher cần nguồn CV và bằng chứng. Phương án đọc trực tiếp dữ liệu biến động khi match không dùng vì phá tính ổn định phiên bản. ESCO snapshot phản ánh catalog, không phải một JD hay mức tuyển dụng intern đã được hiệu chỉnh.

## Thu gọn thông tin — 2026-10-15

CV mặc định mở kỹ năng; kinh nghiệm/dự án/học vấn mở khi cần và mount lười. JD hiện3 yêu cầu trước, nguồn/chỉnh sửa thu gọn. Nguồn gốc chỉ mount khi mở. Kết quả hiện5 yêu cầu và xem thêm từng5; filter reset giới hạn. Không cắt dữ liệu revision/matching/score. Reset mở rộng khi job đổi. Poll extraction500ms đầu5s rồi1200ms; không hứa latency toàn luồng5s từ mock/component.

## Chọn nghề dễ đọc — 2026-10-15

Việt hóa lớp hiển thị cho83 tên nghề catalog hiện có, giữ title/referenceId/version/criteria gốc ở backend. Nghề mới chưa có bản dịch giữ nguyên tên. Options chỉ hiện tên, bỏ hậu tố nguồn/phiên bản; sắp xếp theo tiếng Việt. Ô tìm kiếm lọc cả tên Việt/Anh, không phân biệt hoa/thường/dấu, hỗ trợ nhiều từ. Giữ native select cho bàn phím/mobile; tìm kiếm không thay lựa chọn cũ, lựa chọn ngoài kết quả lọc được giữ riêng trong nhóm Đang chọn. Chỉ thao tác chọn nghề mới làm vô hiệu kết quả matching. Sau chọn, tìm kiếm reset; metadata và tên gốc xem ở Thông tin nguồn tham chiếu. Tiêu đề kết quả dùng cùng bản dịch, không dịch hoặc sửa nội dung tiêu chí.

## So sánh nhiều mục tiêu — 2026-12-13

Một CV có thể chạy một lượt so sánh với tối đa năm JD. Frontend gửi một comparison logic qua Workflow; backend tạo một bản ghi cha và các workflow con, mỗi mục tiêu vẫn dùng matcher hiện tại để giữ nguyên rubric, evidence, mandatory gaps và citation. Client poll một endpoint owner-bound duy nhất, hiển thị tiến trình từng mục tiêu, giữ thứ tự chọn khi đang chạy và sắp xếp giảm dần theo score chính thức khi hoàn tất.

Màn hình dùng một dải xếp hạng làm tablist. Mỗi tab tương ứng với một JD và nội dung chi tiết tái sử dụng `MatchingResults` hiện tại, nên người dùng vẫn xem được toàn bộ điểm phù hợp, nhóm kết quả, khoảng thiếu và dẫn chứng trong cùng màn hình. Một mục tiêu lỗi không làm mất các mục tiêu đã hoàn tất; trạng thái partial và nút chạy lại được giữ rõ ràng.

Chế độ nghề có hai lựa chọn: một nghề cụ thể hoặc tất cả nghề đã duyệt. Chế độ tất cả không full-match toàn bộ catalog: Workflow đọc CV đã xác nhận, lấy shortlist tối đa 15 nghề bằng bước lọc skill overlap có độ bao phủ cao, sau đó mới chạy matcher chính thức. Backend vẫn trả score cuối từ matcher, còn UI chỉ mở tối đa top 5 nghề sau khi xếp hạng. Đây là tối ưu latency ở bản đầu, không coi shortlist là score tuyển dụng; bước retrieval semantic hoặc tăng concurrency là hướng mở rộng sau khi đo runtime thật.
