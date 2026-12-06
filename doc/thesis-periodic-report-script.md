# Kịch bản báo cáo khóa luận định kỳ: AI CV Career Advisor

Ngày soạn: 07/10/2026. Thời lượng trình bày chính: khoảng 15 phút, chưa gồm hỏi đáp và demo.

Tài liệu mô tả kiến trúc đã chọn, đối chiếu code và tài liệu tại thời điểm soạn. Không phải biên bản nghiệm thu. Các con số kiểm thử dẫn lại từ repository, không được chạy lại trong nhiệm vụ soạn báo cáo này.

## 1. Thông điệp cần để thầy nhớ

> Hệ thống giúp sinh viên hiểu CV của mình đang đáp ứng yêu cầu nào, phần nào chưa có đủ bằng chứng và nên chỉnh sửa ra sao. Em chia hệ thống theo công việc: quản lý tài khoản, điều phối, đọc tài liệu, đánh giá mức phù hợp và tư vấn. Công việc đọc và phân tích CV chạy nền; người dùng theo dõi tiến trình và kiểm soát nội dung sửa. Trước mắt em hoàn thiện một luồng chạy thật, sau đó dùng baseline để đánh giá phần mô hình.

Ba câu cần nói rõ:

1. **Đọc được CV chưa đồng nghĩa đánh giá được CV.** Parser tạo dữ liệu; Matcher mới thực hiện so khớp.
2. **Có code chưa đồng nghĩa đã chạy trọn luồng.** Báo cáo riêng phần đã triển khai và phần đã kiểm chứng.
3. **Điểm phù hợp không phải xác suất được tuyển.** Điểm dựa trên tiêu chí và bằng chứng hệ thống sử dụng.

## 2. Phạm vi và giả định đã thống nhất

- Đối tượng: sinh viên IT và người mới tốt nghiệp ứng tuyển intern/fresher.
- Chỉ CV: đối chiếu vị trí mục tiêu đã xác nhận với danh mục nghề/kỹ năng và JD mẫu đã kiểm duyệt.
- CV + JD: JD người dùng cung cấp là nguồn yêu cầu chính. JD là bản mô tả công việc.
- Hỗ trợ hướng thiết kế Việt/Anh và đối chiếu khác ngôn ngữ; cần kiểm chứng chất lượng.
- Người dùng kiểm tra dữ liệu trích xuất và duyệt đề xuất trước khi áp dụng. Không tự tạo kinh nghiệm hoặc thành tích.
- PDF/DOCX tối đa 10 MB/tệp. Bản đầu chưa OCR, tức chưa đọc CV chỉ chứa ảnh bằng nhận dạng ký tự.
- Nhóm nhỏ, khoảng 2–3 tháng, ưu tiên tài nguyên miễn phí; chưa có GPU riêng và bộ dữ liệu huấn luyện hoàn chỉnh.
- Mục tiêu demo tối đa 10 phiên đồng thời, xử lý dưới 60 giây/lượt; cần đo và xác định điều kiện đo. Thời gian người dùng duyệt không tính vào xử lý máy.
- CV lưu riêng tư, cho phép xóa; chỉ dùng huấn luyện khi có đồng ý riêng và ẩn danh. Không dùng CV thật trong slide hoặc Git.
- Nhóm tự vận hành, chưa cam kết 24/7. Lỗi phải được báo rõ, thử lại có giới hạn và giữ kết quả phù hợp từng bước.

## 3. Cách trình bày và phân bổ thời gian

| Slide | Nội dung                          | Thời gian | Hình nên dùng                           |
| ----- | --------------------------------- | --------- | --------------------------------------- |
| 1     | Bài toán và ví dụ sinh viên       | 1 phút    | CV giả lập và yêu cầu vị trí            |
| 2     | Tổng quan hệ thống                | 2 phút    | C2, lần lượt tô sáng từng nhóm          |
| 3     | Vì sao chọn kiến trúc này         | 2 phút    | Bảng nhu cầu → quyết định → đánh đổi    |
| 4     | Luồng hiện tại từ upload đến JSON | 2 phút    | Sơ đồ tuần tự rút gọn                   |
| 5     | Bên trong Document Parser         | 2 phút    | C3 Parser, đánh số 1–5                  |
| 6     | Bên trong Workflow và xử lý lỗi   | 2 phút    | C3 Workflow + một tình huống timeout    |
| 7     | Matcher, Advisor và tiến độ       | 2 phút    | Bảng hiện trạng và ví dụ đầu ra dự kiến |
| 8     | Hướng triển khai và đánh giá      | 2 phút    | Các mốc có tiêu chí nghiệm thu          |

Không đọc toàn bộ chữ trong hình. Với mỗi khối, nói đúng ba ý: nhận gì, làm gì, trả gì. Chỉ giải thích thuật ngữ khi nó xuất hiện trong hành trình của ví dụ.

## 4. Lời nói theo từng slide

### Slide 1 — Xuất phát từ bài toán

**Trên slide:** “CV có gì? Vị trí cần gì? Cần bổ sung bằng chứng và chỉnh sửa ở đâu?”

**Lời nói:**

> Thưa thầy, đề tài của em hướng đến sinh viên IT đang chuẩn bị ứng tuyển. Vấn đề không chỉ là viết CV đẹp, mà là biết nội dung hiện có phù hợp với vị trí nào, có đủ bằng chứng cho yêu cầu tuyển dụng chưa và nên sửa phần nào.
>
> Em lấy ví dụ một sinh viên có CV ghi React, JavaScript và một dự án quản lý công việc. Bạn ấy muốn ứng tuyển Frontend Intern. Nếu có mô tả công việc, hệ thống đối chiếu trực tiếp với mô tả đó. Nếu chưa có, hệ thống đối chiếu với nguồn tham chiếu cho vị trí mà bạn ấy đã xác nhận.
>
> Đầu ra mong muốn là từng nhận xét có lý do và dẫn chứng, thay vì chỉ một con số. Ví dụ, CV đã đề cập React nhưng chưa mô tả rõ cách dùng trong dự án; hệ thống hỏi bổ sung thông tin trước khi đề xuất viết lại. Người dùng là người quyết định có áp dụng hay không.

**Chuyển slide:** “Để tạo được đầu ra đó, hệ thống cần thực hiện nhiều công việc khác nhau. Đây là cách em chia trách nhiệm.”

### Slide 2 — Giải thích C2 bằng một hành trình

**Thao tác trên hình:** chỉ từ User → Web → Gateway; sau đó User Service; cuối cùng Workflow → Parser → Matcher, rồi Advisor. Giải thích hạ tầng sau khi đã hiểu các công việc.

**Lời nói:**

> Người dùng thao tác trên web. Sơ đồ có cả mobile như một hướng mở rộng, nhưng phiên bản đang triển khai tập trung vào web React.
>
> API Gateway là cửa tiếp nhận yêu cầu của ứng dụng. Nó kiểm tra token đăng nhập ở những đường dẫn được bảo vệ và chuyển yêu cầu tới đúng service. Quyền sở hữu CV còn được kiểm tra tại service xử lý, vì xác thực danh tính chưa đủ để cho phép đọc mọi tài liệu.
>
> User Service phối hợp với Supabase Auth để đăng ký, đăng nhập và quản lý phiên; lưu hồ sơ và lựa chọn đồng ý sử dụng dữ liệu cho huấn luyện.
>
> Workflow Orchestrator là bộ phận điều phối. Nó biết hồ sơ đang được đọc hay đang được so khớp, bước nào thành công và bước nào cần thử lại. Nó không trực tiếp đọc PDF hoặc chấm điểm CV.
>
> Document Parser đọc tài liệu và biến nội dung thành dữ liệu có cấu trúc. Matcher dùng dữ liệu đó để so sánh với yêu cầu vị trí, tìm phần đáp ứng và phần còn thiếu bằng chứng. Advisor dùng kết quả đã có để giải thích, hỏi bổ sung và đề xuất sửa.
>
> Về lưu trữ, S3 giữ tệp CV gốc. PostgreSQL trên Supabase giữ metadata, dữ liệu trích xuất và trạng thái. RabbitMQ chuyển yêu cầu và kết quả giữa các service xử lý nền. AI bên ngoài hỗ trợ trích xuất và sinh nội dung; trách nhiệm kiểm tra kết quả vẫn thuộc ứng dụng.

**Câu chốt:** “Mỗi service phụ trách một công việc; Workflow giữ thứ tự giữa các công việc đó.”

### Slide 3 — Vì sao chia service và dùng hàng đợi?

**Lời nói:**

> Lý do đầu tiên là các công việc có thời gian xử lý khác nhau. Đăng nhập và lấy trạng thái cần phản hồi sớm, còn đọc CV phải tải tệp, xử lý PDF và chờ AI. Vì vậy em đưa tác vụ dài sang worker chạy nền; request tạo tác vụ có thể trả về mã để người dùng theo dõi.
>
> Lý do thứ hai là các phần có cách phát triển khác nhau. Gateway và User Service dùng Node.js; Workflow hiện dùng Java/Spring Boot; Parser và Matcher dùng Python để tận dụng thư viện xử lý tài liệu và mô hình. Ranh giới trách nhiệm giúp thay một mô hình mà ít ảnh hưởng tới đăng nhập hoặc giao diện.
>
> Em chọn kiến trúc service-based, dùng chung nền tảng dữ liệu cho quy mô đồ án và quy định mỗi bảng có một chủ sở hữu ghi. Em chưa tách mỗi service thành một database riêng vì sẽ tăng việc đồng bộ, triển khai và quản trị.
>
> Đánh đổi là hệ thống có nhiều tiến trình và khó theo dõi lỗi hơn một ứng dụng gộp. Em phải thống nhất API, sự kiện, mã tác vụ và cơ chế thử lại. Với quy mô nhỏ, một monolith có worker cũng là phương án hợp lý. Em giữ cách chia hiện tại vì repository đã tổ chức theo service, công việc có ranh giới rõ và cần kiểm thử riêng từng phần. Em sẽ đánh giá bằng khả năng chạy trọn luồng, không xem số lượng service là thành tích.

**Nếu thầy hỏi riêng về RabbitMQ:**

> RabbitMQ là hàng đợi chuyển công việc. Workflow gửi lệnh đọc CV rồi tiếp tục phục vụ yêu cầu khác; Parser xử lý và gửi lại kết quả. Hàng đợi không làm AI chạy nhanh hơn, nhưng giúp tách thời gian xử lý khỏi request và quản lý công việc chờ. Đổi lại cần vận hành broker và xử lý message trùng, lỗi, timeout.

### Slide 4 — Luồng hiện tại từ upload đến JSON

**Lời nói:**

> Em xin phân biệt luồng đã có implementation với luồng sản phẩm đầy đủ. Giao diện thật hiện hướng đến đăng nhập, tải CV và xem dữ liệu JSON được trích xuất. JSON là cách lưu thông tin theo trường, ví dụ tên, học vấn, kỹ năng và dự án.
>
> Đầu tiên, người dùng đăng nhập qua Gateway và User Service. Khi chọn PDF hoặc DOCX, Gateway chuyển tệp tới Parser. Parser kiểm tra tệp, lưu vào S3 riêng tư và đăng ký metadata trong database; sau đó trả mã CV.
>
> Giao diện dùng mã CV để tạo tác vụ tại Workflow. Workflow lưu trạng thái và lệnh cần gửi; bộ phát chuyển lệnh qua RabbitMQ. Parser nhận lệnh, ghi nhận công việc bền vững rồi đưa sang Celery worker. Celery là công cụ chạy tác vụ nền của Parser, khác với Workflow điều phối toàn bộ nghiệp vụ.
>
> Worker tải đúng tệp, trích xuất và chuẩn hóa dữ liệu, lưu kết quả rồi gửi sự kiện hoàn tất. Workflow nhận sự kiện và chuyển bước. Giao diện định kỳ hỏi API Parser để hiển thị dữ liệu thật của tác vụ tương ứng.
>
> Luồng giao diện hiện chưa tích hợp kết quả matching và tư vấn thật. Khi Parser hoàn tất, Workflow có thể chuyển sang chờ matching, vì vậy JSON đã xuất hiện chưa có nghĩa toàn bộ phiên phân tích đã hoàn thành. Em còn phải nghiệm thu luồng này trên trình duyệt với các dịch vụ cloud thực tế.

**Sơ đồ rút gọn cho slide:**

```mermaid
sequenceDiagram
    actor U as Sinh viên
    participant W as Web
    participant G as Gateway
    participant P as Parser API
    participant S as S3 và metadata
    participant O as Workflow
    participant Q as RabbitMQ
    participant K as Parser worker
    participant L as Gemini
    U->>W: Đăng nhập và chọn CV
    Note over W,G: Đăng nhập qua User Service và Supabase Auth
    W->>G: Upload tệp cùng token
    G->>P: Chuyển yêu cầu
    P->>S: Lưu tệp riêng tư và đăng ký metadata
    P-->>W: Mã CV, qua Gateway
    W->>G: Tạo tác vụ với mã CV
    G->>O: Kiểm tra và tạo workflow
    O-->>W: Mã tác vụ, qua Gateway
    O->>Q: cv.parse.requested qua outbox
    Q->>P: Giao yêu cầu parse
    P->>K: Ghi job rồi dispatch qua Celery
    K->>S: Đọc tệp đã đăng ký
    K->>L: Yêu cầu trích xuất
    L-->>K: Dữ liệu có cấu trúc
    Note over K,Q: Lưu kết quả và outbox trước khi phát event
    K->>Q: cv.parsed hoặc cv.parse.failed qua relay
    Q->>O: Cập nhật workflow
    loop Theo dõi kết quả
        W->>G: Hỏi trạng thái và dữ liệu tài liệu
        G->>P: Truy vấn theo CV và tác vụ
        P-->>W: Trạng thái hoặc JSON, qua Gateway
    end
```

Sơ đồ lược bỏ database riêng của từng thao tác và chi tiết ACK để dễ trình bày. Worker hoàn tất không trực tiếp tự cập nhật trạng thái workflow.

### Slide 5 — C3 Document Parser: năm công việc nối tiếp

**Lời nói:**

> Phóng to Parser, em tổ chức theo pipeline, nghĩa là đầu ra của bước trước trở thành đầu vào của bước sau. Năm khối trong sơ đồ là năm trách nhiệm logic, không phải năm service cần triển khai riêng.
>
> Một, Task Coordinator nhận yêu cầu từ RabbitMQ, kiểm tra mã tác vụ, quyền sở hữu và lần thử; ghi job để có thể phục hồi khi tiến trình dừng. Hai, File Handler tải tệp đã đăng ký từ S3, kiểm tra kích thước và định dạng thật, không chỉ tin phần đuôi tên tệp.
>
> Ba, Text and Data Extractor lấy chữ từ PDF hoặc DOCX, giữ thông tin vị trí nguồn khi có thể, rồi dùng LLM để tổ chức thành các trường dữ liệu. PDF chỉ chứa ảnh nằm ngoài phạm vi OCR hiện tại; phải báo không đọc được thay vì tạo nội dung đoán.
>
> Bốn, Data Normalizer chuẩn hóa cách biểu diễn. Ví dụ ReactJS và React có thể được ánh xạ về tên chuẩn theo danh mục. Kỹ năng chưa có trong danh mục vẫn được giữ để không làm mất thông tin.
>
> Năm, Result Publisher lưu kết quả và bản ghi sự kiện cần gửi trong cùng giao dịch database. Một bộ phát gửi sự kiện qua RabbitMQ về Workflow. Nếu có lỗi, trả mã lỗi có ý nghĩa để quyết định thử lại hay yêu cầu người dùng đổi tệp.
>
> Cách chia này giúp em kiểm tra từng bước riêng và thay phần gọi AI mà không phải sửa toàn bộ pipeline. Tuy nhiên vẫn cần kiểm thử cả chuỗi, vì từng bước đúng chưa bảo đảm dữ liệu nối giữa chúng đúng.

**Ví dụ trên slide:** `CV ghi “ReactJS” → đọc ra “ReactJS” → chuẩn hóa thành “React”, giữ đoạn nguồn`. Đây là ví dụ minh họa, không phải kết quả đo chất lượng trích xuất.

### Slide 6 — C3 Workflow: quản lý tiến trình và lỗi

**Lời nói:**

> Workflow giống người theo dõi tiến độ của một hồ sơ. Workflow API nhận yêu cầu và tạo mã tác vụ. State Machine Engine kiểm tra đang ở bước nào và được phép chuyển sang bước nào. Task Dispatcher gửi lệnh qua RabbitMQ. Event Listener nhận kết quả. Repository giữ trạng thái và lịch sử; Retry Handler xử lý thử lại có giới hạn.
>
> Ví dụ, đang đọc CV thì AI timeout. Parser báo thất bại với lý do; hệ thống xử lý lỗi tạm thời theo chính sách retry. Nếu tệp sai định dạng, thử lại cùng tệp không giải quyết được, nên cần báo người dùng sửa đầu vào. Không được để hồ sơ chạy mãi mà không có trạng thái cuối.
>
> Một tình huống khác là service dừng sau khi lưu trạng thái nhưng trước khi gửi lệnh. Em dùng outbox: lưu trạng thái và lệnh cần gửi cùng giao dịch, rồi bộ phát gửi lệnh chưa hoàn tất khi hoạt động trở lại. Nếu broker đã nhận mà bộ phát chưa kịp đánh dấu, message có thể được gửi lại. Vì vậy phải nhận diện tác vụ và lần thử để hạn chế xử lý hoặc chuyển trạng thái trùng.
>
> RabbitMQ vận chuyển message; Workflow quyết định nghiệp vụ. Việc broker đã nhận message không có nghĩa CV đã phân tích xong. Kết quả cũ đến muộn cũng phải được kiểm tra trước khi dùng cho lần thử mới.

**Trạng thái hiện tại:**

```text
PENDING → PARSING → MATCHING → ANALYZING_GAP → COMPLETED
                      ↘ lỗi: xử lý RETRYING/FAILED theo chính sách
```

Matcher hiện có thể trả kết quả match và gap cùng lượt; trạng thái ANALYZING_GAP không nhất thiết quan sát được qua polling. Đây là mô tả tiến trình, không hàm ý luôn có hai worker tách biệt.

**Luồng sản phẩm đích, còn phải triển khai đồng bộ:**

```text
Đọc CV/JD → Chờ người dùng xác nhận nội dung và mục tiêu
          → So khớp đúng phiên bản → Tạo đề xuất
          → Người dùng duyệt → Lưu phiên bản → Xuất PDF
```

Tên state/event mới cần chốt trong hợp đồng; sơ đồ trên không phải tên enum đã có trong code.

### Slide 7 — Matcher, Advisor và tiến độ thật

**Lời nói:**

> Matcher trả lời câu hỏi CV đang đáp ứng tiêu chí nào. Code hiện tại tạo hồ sơ ứng viên, lấy yêu cầu kỹ năng từ danh mục nghề, chuẩn hóa tên và tìm khớp chính xác trước. Với phần chưa khớp, mô hình ngôn ngữ so sánh mức gần nghĩa; quy tắc kết hợp các thành phần thành điểm và xác định gap.
>
> Ví dụ ReactJS và React nên được xử lý qua chuẩn hóa. Nhưng React và kỹ năng phát triển giao diện chỉ có liên quan ngữ nghĩa; điều đó chưa chứng minh ứng viên đáp ứng toàn bộ yêu cầu. Mô hình gần nghĩa không được tự suy ra cấp độ thành thạo. Các ngưỡng và trọng số phải được đánh giá bằng dữ liệu có nhãn.
>
> Code hiện dùng sentence-transformers để tạo embedding và so sánh trong bộ nhớ, không lưu vào Vector DB. Phạm vi hiện tại chủ yếu ở mức kỹ năng và nghề. Phần đối chiếu từng yêu cầu JD với đoạn bằng chứng CV và đúng phiên bản đầu vào còn phải hoàn thiện.
>
> Advisor là bước diễn giải và đề xuất. Nó dùng kết quả Parser và Matcher để giải thích, hỏi thông tin còn thiếu và tạo đề xuất có dẫn chứng. Nó không tự thay kết quả matching. Hiện service này có tài liệu thiết kế, chưa có implementation được xác nhận trong lần rà soát.
>
> Vì vậy mốc hiện tại em báo cáo là đã có các thành phần cho đăng nhập, upload, điều phối và trích xuất; Matcher có code nhưng chưa tích hợp vào giao diện thật; tư vấn, duyệt sửa và xuất CV là các mốc tiếp theo. Em chưa tuyên bố hệ thống hoàn thiện chỉ từ số lượng test hoặc trạng thái health.

**Đầu ra đích minh họa, chưa phải đầu ra đã nghiệm thu:**

| Yêu cầu            | Bằng chứng CV giả lập           | Nhận xét dự kiến                                                  |
| ------------------ | ------------------------------- | ----------------------------------------------------------------- |
| React              | Tên kỹ năng và dự án dùng React | Có thông tin liên quan; cần kiểm tra mức đáp ứng yêu cầu cụ thể   |
| Làm việc với API   | “Xây dựng giao diện”            | Chưa đủ bằng chứng; hỏi có gọi API và xử lý lỗi không             |
| Kiểm thử giao diện | Không thấy đoạn đề cập          | Chưa thấy bằng chứng trong CV; không kết luận ứng viên không biết |

### Slide 8 — Triển khai tiếp theo và chứng minh hiệu quả

**Lời nói:**

> Em triển khai theo các mốc có đầu ra quan sát được. Mốc đầu tiên là nghiệm thu luồng đăng nhập, upload và trích xuất với CV giả lập trên môi trường thật. Em kiểm tra cả thành công, tệp lỗi, timeout, message trùng và restart, để chứng minh kết quả và trạng thái nhất quán.
>
> Tiếp theo, em nối Matcher vào luồng thật và hiển thị tiêu chí so khớp. Song song về thiết kế dữ liệu, em chốt phiên bản CV/JD và bước xác nhận để không phân tích một bản rồi hiển thị kết quả cho bản khác. Với chế độ chỉ CV, người dùng phải xác nhận vị trí; với CV và JD, phải dùng đúng JD đã xác nhận.
>
> Khi baseline đã chạy, em triển khai Advisor tạo đề xuất kèm lý do, dẫn chứng và câu hỏi bổ sung. Người dùng duyệt từng đề xuất; hệ thống giữ bản gốc, lưu bản mới và xuất một mẫu PDF. Em không bắt đầu bằng việc tự động viết lại toàn bộ CV.
>
> Về nghiên cứu, em xây bộ dữ liệu có nhãn, tách train, validation và test theo hồ sơ và nhóm JD trước khi tạo bản dịch hoặc biến thể. Em so sánh baseline với mô hình tinh chỉnh trên cùng tập test. Matcher đánh giá khả năng phân loại và chỉ đúng dẫn chứng; phần chỉnh sửa đánh giá giữ sự thật, phù hợp mục tiêu và rõ ràng.
>
> Cuối cùng em đo độ trễ từng bước, tải demo và lỗi toàn luồng. Nếu tài nguyên hoặc dữ liệu chưa đủ, em ưu tiên hoàn thiện và đánh giá luồng cốt lõi trước khi mở rộng. Nội dung em xin thầy góp ý là phạm vi vị trí IT và cách đánh giá mô hình có phù hợp yêu cầu khóa luận không.

## 5. Bảng giải thích từng service để dùng khi hỏi đáp

| Thành phần                           | Nhận                                       | Xử lý                                                        | Trả hoặc lưu                                    | Hiện trạng theo repository                                                         |
| ------------------------------------ | ------------------------------------------ | ------------------------------------------------------------ | ----------------------------------------------- | ---------------------------------------------------------------------------------- |
| Web React                            | Thao tác người dùng, tệp và token          | Gửi yêu cầu, hiển thị trạng thái/JSON                        | Màn hình kết quả                                | Có UI auth và upload/JSON; phần demo công khai phải có nhãn mẫu                    |
| 1. API Gateway — Node.js             | HTTP từ web                                | Allowlist, JWT/JWKS, proxy auth/upload/workflow/document     | Phản hồi service qua cùng cửa vào               | Có code; chưa có relay chat/WebSocket được xác nhận                                |
| 2. Workflow — Java/Spring Boot       | Yêu cầu tạo tác vụ, event kết quả          | Quyền CV, chuyển trạng thái, outbox, retry/recovery          | taskId, trạng thái, history, command            | Có code; cần chứng minh toàn luồng với worker thật                                 |
| 3. User — Node.js/Supabase           | Đăng ký/login/OTP/recovery/profile/consent | Phối hợp Auth, session cookie, quyền hồ sơ                   | Token, phiên, profile, consent                  | Có code và tích hợp frontend; email/xác minh do Supabase Auth phụ trách            |
| 4. Parser — Python/FastAPI/Celery    | Upload và cv.parse.requested               | S3, validate, extraction, normalization, job/revision/outbox | Metadata, JSON, cv.parsed/cv.parse.failed       | Có code; CV/JD đích và xác nhận xuyên service chưa hoàn chỉnh                      |
| 5. Matcher — Python/FastAPI          | match.requested, hồ sơ và danh mục nghề    | Exact/semantic match, rule scoring, gap                      | Recommendation/gap, career.matched/match.failed | Có code; chưa tích hợp giao diện thật; runtime dùng SQLAlchemy và cần DATABASE_URL |
| 6. Advisor — thiết kế Python/FastAPI | Câu hỏi, ngữ cảnh và kết quả phân tích     | Context → prompt → LLM → kiểm tra → lưu                      | Chat; đích mở rộng gồm đề xuất và phiên bản CV  | Có hợp đồng/thiết kế; chưa xác nhận implementation                                 |

Không nói mọi service đã dùng cùng adapter dữ liệu: User dùng Supabase Auth/API, Workflow và Parser dùng Supabase Data API/RPC; Matcher hiện còn SQLAlchemy. Cùng PostgreSQL không có nghĩa cùng cách kết nối.

## 6. Giải thích các lựa chọn kiến trúc và đánh đổi

| Nhu cầu                                            | Lựa chọn                                        | Vì sao phù hợp                                            | Chi phí hoặc giới hạn                                                             |
| -------------------------------------------------- | ----------------------------------------------- | --------------------------------------------------------- | --------------------------------------------------------------------------------- |
| Đăng nhập và xem trạng thái trong khi AI đang chạy | Worker và giao tiếp bất đồng bộ                 | Request không cần giữ mở tới khi parse xong               | Cần quản lý trạng thái, polling và lỗi; không tự giảm thời gian AI                |
| Phân tích gồm nhiều bước có phụ thuộc              | Workflow/state machine                          | Có một nơi quyết định bước tiếp theo và retry             | Thêm service điều phối; phải tránh hai nơi cùng quyết định chuyển bước            |
| Chuyển lệnh và nhận kết quả xử lý nền              | RabbitMQ                                        | Hợp với luồng công việc cần routing và xác nhận giao nhận | Cần vận hành broker; không đảm bảo xử lý đúng một lần bằng cấu hình đơn lẻ        |
| Chuỗi đọc tài liệu biến đổi dữ liệu tuần tự        | Pipeline Parser                                 | Từng bước kiểm thử và thay thế riêng                      | Lỗi giữa chuỗi cần mã lỗi và lưu kết quả nhất quán                                |
| Nhóm nhỏ và nền tảng hiện có                       | Service-based với PostgreSQL chung              | Giữ ranh giới nghiệp vụ và giảm quản trị nhiều DB         | Owner chủ yếu do thiết kế/quyền thực thi; bảng dùng chung vẫn có nguy cơ coupling |
| Tệp lớn khác dữ liệu truy vấn                      | S3 cho tệp, DB cho metadata/JSON                | Tách nội dung nhị phân khỏi dữ liệu cấu trúc              | Upload S3 và ghi DB không cùng transaction; phải xử lý tệp mồ côi                 |
| Quản lý tài khoản trên nền tảng sẵn có             | Supabase Auth                                   | Tận dụng xác thực, session và JWKS                        | Còn phải cấu hình email, RLS, cookie/CSRF và quyền tài liệu đúng                  |
| Cần chỉ ra lý do so khớp                           | Chuẩn hóa + semantic match + quy tắc            | Có thể phân biệt khớp tên, gần nghĩa và gap               | Ngưỡng/trọng số cần đánh giá; gần nghĩa không chứng minh năng lực                 |
| AI có thể trích xuất/sinh sai                      | Schema, dẫn chứng, kiểm tra và người dùng duyệt | Có điểm kiểm soát trước khi dữ liệu/sửa đổi được dùng     | Tăng số bước; không bảo đảm loại bỏ mọi nội dung sai                              |

### Ba phương án để trả lời “sao không làm đơn giản hơn?”

1. **Giữ service-based hiện tại — phương án tiếp tục triển khai:** tận dụng code và ranh giới đã chọn; thu hẹp phạm vi, tích hợp từng mốc và kiểm chứng.
2. **Monolith có worker:** ít tiến trình hơn, phù hợp nhóm nhỏ; vẫn tách module và chạy nền được. Nếu xây mới từ đầu, đây là lựa chọn cần cân nhắc nghiêm túc. Chuyển sang lúc này phát sinh việc gộp code và thay hợp đồng.
3. **Microservices với database riêng từng service:** cô lập dữ liệu mạnh hơn nhưng tăng đồng bộ, triển khai và giao dịch phân tán; chưa cần cho demo hiện tại.

Quyết định báo cáo là giải thích kiến trúc đã chọn, không tuyên bố nó tối ưu cho mọi quy mô. Chưa thực hiện thay đổi kiến trúc trong nhiệm vụ này.

## 7. Cách sửa cách trình bày ba sơ đồ đang có

Đây là hướng dẫn cập nhật hình; ba ảnh người dùng gửi chưa được chỉnh sửa trong nhiệm vụ này.

### C2

- Bổ sung RabbitMQ, S3/Object Storage và Supabase Auth. Đây là các thành phần thực sự có trong luồng hiện tại.
- Gateway có nhánh upload tới Parser; Workflow phát command và nhận result qua RabbitMQ.
- Nếu giữ mũi tên Workflow → Parser/Matcher, ghi rõ đó là quan hệ nghiệp vụ; ở hình luồng kỹ thuật phải đi qua broker.
- Ghi “Web: triển khai; Mobile: mở rộng dự kiến”. Admin là vai trò quản trị; không mặc định đã có giao diện admin hoàn chỉnh.
- PostgreSQL ghi “Supabase PostgreSQL, dữ liệu phân owner”. Không vẽ mỗi service được tùy ý ghi mọi bảng.
- Email đăng ký/xác minh đi qua Supabase Auth. Các đường gửi email của Parser/Workflow trong hình không phải bằng chứng runtime email đã hoạt động.
- AI/Gemini hỗ trợ Parser hiện tại; AI phục vụ Advisor là phần thiết kế. Không gom hai trạng thái thành “đã tích hợp”.

### C3 Parser

- Đánh số năm trách nhiệm theo thứ tự và giữ nhãn ngắn; chi tiết retry/outbox đặt ở hình phụ khi hỏi đáp.
- Thể hiện Result Publisher → RabbitMQ → Workflow, không để người nghe hiểu là gọi trực tiếp về Workflow.
- Phân biệt Request Consumer/Coordinator với Celery worker: nhận lệnh, lưu job, dispatch, xử lý nền.
- Mũi tên S3 trong parse là đọc tệp đã đăng ký. Upload là luồng riêng qua Parser API.
- Nếu ghi hash/cache, ghi rõ cache theo owner/version là hướng cần hoàn thiện; hash cache cũ không scope đã bị tắt. Hash không chứng minh cache hiện tại đã hoàn chỉnh.
- Giữ “lỗi đầu vào” và “lỗi tạm thời” riêng để giải thích lỗi nào được retry.

### C3 Workflow

- Giữ State Machine ở trung tâm; Listener nhận kết quả qua RabbitMQ, không chấm lại nội dung.
- Ghi repository là nguồn trạng thái bền vững; nên bổ sung outbox giữa lưu lệnh và phát message.
- Retry hữu hạn; compensation/bù trừ là khả năng thiết kế cần xác minh, không khẳng định đã rollback được tất cả service và S3.
- Runtime đang dùng DIRECT exchange `document_parsing` cho parse và `career_matching` cho matching. Một RabbitMQ broker có thể có nhiều exchange.
- ADR cũ nói một TOPIC exchange `workflow-exchange`; khi trình bày runtime dùng cấu hình mới, không đọc ADR cũ thành topology hiện tại.

Nên có hai hình riêng: “luồng hiện tại: tới JSON” và “luồng đích: xác nhận → match → đề xuất → duyệt → xuất”. Dùng chữ Đã triển khai/Cần nghiệm thu/Dự kiến bên cạnh màu để người đọc vẫn phân biệt khi in đen trắng.

## 8. Tiến độ và bằng chứng được phép báo cáo

| Mức bằng chứng                        | Có thể kết luận                                        | Chưa thể kết luận                                   |
| ------------------------------------- | ------------------------------------------------------ | --------------------------------------------------- |
| Có source code và hợp đồng            | Chức năng đã được viết hoặc thiết kế                   | Môi trường thật hoạt động đúng                      |
| Unit test với mock                    | Các trường hợp được kiểm tra đạt trong môi trường test | S3, LLM, email hoặc broker thật đã chạy xuyên suốt  |
| Health/readiness và probe cloud       | Phụ thuộc được probe phản hồi tại thời điểm kiểm tra   | Một CV đã đi hết quy trình và UI hiển thị đúng      |
| Browser test với API mock             | Giao diện xử lý các phản hồi giả lập đúng trong test   | Đã nghiệm thu cloud E2E                             |
| E2E với hồ sơ giả lập và dịch vụ thật | Luồng cụ thể hoạt động trong điều kiện đã ghi nhận     | Đạt mọi tải, mọi ngôn ngữ và mọi tình huống restart |

`LOCAL_DEMO_README.md` ghi nhận Parser 78 PASS, Workflow 29 PASS/3 SKIPPED, User 23 PASS, Gateway 4 PASS, frontend 12 unit tests PASS và build/typecheck PASS. Hai browser tests dùng API mock. Tài liệu cũng ghi worker queue mới còn BLOCKED tại lần probe và chưa nghiệm thu browser với cloud thật. Đây là kết quả được dẫn lại; cần kiểm tra lại trước buổi demo.

Tài liệu cập nhật theo nhiều mốc có thể chứa trạng thái cũ. Ưu tiên code, ghi chú cập nhật mới và runbook; không lấy một mục cũ “chưa triển khai” để bỏ qua implementation mới, hoặc lấy “ready” làm bảo đảm môi trường vẫn đang chạy.

## 9. Kế hoạch triển khai theo mốc

Đây là thứ tự đề xuất, không phải cam kết ngày khi chưa phân công và đánh giá tài nguyên. Kế hoạch ngắn để theo dõi nằm tại [thesis-next-implementation-plan.md](thesis-next-implementation-plan.md).

| Mốc                                   | Công việc                                                                          | Phụ thuộc                                            | Hoàn thành khi                                                                         |
| ------------------------------------- | ---------------------------------------------------------------------------------- | ---------------------------------------------------- | -------------------------------------------------------------------------------------- |
| A. Nghiệm thu nền hiện tại            | Khởi động đúng queue; kiểm tra login/upload/parse/JSON, JWT và quyền CV            | Cấu hình và migration đúng; phụ thuộc cloud sẵn sàng | CV giả lập cho ra JSON trên browser; lỗi thật không biến thành mẫu; lưu log và kết quả |
| B. Chốt dữ liệu và điều phối bản đích | analysisId, input revision, attempt, evidence, hai mode và trạng thái chờ xác nhận | A; đối chiếu schema/contract thật                    | Hợp đồng các service thống nhất; state/event mới có kiểm thử chuyển bước và kết quả cũ |
| C. Chế độ chỉ CV với Matcher          | Mục tiêu xác nhận, exact revision, dữ liệu nghề đã kiểm duyệt, nối UI              | B; Matcher có kết nối DB/model/broker phù hợp        | UI trả kết quả từng tiêu chí; đúng bản CV và nguồn tham chiếu; event attempt đồng bộ   |
| D. Chế độ CV + JD                     | Metadata/parse JD, xác nhận CV/JD, từng yêu cầu và dẫn chứng                       | B, C                                                 | JD lỗi không fallback ngầm; sửa đầu vào tạo bản mới; thử đủ bốn tổ hợp Việt/Anh        |
| E. Advisor, duyệt và xuất             | Context, đề xuất có nguồn, hỏi bổ sung, duyệt từng mục, lưu bản và một mẫu PDF     | C, D; hợp đồng Advisor cần cập nhật                  | Đề xuất chưa duyệt không áp dụng; bản gốc giữ lại; xuất đúng bản được duyệt            |
| F. Nghiên cứu mô hình                 | Nguồn dữ liệu hợp lệ, nhãn/rubric, baseline và thử tinh chỉnh                      | Chốt B; có baseline C/D/E cho đánh giá               | Cùng test set, có model version và kết quả tách Matcher/Editor; có phân tích lỗi       |
| G. Nghiệm thu cuối                    | Consent/xóa, timeout/restart/trùng, prompt injection, tải và độ trễ                | C–F; môi trường demo ổn định                         | Báo cáo có số đo thực tế, tình huống thất bại và giới hạn; demo lặp lại theo runbook   |

Khâu nghiên cứu dữ liệu có thể chuẩn bị sau khi hợp đồng/nhãn được chốt, nhưng không đưa mô hình mới vào luồng chính trước khi so sánh với baseline. Nếu thiếu dữ liệu, quota hoặc tài nguyên, báo cáo kết quả thử nghiệm và giới hạn; chưa hứa tinh chỉnh thành công.

### Đánh giá cần báo cáo

- Matcher: Macro-F1 cho ba nhãn đáp ứng/có liên quan nhưng chưa đủ/chưa thấy bằng chứng, độ đúng dẫn chứng và phân tích lỗi theo ngôn ngữ. Chỉ áp dụng sau khi đầu ra/nhãn mới đã được triển khai, không gán các nhãn này cho code kỹ năng hiện tại.
- Editor: rubric giữ sự thật, phù hợp yêu cầu, rõ ràng; có mẫu giữ nguyên và hỏi bổ sung. Không chỉ đánh giá bằng văn phong trôi chảy.
- Baseline hiện tại: chuẩn hóa, exact match, semantic match và rule scoring; thêm baseline chỉ exact/rule để thấy đóng góp mô hình. Không cần dựng lại hạ tầng Vector DB chỉ để có baseline.
- Tách dữ liệu theo hồ sơ và nhóm JD tương tự trước biến thể/bản dịch để giảm rò rỉ giữa train và test.
- Toàn hệ thống: thời gian từ nhận tác vụ tới kết quả, thời gian từng bước, điều kiện mạng/model/file, p50/p95 và tỷ lệ lỗi. Công bố số mẫu đo; chưa đủ mẫu thì nêu giới hạn.
- Hai chế độ, Việt–Việt/Anh–Anh/Việt–Anh/Anh–Việt, quyền sở hữu, version, event trùng và kết quả đến muộn.

## 10. Demo trước thầy: khoảng 3–5 phút riêng

Chỉ demo live sau khi đã chạy thử thành công; dùng tài khoản thử và CV giả lập không chứa dữ liệu cá nhân. Chuẩn bị ảnh hoặc video ghi lại lần chạy thật nếu cloud lỗi, ghi rõ thời điểm và rằng đó là bản ghi.

1. Đăng nhập, chỉ ra đây là luồng thật; không dùng landing demo mẫu làm bằng chứng.
2. Upload một PDF/DOCX có text và nhỏ hơn 10 MB; giải thích tệp vào S3, mã CV dùng tạo workflow.
3. Hiển thị mã tác vụ và trạng thái từ server; đợi JSON, mở các trường kỹ năng và dự án để đối chiếu với CV giả lập.
4. Nhấn mạnh Parser hoàn tất, còn matching/advisor chưa tích hợp UI thật. Không chờ toàn workflow COMPLETED nếu demo chỉ bật service tới Parser.
5. Nếu có thời gian, trình diễn tệp sai định dạng được từ chối; không sửa extension rồi coi là định dạng hợp lệ.

Trước buổi báo cáo cần chạy checklist trong `LOCAL_DEMO_README.md`, kiểm tra worker queue `document-parser.jobs`, broker/vhost, S3, Gemini quota, readiness và token. Tắt hoặc che mọi màn hình có secret, cookie/token hoặc CV thật.

## 11. Câu hỏi thầy có thể hỏi và câu trả lời ngắn

**1. Đồ án nhỏ, sao phải chia nhiều service?**

> Em chia theo trách nhiệm đã có trong repository và để thử nghiệm AI tách khỏi tài khoản/giao diện. Em chấp nhận chi phí vận hành cao hơn; monolith có worker vẫn là lựa chọn hợp lý cho nhóm nhỏ. Mục tiêu kiểm chứng là một luồng hoàn chỉnh và ranh giới rõ, không phải số service.

**2. Vì sao cần cả Gateway và Workflow?**

> Gateway nhận và chuyển yêu cầu từ web; Workflow quản lý một tác vụ kéo dài qua nhiều bước. Gateway biết gửi tới đâu, Workflow biết bước nào phải làm tiếp.

**3. Vì sao không gọi Parser rồi Matcher trực tiếp bằng HTTP?**

> Có thể làm, nhưng request phải chờ tác vụ dài hoặc cần thêm cơ chế nhận kết quả. Hàng đợi giúp tách thời gian xử lý và theo dõi công việc chờ. Đổi lại em phải giải quyết retry, message trùng và sự kiện đến muộn.

**4. RabbitMQ có bảo đảm không mất dữ liệu và không xử lý trùng không?**

> Không chỉ bằng việc có RabbitMQ. Em cần queue/message bền vững, publisher confirm, lưu job trước ACK, outbox và kiểm tra mã tác vụ/lần thử. Giao nhận có thể lặp; độ đúng phải được kiểm thử với restart và crash.

**5. Có Workflow rồi sao còn Celery?**

> Workflow điều phối giữa các service. Celery thực thi công việc nền bên trong Parser. Parser không dùng Celery để tự quyết định luồng matching hoặc tư vấn.

**6. Tại sao cùng database mà vẫn gọi service-based?**

> Service được chia theo chức năng và tiến trình; mức cô lập dữ liệu hiện dựa vào ownership và quyền thực thi. Em dùng chung PostgreSQL để giảm quản trị cho đồ án, và không gọi đây là microservices với database riêng hoàn toàn.

**7. Điểm phù hợp dựa vào đâu?**

> Code hiện kết hợp khớp chính xác và gần nghĩa bằng trọng số cấu hình, gap theo quy tắc. Ngưỡng và trọng số cần đánh giá; điểm không phải xác suất được tuyển. Bản đích phải trả tiêu chí và dẫn chứng để người dùng hiểu.

**8. Vì sao BERT mà không chỉ dùng LLM?**

> Em tách nhiệm vụ: mô hình semantic hỗ trợ so khớp, quy tắc tính điểm, LLM đọc hoặc sinh đề xuất. Em cần baseline và tập test để xem mô hình có đóng góp không; tên model cụ thể không tự chứng minh chất lượng.

**9. Không dùng Vector DB thì có dùng embedding không?**

> Có. Matcher hiện tạo embedding kỹ năng trong bộ nhớ để so sánh. Quyết định bỏ Vector DB là bỏ nơi lưu và truy vấn vector riêng, không bỏ biểu diễn vector.

**10. “Không có kỹ năng” và “CV chưa thể hiện kỹ năng” khác gì?**

> Hệ thống chỉ quan sát CV, nên không được suy ra người dùng không biết một kỹ năng chỉ vì không tìm thấy. Em diễn đạt là chưa thấy bằng chứng và hỏi bổ sung khi cần.

**11. Nếu AI bịa thì sao?**

> Em kiểm tra schema, liên kết nguồn, chặn đề xuất thiếu căn cứ hoặc chuyển thành câu hỏi; người dùng duyệt trước khi áp dụng. Các biện pháp này giảm rủi ro, vẫn cần đánh giá giữ sự thật và prompt injection.

**12. Người dùng sửa CV thì kết quả cũ có dùng lại không?**

> Thiết kế yêu cầu bản mới và kết quả gắn đúng revision. Luồng xuyên Workflow/Matcher/UI còn phải hoàn thiện; hiện em chưa tuyên bố versioning toàn hệ thống đã xong.

**13. Xóa tài khoản có xóa hết CV và dữ liệu huấn luyện không?**

> Xóa phải phối hợp database và object storage, chỉ báo hoàn tất khi các bước được xác nhận. CV không mặc định dùng huấn luyện. Chính sách rút consent và dữ liệu đã xuất sang bộ train còn phải chốt; không hứa xóa hồ sơ sẽ loại ảnh hưởng khỏi mô hình đã huấn luyện.

**14. Đóng góp nghiên cứu nằm ở đâu?**

> Kiến trúc là nền để chạy thí nghiệm. Phần nghiên cứu cần thể hiện qua dữ liệu có nhãn, cách so khớp và kiểm soát dẫn chứng, mô hình chỉnh sửa giữ sự thật, cùng so sánh baseline/tinh chỉnh có phân tích lỗi. Chỉ tích hợp API AI chưa đủ chứng minh đóng góp đó.

**15. Đến thời điểm này đã hoàn thành gì?**

> Đã có code và test cho nền đăng nhập, Gateway, Workflow và Parser; giao diện có luồng upload xem JSON. Matcher có code, Advisor còn thiết kế. Em cần nghiệm thu browser với cloud thật, nối matching rồi triển khai duyệt sửa và xuất CV.

## 12. Nhật ký quyết định cho tài liệu báo cáo

| Quyết định                                          | Phương án đã cân nhắc                             | Lý do                                                       |
| --------------------------------------------------- | ------------------------------------------------- | ----------------------------------------------------------- |
| Báo cáo 15 phút, dùng một CV giả lập xuyên suốt     | Giải thích thuật ngữ trước; đọc lần lượt mọi khối | Giúp người nghe hiểu mục đích và quan hệ giữa các service   |
| Phân biệt hiện tại và kiến trúc đích ở từng slide   | Một hình gộp không có trạng thái                  | Tránh coi thiết kế là chức năng đã nghiệm thu               |
| Giải thích service-based và đánh đổi                | Khẳng định microservices luôn tốt hơn             | Phù hợp quy mô nhóm và dữ liệu dùng chung thực tế           |
| Luồng thật tới JSON làm mốc báo cáo                 | Dùng UI mẫu làm bằng chứng cả hệ thống            | Phản ánh phạm vi đã triển khai và phần còn cần kiểm chứng   |
| Giữ sơ đồ C2/C3, bổ sung cách đọc và hướng cập nhật | Vẽ thêm mọi chi tiết runtime vào một hình         | Tổng quan dễ hiểu; chi tiết queue/outbox để khi cần hỏi sâu |
| Kế hoạch theo đầu ra nghiệm thu                     | Cam kết ngày khi chưa phân công                   | Có thể theo dõi tiến độ bằng bằng chứng cụ thể              |

## 13. Tài liệu đối chiếu

- [Thiết kế CV/JD và các cập nhật scope/runtime](architecture/cv-jd-agent-design.md).
- [Runbook demo hiện tại và giới hạn kiểm chứng](LOCAL_DEMO_README.md).
- [ADR service-based](architecture/ARD/ADR-001-service-based.md), [pipeline](architecture/ARD/ADR-002-pipeline.md), [RabbitMQ](architecture/ARD/ADR-003-rabbitmq.md), [matching](architecture/ARD/ADR-004-bert-matching.md). Đối chiếu ghi chú runtime mới khi ADR cũ lệch implementation.
- [Workflow README](services/2.workflow-orchestrator/README.md) và [ParseEventListener](services/2.workflow-orchestrator/src/main/java/com/aicv/workflow/listener/ParseEventListener.java).
- [Parser pipeline](services/4.document_parser-service/app/pipeline.py) và [hướng dẫn runtime](services/4.document_parser-service/docs/runtime-implementation.md).
- [Matcher runtime](services/5.matching_gap-analysis/app/main.py), [semantic matcher](services/5.matching_gap-analysis/app/services/bert_semantic_matcher.py), [scoring](services/5.matching_gap-analysis/app/services/matching_engine.py), [gap](services/5.matching_gap-analysis/app/services/gap_analysis.py).
- [Advisor contract](services/6.advisor_chatbot-service/architecture/06-advisor-chatbot-contract.md). Hợp đồng chat cũ cần cập nhật cho phạm vi agent chỉnh sửa đã chốt.

Tệp `.agent/learning/cv-jd-agent-context.md` được chỉ định trong hướng dẫn repository không tìm thấy tại thời điểm đọc. Nhiệm vụ này chỉ tạo tài liệu báo cáo và kế hoạch; đã dùng bản thiết kế tổng hợp hiện có để đối chiếu, không sửa code hoặc scope.
