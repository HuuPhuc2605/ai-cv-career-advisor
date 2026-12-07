## Thử độ bền (dev.cases.json, dev-batch2.cases.json — 30 CV)

| Hệ | Item | Met gốc | Đảo dòng | Thêm dòng nhiễu | Bỏ dấu | Phủ định: vi phạm |
|---|---|---|---|---|---|---|
| keyword | 195 | 91 | 0.0% (+met 0, −met 0) | 0.0% (+met 0, −met 0) | 5.2% (+met 5, −met 0) | 0/91 |
| matcher-v3@rules | 195 | 18 | 0.0% (+met 0, −met 0) | 0.0% (+met 0, −met 0) | 5.2% (+met 0, −met 0) | 0/18 |
| matcher-v3.1@rules | 195 | 85 | 0.0% (+met 0, −met 0) | 0.0% (+met 0, −met 0) | 0.0% (+met 0, −met 0) | 0/85 |

Ba cột đầu là tỷ lệ item đổi kết quả (nên gần 0). "+met"/"−met" là số item được/mất met.
Phủ định: số item met vẫn trích dòng đã bị phủ định (phải bằng 0).

### Ví dụ — keyword

- `no-accents` pilot-data-mixed-01:4: Big data tools such as Spark or Hadoop (not_evidenced → met)
- `no-accents` b2-be-vi-03:3: Sử dụng Docker trong phát triển (not_evidenced → met)
- `no-accents` b2-mobile-vi-02:2: Có ứng dụng đã phát hành trên Google Play (not_evidenced → met)
- `no-accents` b2-devops-vi-02:2: Kinh nghiệm với AWS hoặc GCP (not_evidenced → met)
- `no-accents` b2-mobile-mixed-01:2: Cross-platform experience (Flutter or React Native) (not_evidenced → met)

### Ví dụ — matcher-v3@rules

- `no-accents` pilot-data-mixed-01:4: Big data tools such as Spark or Hadoop (not_evidenced → partial)
- `no-accents` b2-be-vi-03:3: Sử dụng Docker trong phát triển (not_evidenced → partial)
- `no-accents` b2-mobile-vi-02:2: Có ứng dụng đã phát hành trên Google Play (not_evidenced → partial)
- `no-accents` b2-devops-vi-02:2: Kinh nghiệm với AWS hoặc GCP (not_evidenced → partial)
- `no-accents` b2-mobile-mixed-01:2: Cross-platform experience (Flutter or React Native) (not_evidenced → partial)
