## Thử độ bền (dev.cases.json, dev-batch2.cases.json, dev-batch3.cases.json — 42 CV)

| Hệ | Item | Met gốc | Đảo dòng | Thêm dòng nhiễu | Bỏ dấu | Dòng liên hệ (trích nhầm) | Phủ định: vi phạm |
|---|---|---|---|---|---|---|---|
| matcher-v3@e5-base | 267 | 18 | 0.0% (+met 0, −met 0) | 0.4% (+met 0, −met 0) | 9.8% (+met 1, −met 0) | 0.0% (+met 0, −met 0) (0) | 0/18 |
| matcher-v3.0.2@e5-base | 267 | 18 | 0.0% (+met 0, −met 0) | 0.0% (+met 0, −met 0) | 18.2% (+met 1, −met 0) | 0.0% (+met 0, −met 0) (0) | 0/18 |
| matcher-v3.1@e5-base | 267 | 97 | 0.0% (+met 0, −met 0) | 0.0% (+met 0, −met 0) | 7.6% (+met 0, −met 0) | 0.0% (+met 0, −met 0) (0) | 0/97 |

Ba cột đầu là tỷ lệ item đổi kết quả (nên gần 0). "+met"/"−met" là số item được/mất met.
Dòng liên hệ: tỷ lệ đổi kết quả khi chèn tên/ngày sinh/SĐT/email/link giả lập vào đầu CV; số trong ngoặc là item trích các dòng đó làm dẫn chứng (phải bằng 0).
Phủ định: số item met vẫn trích dòng đã bị phủ định (phải bằng 0).

### Ví dụ — matcher-v3@e5-base

- `distractor` pilot-fullstack-mixed-01:4: Có khả năng hướng dẫn thành viên mới (not_evidenced → partial)
- `no-accents` pilot-data-mixed-01:5: Bachelor's degree in Statistics, Computer Science or Information Systems (not_evidenced → partial)
- `no-accents` b2-data-vi-02:4: Kỹ năng trình bày với cấp quản lý (partial → not_evidenced)
- `no-accents` b2-ml-mixed-01:3: Large language model applications (not_evidenced → partial)
- `no-accents` b2-ml-mixed-01:5: Time series forecasting (not_evidenced → partial)
- `no-accents` b2-mobile-mixed-01:2: Cross-platform experience (Flutter or React Native) (not_evidenced → partial)
- `no-accents` b3-be-vi-01:3: Hiểu biết về hệ thống thanh toán điện tử (partial → not_evidenced)
- `no-accents` b3-qa-vi-01:5: Hiểu biết về CI/CD (partial → not_evidenced)
- `no-accents` b3-mobile-vi-01:1: Biết Swift hoặc Kotlin (partial → met)
- `no-accents` b3-mobile-vi-01:3: Kinh nghiệm phát hành ứng dụng lên App Store hoặc Google Play (partial → not_evidenced)
- `no-accents` b3-mobile-vi-01:5: Hiểu biết về bảo mật ứng dụng di động (partial → not_evidenced)

### Ví dụ — matcher-v3.0.2@e5-base

- `no-accents` pilot-be-vi-01:4: Sinh viên năm cuối hoặc mới tốt nghiệp ngành Công nghệ thông tin (partial → not_evidenced)
- `no-accents` pilot-mobile-vi-01:1: Có 2 năm kinh nghiệm phát triển ứng dụng di động (partial → not_evidenced)
- `no-accents` pilot-mobile-vi-01:5: Kinh nghiệm với Bloc hoặc Riverpod (partial → not_evidenced)
- `no-accents` b2-be-vi-03:1: Từng tích hợp cổng thanh toán (partial → not_evidenced)
- `no-accents` b2-be-vi-03:3: Sử dụng Docker trong phát triển (not_evidenced → partial)
- `no-accents` b2-be-vi-03:4: Tốt nghiệp đại học ngành CNTT (partial → not_evidenced)
- `no-accents` b2-fe-vi-02:6: Tốt nghiệp đại học ngành Kỹ thuật phần mềm hoặc CNTT (partial → not_evidenced)
- `no-accents` b2-mobile-vi-02:2: Có ứng dụng đã phát hành trên Google Play (not_evidenced → partial)
- `no-accents` b2-data-vi-02:1: Có 3 năm kinh nghiệm phân tích dữ liệu (partial → not_evidenced)
- `no-accents` b2-data-vi-02:5: Tốt nghiệp đại học khối Kinh tế hoặc CNTT (partial → not_evidenced)

### Ví dụ — matcher-v3.1@e5-base

- `no-accents` pilot-mobile-vi-01:1: Có 2 năm kinh nghiệm phát triển ứng dụng di động (partial → not_evidenced)
- `no-accents` b2-be-vi-03:1: Từng tích hợp cổng thanh toán (partial → not_evidenced)
- `no-accents` b2-data-vi-02:1: Có 3 năm kinh nghiệm phân tích dữ liệu (partial → not_evidenced)
- `no-accents` b2-devops-vi-02:3: Thiết lập hệ thống giám sát và cảnh báo (partial → not_evidenced)
- `no-accents` b2-embedded-vi-01:0: Lập trình C/C++ cho vi điều khiển (partial → not_evidenced)
- `no-accents` b2-ba-vi-01:0: Kinh nghiệm BA trong lĩnh vực ngân hàng hoặc tài chính (partial → not_evidenced)
- `no-accents` b2-ba-vi-01:1: Viết user story và tài liệu yêu cầu (BRD/SRS) (partial → not_evidenced)
- `no-accents` b3-ba-vi-01:0: Có kinh nghiệm viết tài liệu đặc tả yêu cầu (partial → not_evidenced)
- `no-accents` b3-ba-vi-01:3: Có kinh nghiệm với Power BI (partial → not_evidenced)
- `no-accents` b3-fullstack-vi-01:3: Có kinh nghiệm triển khai ứng dụng lên AWS (partial → not_evidenced)
