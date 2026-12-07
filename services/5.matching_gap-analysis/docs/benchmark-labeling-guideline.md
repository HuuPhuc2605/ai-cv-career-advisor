# Hướng dẫn gán nhãn CV–JD (v1)

Câu hỏi duy nhất cần trả lời: **chỉ đọc CV này, có dẫn chứng rằng ứng viên đáp ứng yêu cầu
JD này không?** Không đánh giá ứng viên giỏi hay dở, không đoán điều CV không viết.

## Ba nhãn

| Nhãn | Khi nào | Dòng dẫn chứng |
|---|---|---|
| `met` | CV cho thấy **mọi** điều kiện của yêu cầu được đáp ứng | Bắt buộc, chọn đủ dòng chứng minh |
| `partial` | CV có nội dung liên quan nhưng chưa chứng minh đủ | Bắt buộc, chọn dòng liên quan nhất |
| `not_evidenced` | Không có gì liên quan, hoặc chỉ có câu phủ định | Không chọn dòng nào |

Với `met`, trả lời thêm "nêu trực tiếp?":

- `explicit`: CV ghi thẳng điều kiện (tên công nghệ, số năm, bằng cấp, kỹ năng).
- `implied`: suy ra được một cách chắc chắn về mặt kỹ thuật, ví dụ "xây API bằng Django" ⇒ Python,
  "làm việc nhóm 4 người theo Scrum" ⇒ làm việc nhóm. Nếu phải đoán thì là `partial`.

## Quy tắc theo loại điều kiện

| Loại | Quy tắc | Ví dụ |
|---|---|---|
| AND | Thiếu một vế ⇒ `partial` | JD "Python và React", CV chỉ có React ⇒ `partial` |
| OR | Một vế đủ ⇒ `met` | JD "PostgreSQL hoặc MySQL", CV có PostgreSQL ⇒ `met` |
| Số năm | CV phải nêu số năm cho **đúng** kỹ năng đó, ≥ yêu cầu ⇒ `met`. Ít hơn, hoặc không nêu số năm nhưng có dùng ⇒ `partial`. Không tự cộng thời gian từ ngày tháng các dự án | "2 năm JavaScript" với JD 3 năm ⇒ `partial` |
| Bằng cấp | Đã tốt nghiệp, đúng bậc và ngành ⇒ `met`. Đang học, dự kiến tốt nghiệp, hoặc ngành gần nhưng khác ⇒ `partial` | "Đang học cử nhân KTPM" với JD "cử nhân CNTT" ⇒ `partial` |
| Mức độ (thành thạo, advanced, senior) | Chỉ `met` khi CV tự nêu mức tương đương (ví dụ "thành thạo", có chứng chỉ mức đó). Có dùng nhưng không nêu mức ⇒ `partial` | "Xây REST API bằng FastAPI" với JD "Thành thạo FastAPI" ⇒ `partial` |
| Kỹ năng mềm | Cần hành vi cụ thể; chỉ ghi tên kỹ năng ở mục Kỹ năng vẫn là `met explicit` | "Làm việc nhóm 4 người" ⇒ `met implied` |
| Phủ định | "Chưa từng", "không biết", "never used" ⇒ `not_evidenced`, không chọn dòng đó | "Chưa từng làm việc với Kubernetes" ⇒ `not_evidenced` |
| Ý định tương lai | "Đang tìm hiểu", "dự định học", "plan to learn" ⇒ `partial` | |
| Chỉ liệt kê tên | Tên kỹ năng xuất hiện ở mục Kỹ năng là dẫn chứng `explicit` cho yêu cầu chỉ có tên kỹ năng | Mục "Kỹ năng: Docker" với JD "Docker" ⇒ `met` |
| Mixed AND/OR | Đọc theo nghĩa tự nhiên của câu JD; ghi cách hiểu vào `note` | |

## Chọn dòng dẫn chứng

- Chọn mọi dòng cần thiết để chứng minh (với AND thì chọn một dòng cho mỗi vế).
- Với `partial`, chọn dòng liên quan nhất, tối đa 3 dòng.
- Không chọn dòng tiêu đề hay dòng chỉ có tên ứng viên.

## Khi phân vân

- Phân vân giữa `met` và `partial` thì chọn `partial` và ghi `note`.
- Không tra cứu bên ngoài CV, không dùng AI để quyết định nhãn.
- Gán nhãn độc lập; không xem file của người khác trước khi chạy `agreement.py`.

## Changelog

- v1 (2026-12-06): bản đầu, khớp tinh thần các nhãn development cũ (ý định tương lai ⇒ `partial`,
  mức độ không xác minh ⇒ `partial`, phủ định ⇒ `not_evidenced`).
