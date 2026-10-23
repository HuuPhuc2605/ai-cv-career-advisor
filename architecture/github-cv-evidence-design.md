# Thiết kế đối chiếu bằng chứng GitHub với CV

> Mở rộng đã xác nhận 2026-10-20: thêm service CV Builder riêng cho đối chiếu,
> xác nhận, biên soạn CV có/không có CV gốc và xuất PDF. Bộ đọc GitHub vẫn thuộc
> Advisor giai đoạn đầu. Xem [thiết kế Builder](cv-builder-design.md) và
> [kế hoạch](../github-cv-builder-plan.md). Chi tiết đang chờ duyệt, chưa đổi runtime;
> yêu cầu CV bắt buộc và chỉ sao chép dưới đây mô tả luồng GitHub hiện có.

Ngày chốt: 2026-10-17. Trạng thái: người dùng đã duyệt phạm vi, phương án,
kiến trúc, luồng sử dụng, cách đánh giá bằng chứng, quyền dữ liệu và kiểm thử.
Đã triển khai code/SQL002/kiểm thử local theo nhật ký mục12; xem
`doc/github-cv-implementation.md` từ root. Chưa tạo GitHub App, áp SQL002 cloud
hoặc kiểm chứng tích hợp GitHub thật.

## 1. Tóm tắt phạm vi đã xác nhận

- Phục vụ sinh viên IT/intern/fresher: tìm kỹ năng, dự án và đóng góp có bằng
  chứng GitHub nhưng CV chưa đề cập hoặc diễn đạt chưa rõ.
- Liên kết tài khoản GitHub; người dùng chọn tối đa 3 repo công khai/riêng tư
  và một CV revision đã xác nhận. Mỗi lượt gắn với commit cụ thể của từng repo.
- Kết hợp bằng chứng GitHub và xác nhận vai trò của người dùng; không gán toàn
  bộ công nghệ trong repo cho chủ tài khoản hoặc coi xác nhận là đã xác minh.
- Có bước riêng “Đối chiếu GitHub với CV”; kết quả có bằng chứng, phần CV liên
  quan, lý do và gợi ý để sao chép. Người dùng có thể chọn đưa kết quả vào chat.
- Backend đọc mã nhưng chỉ gửi thông tin trích xuất và phần CV đã được người
  dùng duyệt tới Gemini. Không gửi mã nguồn/diff hoặc toàn bộ lịch sử repo.
- Không tự sửa CV, thêm điểm mới hoặc tính lại matching CV–JD/CV–nghề. Không
  chạy code trong repo, không dùng dữ liệu cho huấn luyện.
- Bản đầu phân tích sâu JavaScript/TypeScript, Python và Java; ngôn ngữ khác
  được ghi nhận nhưng chưa phân tích sâu. Nhóm hiện tại tự vận hành.

Đây là giai đoạn mở rộng của Advisor, thay ghi chú “GitHub để sau” trong phạm
vi thiết kế tính năng mới. Chat đã triển khai vẫn hoạt động theo hợp đồng hiện
tại; tài liệu này không phải bằng chứng hệ thống đã có khả năng đọc GitHub.

## 2. Giả định và yêu cầu vận hành đã duyệt

| Nội dung | Quyết định |
| --- | --- |
| Quy mô | Tối đa 10 người dùng đồng thời ở quy mô demo |
| Đầu vào | Một CV confirmed và tối đa 3 repo mỗi lượt |
| Phiên bản | Chốt commit khi bắt đầu; CV/mã mới cần lượt đối chiếu mới |
| Xử lý | Chạy nền; giữ kết quả và tiến trình từng repo, retry riêng repo lỗi |
| Thời gian | Mục tiêu lượt nhỏ hoàn tất trong 2 phút, cần đo; không tính thời gian người dùng xác nhận |
| Vận hành | Nhóm hiện tại, chưa yêu cầu 24/7 |
| Lưu mã | Không lưu bản sao mã lâu dài; dọn dữ liệu tạm khi xong/lỗi/hết hạn hoặc sau crash |
| Lưu kết quả | Lưu thông tin trích xuất, tham chiếu bằng chứng và xác nhận; chỉ chủ tài khoản truy cập |
| Phạm vi đọc | Giới hạn dung lượng/lịch sử; công bố phần đã đọc và chưa đọc, không tuyên bố quét toàn bộ khi bị giới hạn |

Giới hạn số tệp/bytes, lịch sử commit/PR, thời gian giữ dữ liệu tạm và định nghĩa
“lượt nhỏ” chưa có giá trị cụ thể; cần chốt khi lập kế hoạch dựa trên thử nghiệm.
Mục tiêu 2 phút là mục tiêu đo lường, không phải SLA hoặc kết quả benchmark.
Không gộp chỉ tiêu này vào SLO Parser hoặc chat Advisor hiện tại.

## 3. Phương án đã chọn

GitHub App với quyền đọc cần thiết trên repo được chọn; worker trong Advisor
đọc qua GitHub API. Worker là container riêng dùng cùng mã nguồn service 6,
không phải service nghiệp vụ mới. Không giữ request chat chờ quét repo.

Các phương án đã so sánh:

| Phương án | Đánh đổi | Kết luận |
| --- | --- | --- |
| Advisor worker + GitHub API | Tận dụng service hiện có, giới hạn dữ liệu dễ hơn; phải quản lý phân trang/quota/phạm vi chưa đọc | Đã chọn |
| Advisor worker + clone repo tạm | Thuận tiện đọc sâu Git; thêm dung lượng, thời gian tải và dọn bản sao | Chưa chọn |
| Service phân tích GitHub riêng | Scale/vận hành độc lập; tăng hợp đồng và chi phí vận hành | Chưa cần cho demo |

GitHub App là cơ chế ứng dụng CVision AI sẽ tích hợp, không phải yêu cầu người
dùng cài connector GitHub của môi trường trợ lý phát triển. Tách xác thực người
dùng liên kết khỏi quyền truy cập của App; việc App được cài lên repo không tự
chứng minh người dùng đang gọi có quyền đọc repo đó.

Nguồn tham chiếu về quyền: [GitHub Apps và OAuth apps](https://docs.github.com/en/apps/oauth-apps/building-oauth-apps/differences-between-github-apps-and-oauth-apps).
GitHub App hỗ trợ quyền chi tiết và repo được chọn. Bộ permission/token/event
cụ thể phải được đối chiếu từng endpoint trong kế hoạch triển khai; chưa có
đăng ký App hoặc cấp quyền thực tế trong nhiệm vụ tài liệu này.

## 4. Kiến trúc và quyền sở hữu

```mermaid
flowchart LR
    UI[Đối chiếu GitHub với CV] --> GW[API Gateway]
    GW --> API[Advisor API]
    API --> JOB[Job nền thuộc Advisor]
    JOB --> GH[GitHub API]
    JOB --> EXT[Trích xuất bằng chứng nội bộ]
    CV[CV revision đã xác nhận] --> COVER[Đối chiếu nội dung]
    EXT --> COVER
    COVER --> REVIEW[Xác nhận vai trò và duyệt dữ liệu]
    REVIEW --> LLM[Gemini tạo gợi ý]
    LLM --> RESULT[Kết quả có dẫn chứng]
    RESULT --> CHAT[Ngữ cảnh chat được chọn]
```

- **GitHub Connector:** quản lý liên kết, kiểm tra quyền và đọc tại commit cụ
  thể; token chỉ dùng backend, không có trong prompt/frontend/log.
- **Evidence Extractor:** phân tích nội bộ cấu hình/mã và commit/PR liên quan;
  xuất thông tin có cấu trúc, loại bỏ nội dung mã khỏi dữ liệu gửi LLM.
- **CV Coverage Analyzer:** đối chiếu thông tin trích xuất với đúng CV revision;
  phát hiện đã thể hiện, chưa rõ, chưa thấy hoặc chưa đủ căn cứ.
- **Advisor suggestion/chat:** chỉ nhận gói đã duyệt; tạo gợi ý giữ sự thật,
  gắn nguồn và phiên bản; không áp dụng sửa CV hoặc sửa điểm Matcher.

Advisor sở hữu ghi dữ liệu liên kết GitHub, job/tiến trình từng repo, kết quả
trích xuất, xác nhận vai trò, lần duyệt dữ liệu và gợi ý. Parser tiếp tục sở
hữu CV/revision; đọc qua hợp đồng có owner/version. Matcher tiếp tục sở hữu
matching/gap/score; tính năng này không ghi vào kết quả của Matcher.

Job và kết quả GitHub có vòng đời riêng trong Advisor, không sửa workflow phân
tích CV hiện tại. Cơ chế queue, schema/RPC/API và tích hợp điều phối/xóa hiện có
phải được thiết kế khi triển khai; tên bảng hoặc trạng thái chưa chốt ở đây.

## 5. Luồng sử dụng

1. Liên kết tài khoản, cấp quyền repo được chọn. Chỉ liệt kê/cho chọn repo mà
   cả tài khoản liên kết và App còn quyền đọc; repo tổ chức có thể cần phê duyệt.
2. Chọn CV revision confirmed và tối đa 3 repo; chốt commit đầu vào.
3. Worker thu thập/trích xuất trong giới hạn, hiển thị tiến trình từng repo.
   Repo lỗi không làm mất kết quả repo thành công; phần chưa đọc được đánh dấu.
4. Mỗi mục bỏ sót hiển thị thông tin tìm thấy, tham chiếu bằng chứng, phần CV
   liên quan và lý do nên làm rõ; không coi mọi phát hiện là nên thêm vào CV.
5. Xác nhận vai trò: “Tôi thực hiện”, “Tôi tham gia một phần”, “Không phải phần
   của tôi”, “Chưa chắc”; bổ sung mô tả vai trò khi cần. Lưu đây là tự khai.
6. Xem đúng các thông tin trích xuất và đoạn CV dự kiến gửi Gemini; chọn/bỏ từng
   mục. Thay dữ liệu sau duyệt thì phải duyệt lại, không tái sử dụng duyệt cũ.
7. Gemini tạo gợi ý để sao chép, có lý do và nguồn; chưa rõ đóng góp thì hỏi thêm,
   chưa tạo câu khẳng định kinh nghiệm. Không thêm số liệu/thành tích mới.
8. Người dùng chọn đưa kết quả đã duyệt vào chat; không tự nạp mọi repo vào mọi
   hội thoại. Giữ gắn phiên bản và kiểm tra quyền trước lượt sử dụng mới.

Ví dụ: tìm thấy kiểm thử API trong repo trong khi CV chưa nhắc tới. Hệ thống
hỏi người dùng viết phần nào; chỉ có dependency công cụ test chưa đủ để kết
luận đã viết test. Khi đóng góp chưa rõ, mục đó ở dạng cần làm rõ.

## 6. Bằng chứng và đối chiếu CV

| Mức bằng chứng | Ví dụ | Cách dùng |
| --- | --- | --- |
| Công nghệ xuất hiện | Redis trong cấu hình dependency | Dấu hiệu ban đầu; chưa khẳng định đã triển khai Redis |
| Có triển khai liên quan | Thao tác cache được gọi trong luồng xử lý | Hỏi về chức năng và vai trò; không suy thành thạo |
| Có đóng góp liên quan | Commit/PR gắn tài khoản chạm phần triển khai | Kết hợp xác nhận vai trò trước gợi ý diễn đạt |

Ưu tiên dependency/cấu trúc dự án, API, truy cập cơ sở dữ liệu, xác thực và kiểm
thử của JS/TS, Python, Java. Mã fork, mã mẫu, mã sinh tự động và thư viện đóng gói
cần được đánh dấu/loại khỏi bằng chứng đóng góp; không xóa dấu vết phần chưa rõ.

Không suy trình độ, số năm kinh nghiệm hoặc chất lượng đóng góp từ số commit,
số dòng mã hoặc tuổi repo. Commit/PR là bằng chứng liên quan, không tự chứng
minh toàn bộ chức năng do người đó thực hiện. Tài khoản khác, squash/merge và
đóng góp ngoài viết code là các trường hợp cần làm rõ, không tự gán tác giả.

Đối chiếu có các kết quả:

- Đã thể hiện trong CV, kể cả diễn đạt khác: tránh gợi ý trùng.
- Có trong CV nhưng mô tả chưa rõ: đề xuất làm rõ có căn cứ.
- Chưa thấy trong CV: ứng viên bổ sung, không tự khẳng định năng lực mới.
- Liên quan nhưng chưa đủ căn cứ: hỏi thêm.
- Có điểm không nhất quán: yêu cầu kiểm tra, không tự kết luận CV sai.

Kết quả lưu repo/commit/tệp/vị trí, loại bằng chứng, nội dung trích xuất, phạm
vi đã đọc, liên hệ với CV revision và nguồn xác nhận. Tham chiếu mã phục vụ UI
truy vết; không kèm snippet/diff trong payload Gemini. Phương pháp rule/AST/
chuẩn hóa và đối chiếu diễn đạt song ngữ cụ thể vẫn cần chốt và đánh giá.

## 7. Quyền riêng tư, ngắt liên kết và xóa

- Chỉ xin quyền đọc cần thiết. Kiểm tra lại trước đọc, tạo gợi ý hoặc đưa kết
  quả vào chat; quyền App không thay quyền của người dùng liên kết.
- Token lưu mã hóa backend, không trả frontend, không log hoặc gửi Gemini.
  Ngắt liên kết dừng job đang chạy và xóa thông tin xác thực lưu tại ứng dụng.
- **Ngắt liên kết:** ngừng truy cập/xử lý mới; giữ kết quả để xem lịch sử.
  Kết quả lịch sử không được tiếp tục dùng cho chat/gợi ý mới khi không còn quyền.
- **Ngắt liên kết và xóa dữ liệu GitHub:** ngoài dừng truy cập, xóa dữ liệu
  GitHub đã lưu và dọn nội dung/ngữ cảnh liên quan trong chat theo yêu cầu xóa.
- Xóa lượt đối chiếu dọn kết quả và ngữ cảnh GitHub tương ứng; job muộn không
  được ghi lại. Không chỉ bỏ nhãn nguồn nhưng giữ thông tin đó trong prompt.
- Xóa hồ sơ/tài khoản cần bao phủ kết quả, token, dữ liệu tạm và dữ liệu chat
  có nguồn GitHub qua cơ chế xóa liên quan; không ghi chéo dữ liệu owner khác.
- Mã tạm không thực thi, không giữ lâu dài; dọn khi hoàn tất/lỗi/hết hạn và sau
  crash. Nội dung repo/README/commit là dữ liệu không đáng tin, không phải lệnh.
- Payload AI theo danh sách trường cho phép và lần duyệt cụ thể. Loại token,
  email riêng, URL nội bộ, chuỗi đáng ngờ, mã/diff; không coi bộ lọc là bảo đảm
  phát hiện mọi bí mật. Thông tin đã trích xuất vẫn có thể tiết lộ dự án riêng tư.
- Người dùng phải xem/đồng ý trước gửi. Không dùng dữ liệu để huấn luyện; không
  hứa có thể xóa dữ liệu đã gửi khỏi hệ thống provider bằng thao tác xóa local.

## 8. Lỗi, retry và nhất quán

Retry hữu hạn cho lỗi tạm thời; mất quyền/repo quá lớn/ngôn ngữ chưa hỗ trợ sâu
thì yêu cầu người dùng xử lý hoặc nhận kết quả có giới hạn. Repo riêng tư không
đọc được không được suy thành repo không tồn tại hoặc không có kỹ năng.

Giữ tiến trình/kết quả từng repo, chống job/request trùng, có quyền sở hữu và
chặn tác vụ muộn sau xóa/ngắt liên kết. Worker chết phải phục hồi job và dọn mã
tạm. Không tự fallback sang repo/CV revision khác để báo thành công.

Gói duyệt phải gắn đúng dữ liệu/phiên bản; loại bỏ mục hoặc sửa xác nhận vai trò
làm thay đổi gói thì duyệt lại trước gửi Gemini. Chi tiết concurrency/lease/
idempotency và cách lưu phiên bản gói duyệt thuộc bước lập kế hoạch triển khai.

## 9. Kiểm thử và nghiệm thu

- Repo giả lập JS/TS, Python, Java: dependency/triển khai/đóng góp, fork/mẫu/
  generated/vendor, bằng chứng chưa đủ và ngôn ngữ ngoài phạm vi.
- CV: bỏ sót, diễn đạt khác, nội dung trùng, chưa rõ, mâu thuẫn; song ngữ, đúng
  revision; không thêm thành tích/số liệu/proficiency không có căn cứ.
- Payload Gemini thực tế chỉ chứa trường và dữ liệu đã duyệt; không code/diff;
  thay dữ liệu sau duyệt buộc duyệt lại. Có prompt injection và chuỗi nhạy cảm.
- Owner khác bị chặn; quyền bị thu hồi/ngắt liên kết chặn xử lý mới; lịch sử
  chỉ xem; xóa ngăn job muộn và tái sử dụng dữ liệu đã xóa trong chat.
- Giới hạn API, phân trang, mạng lỗi, timeout, worker crash, retry, job trùng và
  một repo thất bại trong lượt nhiều repo; kết quả thiếu phải ghi phạm vi.
- Người kiểm duyệt đánh giá đúng bằng chứng, đúng gán đóng góp và giữ sự thật
  của gợi ý. Bộ held-out/rubric/ngưỡng chất lượng chốt sau baseline; không tự
  duyệt nhãn hoặc coi pass schema là đúng ngữ nghĩa.
- Đo từng bước/toàn lượt với tối đa 10 người đồng thời; mục tiêu lượt nhỏ 2 phút
  không gồm chờ xác nhận. Báo thời gian, tỷ lệ thành công và phạm vi đã đọc.
- Mock kiểm tra logic. Nghiệm thu tích hợp cần repo công khai và riêng tư thử
  nghiệm được phép dùng, quyền GitHub thật và Gemini thật với dữ liệu giả lập.

Không có testcase, benchmark hoặc nghiệm thu GitHub nào đã chạy trong bước
brainstorming này. Các kết quả kiểm thử chat cũ không chứng minh tính năng mới.

## 10. Nhật ký quyết định

| Quyết định | Phương án đã cân nhắc | Lý do/ảnh hưởng |
| --- | --- | --- |
| Liên kết GitHub, chọn repo công khai/riêng tư | Chỉ URL công khai; chỉ repo công khai theo tài khoản | Đáp ứng nhu cầu dự án riêng tư; phải quản lý quyền và token |
| Bằng chứng GitHub + xác nhận vai trò | Chỉ commit/PR; chỉ tự khai | Hạn chế bỏ sót và gán nhầm đóng góp |
| Chỉ dữ liệu trích xuất đã duyệt gửi Gemini | Gửi snippet/diff; phân tích AI hoàn toàn tự quản lý | Không gửi mã riêng tư tới LLM; giảm độ sâu/bao phủ cần công bố |
| Bước đối chiếu riêng rồi đưa vào chat | Chỉ chat; gộp vào kết quả matching | Dễ xem bằng chứng và duyệt từng mục |
| Gợi ý để sao chép, không điểm mới | Điểm coverage; tính lại matching | Giữ ranh giới Matcher và kiểm soát phạm vi |
| Một CV confirmed, tối đa 3 repo/commit cố định | Quét không giới hạn hoặc tự đồng bộ liên tục | Phù hợp demo và truy vết phiên bản |
| GitHub App + worker Advisor + API | Clone repo; service GitHub riêng | Tận dụng service6, giới hạn vận hành/bản sao mã |
| Ba mức bằng chứng; JS/TS, Python, Java trước | Gán skill từ dependency; mọi ngôn ngữ ngay | Tập trung bằng chứng giải thích được, tránh khẳng định quá mức |
| Duyệt lại khi gói dữ liệu thay đổi | Dùng duyệt cũ sau sửa | Người dùng kiểm soát đúng dữ liệu gửi provider |
| Ngắt liên kết khác xóa dữ liệu | Tự xóa mọi kết quả khi ngắt; giữ cả quyền xử lý | Giữ lịch sử nhưng dừng xử lý mới; có lựa chọn xóa riêng |
| Job nền, retry theo repo, mục tiêu 2 phút cần đo | Request chat chờ xử lý; thất bại toàn lượt | Không mất kết quả đã xong, không chặn chat |

## 11. Rủi ro và việc còn mở

Rủi ro đã thảo luận: dữ liệu trích xuất vẫn nhạy cảm; bộ lọc không phát hiện
mọi bí mật; gán nhầm đóng góp ở repo nhóm/fork/mẫu; từ khóa không chứng minh
kinh nghiệm; quyền bị thu hồi giữa job; dữ liệu tạm/job/chat muộn sau xóa;
giới hạn API/bao phủ ngôn ngữ làm kết luận thiếu. Người dùng đã đồng ý các biện
pháp và giới hạn trên; chưa có bằng chứng loại bỏ các rủi ro này trong runtime.

Cần chốt trước khi code/rollout:

- Permission/token/callback/webhook thực tế của GitHub App, liên kết danh tính
  Supabase–GitHub và repo tổ chức; xác minh endpoint, quota và giới hạn hiện hành.
- Schema/API/RPC/queue, job phases, concurrency/idempotency/recovery và cách
  tích hợp tiến trình xóa/token fence hiện tại của Advisor.
- Công cụ trích xuất cục bộ, nhận diện dependency/call/test/contribution,
  chuẩn hóa skill và đối chiếu CV; chất lượng/giới hạn của từng ngôn ngữ.
- Số tệp/bytes/commit/PR, loại file bỏ qua, thời hạn mã tạm/kết quả, ngân sách
  API/LLM và tiêu chí lượt nhỏ cho mục tiêu 2 phút.
- Danh sách trường gửi AI, cơ chế preview/duyệt lại, tên/path repo riêng tư có
  được gửi hay không; chính sách dữ liệu provider và phân quyền xem bằng chứng.
- Cách xóa phần chat dẫn xuất từ GitHub mà không còn tái sử dụng nội dung đó;
  phạm vi dữ liệu ngoài ứng dụng không thể tự thu hồi.
- Bộ dữ liệu được phép dùng, người duyệt, rubric/ngưỡng chất lượng và benchmark.

Trước triển khai cần rà soát độc lập thiết kế quyền truy cập/mã riêng tư và nhật
ký quyết định theo yêu cầu review của skill brainstorming cho thiết kế rủi ro
cao. Chưa thực hiện review đó trong nhiệm vụ lưu tài liệu này.

Tham chiếu: [thiết kế Advisor bản đầu](advisor-chatbot-design.md),
[thiết kế tổng thể](cv-jd-agent-design.md).

## 12. Review triển khai — APPROVED 2026-10-17

Skeptic, Constraint Guardian và User Advocate đã review tuần tự; Arbiter chấp thuận.
Tất cả phản biện được nhận: token user-to-server giao quyền App ∩ user, immutable
GitHub ID, owner-bound state/PKCE một lần; snapshot JSON/hash chính xác bất biến;
chỉ enum và đoạn CV được chọn ra Gemini, không repo/path/title/code/diff/notes.
SQL khóa account, generation connection/job, lease và consent chặn kết quả muộn.
`begin_send` là điểm cấp phép nguyên tử; không thu hồi request đã gửi provider.
Xóa job xóa toàn bộ chat dẫn xuất, UI báo số chat; disconnect giữ lịch sử chỉ xem.
Token Fernet tối đa8h, không lưu refresh; mã chỉ RAM, không thực thi. Worker1,
120 API calls/job,110s thu thập gồm retry,150s lease,20s Gemini sau duyệt.
Tối đa3repo,120candidate/50read/128KBfile/2MBrepo/20commits/10PR mỗi repo.
Preview dễ đọc + JSON chính xác, bỏ chọn CV, vai trò unsure/notmine chặn rewrite;
phân biệt lỗi cấu hình/quyền/quota/partial. Mục tiêu2phút không gồm chờ duyệt.
Người dùng chưa có App: chuẩn bị code/hướng dẫn, chưa kiểm chứng liên kết thật.
Các quyết định thay thế lựa chọn còn mở tương ứng ở mục11; không có phản biện tồn.

## Hiệu năng collection — 2026-10-21

Worker tải chi tiết commit, PR/compare/files và blob song song có giới hạn 6 request; mỗi request vẫn tính vào ngân sách GitHub tổng được đồng bộ bằng lock. Collection giả lập 20 ms upstream latency trên 94 request và 50 tệp hoàn tất trong 448 ms trên máy phát triển. Đây là benchmark harness giả lập, chưa đại diện latency GitHub thật hoặc p95 production.

## Saved-run deletion and evidence review — 2026-10-21

History in both GitHub & CV and Create CV & PDF supports selecting multiple runs or deleting all saved runs without disconnecting GitHub. The owner-scoped Advisor bulk-delete RPC validates every selected ID before one transaction and existing source/chat triggers purge dependent data; Builder cache is invalidated on success. Evidence is grouped by repository and commit with a single repository label/SHA, concise finding rows and semantic coverage colors.
