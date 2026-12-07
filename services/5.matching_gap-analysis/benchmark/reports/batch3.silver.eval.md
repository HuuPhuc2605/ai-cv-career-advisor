## Kết quả (lenient, 72 yêu cầu / 12 CV)

Phân bố gold: {'met': 25, 'partial': 14, 'not_evidenced': 33}

> **Nhãn silver do LLM gán, chưa có người duyệt.** Chỉ dùng để chạy thử quy trình; không báo cáo như kết quả chính thức.

| Hệ | Acc | Macro-F1 [CI95] | κ | P(met) | R(met) | False-met | Evidence hit | Δ vs ref [CI95] | ms/CV |
|---|---|---|---|---|---|---|---|---|---|
| keyword | 0.583 | 0.397 [0.324, 0.459] | 0.258 | 0.692 | 0.360 | 0.308 | 1.000 | +0.044…+0.266 | 5 |
| matcher-v3@e5-base | 0.292 | 0.242 [0.172, 0.306] | 0.056 | – | 0.000 | – | 0.706 | ref | 2666 |
| matcher-v3.0.2@e5-base | 0.542 | 0.386 [0.329, 0.431] | 0.268 | – | 0.000 | – | 0.909 | +0.062…+0.222 | 337 |
| matcher-v3.1@e5-base | 0.694 | 0.640 [0.549, 0.739] | 0.488 | 1.000 | 0.480 | 0.000 | 1.000 | +0.304…+0.510 | 420 |

| Truy xuất | n | Recall@1 | Recall@3 | MRR |
|---|---|---|---|---|
| bm25 | 39 | 0.385 | 0.590 | 0.523 |
| e5@e5-base | 39 | 0.462 | 0.744 | 0.632 |
