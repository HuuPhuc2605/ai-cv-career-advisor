## Hiệu chỉnh điều kiện "liên quan" tương đối

Hiệu chỉnh: dev.cases.json, dev-batch2.cases.json (30 CV). Giữ riêng: dev-batch3.cases.json (12 CV). Nhãn **silver** (LLM), không phải gold.

| Matcher | Thiết lập | Tập | Macro-F1 | Recall not_evidenced | Precision partial | Item "related" | Related đúng |
|---|---|---|---|---|---|---|---|
| matcher-v3 | baseline: tắt | hiệu chỉnh | 0.339 | 0.214 | 0.323 | 91 | 0.560 |
| matcher-v3 | baseline: tắt | giữ riêng | 0.242 | 0.303 | 0.193 | 46 | 0.283 |
| matcher-v3 | chọn: z≥None, margin≥0.02 | hiệu chỉnh | 0.433 | 0.929 | 0.339 | 45 | 0.889 |
| matcher-v3 | chọn: z≥None, margin≥0.02 | giữ riêng | 0.386 | 0.970 | 0.304 | 12 | 0.750 |
| matcher-v3.1 | baseline: tắt | hiệu chỉnh | 0.724 | 0.929 | 0.704 | 13 | 0.846 |
| matcher-v3.1 | baseline: tắt | giữ riêng | 0.640 | 0.970 | 0.600 | 3 | 0.667 |
| matcher-v3.1 | chọn: tắt | hiệu chỉnh | 0.724 | 0.929 | 0.704 | 13 | 0.846 |
| matcher-v3.1 | chọn: tắt | giữ riêng | 0.640 | 0.970 | 0.600 | 3 | 0.667 |

Item "related": số yêu cầu chỉ có đoạn gần nghĩa do E5 chọn (không qua luật). "Related đúng": tỷ lệ trong số đó có dòng được chọn là dòng dẫn chứng gold (bất kể nhãn gold).
