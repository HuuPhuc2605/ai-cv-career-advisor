# Benchmark CV–JD: kế hoạch bước 1

Mục tiêu: có bộ dữ liệu được người gán nhãn và số liệu so sánh đáng tin cho Matcher,
làm nền cho bước 2 (fine-tune E5). Bộ `tests/evaluation/*.json` cũ vẫn giữ làm
regression cho luật; nó quá nhỏ (16 + 10 câu một dòng) để ước lượng chất lượng.

## Câu hỏi cần trả lời

1. Matcher v3 phân loại `met / partial / not_evidenced` đúng đến đâu so với người, trên CV
   nhiều dòng giống thật? Nó sai theo kiểu nào (bỏ sót `met` hay kết luận `met` sai)?
2. E5 zero-shot tìm đúng dòng dẫn chứng tốt hơn BM25 bao nhiêu? Đây là mốc để bước 2 vượt qua.
3. Kết quả khác nhau thế nào theo ngôn ngữ (vi/en/mixed), lĩnh vực và loại điều kiện?

Lưu ý thiết kế: ở v3, `met` do luật trong `requirement_verifier.py` quyết định; E5 chỉ
tìm đoạn liên quan để tách `partial` khỏi `not_evidenced` (ngưỡng 0.82). Vì vậy đo riêng:

- **Bài toán A, phân loại**: mỗi cặp (CV, yêu cầu JD) có một nhãn.
- **Bài toán B, truy xuất**: xếp hạng các dòng CV, tính Recall@1/3 và MRR so với dòng dẫn chứng gold.
  Fine-tune E5 tác động trực tiếp lên B; A chỉ thay đổi nếu kết luận dùng thêm model.

## Định dạng dữ liệu

`benchmark/data/<split>.cases.json` (xem `example.cases.json`):

```json
{"version": "cvjd-bench-v1", "split": "dev | test",
 "cases": [{"id", "family", "language": "vi|en|mixed", "domain",
            "origin": "synthetic-manual|synthetic-llm|anonymized-real",
            "conditions": ["single|and|or|mixed|years|degree|level|soft|other", ...],
            "cv": <Document như runtime>, "jd": <Document có requirements>}]}
```

- `cv`, `jd` đúng schema `Document` của runtime; requirement JD phải trích nguyên văn nguồn.
- `conditions[i]` mô tả requirement thứ i; requirement trong một case không được trùng sau chuẩn hóa.
- Đơn vị dẫn chứng là một dòng CV không rỗng, mã `<sourceId>#L<n>`.
- `family`: nhóm các case cùng khuôn CV/JD. Chia dev/test **theo family** để không rò rỉ,
  và dữ liệu train của bước 2 không được dùng family nào của test.
- `anonymized-real` bị từ chối nếu thiếu `--allow-real`. Không đưa CV thật vào Git.

Nhãn: `benchmark/data/annotations/<split>.<annotator>.jsonl`, chỉ ghi nối, bản ghi sau
của cùng item thắng. Mỗi dòng có `item` (`caseId:index`), `annotator`, `requirement` (để phát
hiện case đã sửa sau khi gán), `outcome`, `evidence`, `basis` (`explicit|implied`, chỉ
cho `met`), `note`, `labeledAt`.

Gold: `<split>.gold.json`, do `agreement.py` tạo, có `casesSha256`. `evaluate.py` từ chối
gold không khớp file case.

## Quy mô và phân bố mục tiêu

| Split | CV | Yêu cầu (ước tính) | Dùng cho |
|---|---|---|---|
| pilot (thuộc dev) | 8 | ~50 | thử hướng dẫn, đo κ lần đầu |
| dev | 30 | ~200 | phân tích lỗi, chỉnh ngưỡng, chọn checkpoint ở bước 2 |
| test | 50 | ~350 | chỉ chạy khi chốt hệ; báo cáo trong luận văn |

- Ngôn ngữ: khoảng 40% vi, 40% en, 20% mixed (CV tiếng Việt có thuật ngữ tiếng Anh).
- Lĩnh vực: backend, frontend, mobile, data/AI, devops, QA/tester. Mức intern và fresher là chính.
- Mỗi loại điều kiện có ít nhất 25 yêu cầu trong test; `not_evidenced` chiếm ít nhất 20%.
- Mỗi CV dài 8–25 dòng, có nhiễu thật: tiêu đề, ngày, mô tả dự án, kỹ năng liệt kê, phủ định.
- Có các case khó có chủ đích: suy luận công nghệ (Django ⇒ Python), viết tắt, đồng nghĩa
  vi/en, số năm cộng dồn, bằng đang học, "đã từng nghe/biết sơ".

Ước lượng công: khoảng 40 giây mỗi yêu cầu, ~600 yêu cầu ⇒ khoảng 7 giờ mỗi người gán nhãn.
Với ~350 yêu cầu test, khoảng tin cậy 95% của macro-F1 rộng cỡ ±0.05, đủ để thấy chênh lệch lớn.

## Nguồn dữ liệu

1. `synthetic-manual`: tự viết theo kinh nghiệm đọc JD thật (tái diễn đạt, không sao chép nguyên văn).
2. `synthetic-llm`: nhờ Gemini sinh CV/JD theo dàn ý (lĩnh vực, ngôn ngữ, các điều kiện cần có).
   Tác giả đọc lại từng case, sửa hoặc bỏ; mô hình **không** được gán nhãn.
   Ghi lại prompt và phiên bản model trong `benchmark/data/README` của split.
3. Có thể dùng JD công khai làm cảm hứng; không dùng CV thật của người khác.

Requirement JD được tách tay theo đúng dòng/ý trong JD, giống đầu ra Parser đã duyệt.
Không chạy Parser để tạo benchmark, để lỗi trích xuất không lẫn vào lỗi matching.

## Quy trình gán nhãn

1. Đọc [hướng dẫn gán nhãn](benchmark-labeling-guideline.md). Người gán nhãn dùng mã giả danh (A1, A2).
2. **Pilot**: hai người gán độc lập 8 CV, mỗi người dùng một seed khác nhau:
   `python scripts/bench/annotate.py --cases benchmark/data/dev.cases.json --annotator A1 --seed 1`
3. `python scripts/bench/agreement.py --cases ... --annotations <A1> <A2> --report ...`
   Nếu κ < 0.6: thảo luận các ca bất đồng, sửa hướng dẫn (ghi changelog), gán lại pilot.
   Mục tiêu κ ≥ 0.7. Không sửa nhãn của người khác.
4. Gán toàn bộ dev, rồi test. Bất đồng do người thứ ba hoặc hai người cùng thảo luận phân xử:
   `annotate.py --annotator ADJ --only <danh sách item agreement in ra>`, có ghi `note` lý do.
5. `agreement.py ... --adjudication <ADJ.jsonl> --gold benchmark/data/<split>.gold.json`.
   Báo cáo cả κ trước phân xử trong luận văn.

### Khi chỉ có một người gán (đang áp dụng, 2026-12-06)

Không có người thứ hai thì không đo được κ giữa hai người. Thay bằng **độ ổn định nội bộ
(test–retest)**: cùng người gán lại một tập con sau ít nhất 7 ngày, không mở file lần đầu.

1. Gán toàn bộ pilot: `annotate.py --cases benchmark/data/dev.cases.json --annotator A1 --seed 1`
2. Sau ≥ 7 ngày, gán lại 20 item cố định (~35%), thứ tự khác:
   `annotate.py --cases benchmark/data/dev.cases.json --annotator A1R --sample 20 --seed 2`
3. `agreement.py --cases benchmark/data/dev.cases.json --primary A1 --annotations <A1.jsonl> <A1R.jsonl> --report benchmark/reports/dev.agreement.json`
   in κ A1~A1R. Mục tiêu và ngưỡng giữ như trên (≥ 0.7; < 0.6 thì sửa hướng dẫn).
4. Item hai lần gán khác nhau: đọc lại hướng dẫn, chốt bằng `--annotator ADJ --only ...` có `note`;
   nếu do hướng dẫn mơ hồ thì sửa hướng dẫn (ghi changelog) và rà lại các item cùng loại.
5. `agreement.py ... --primary A1 --adjudication <ADJ.jsonl> --gold benchmark/data/dev.gold.json`.
   Gold ghi `protocol: single-annotator-retest`; item chỉ A1 gán có `source: single`.

Giới hạn phải nêu trong luận văn: test–retest đo **độ nhất quán của một người**, không đo
được việc người khác có hiểu giống vậy không, nên là bằng chứng yếu hơn κ hai người. Tác giả case
và người gán là cùng phía dự án; giảm thiên lệch bằng hướng dẫn viết trước, gán mù (không xem
kết quả Matcher) và báo cáo cả kết quả `--view strict`. Có thể bổ sung đồng thuận người–LLM làm
tham khảo phụ (LLM chấm sau khi người gán xong, không dùng làm gold hay để sửa nhãn).

## Đánh giá

```powershell
python scripts/bench/evaluate.py --cases benchmark/data/dev.cases.json --gold benchmark/data/dev.gold.json `
  --model-path .local/models/multilingual-e5-small --output benchmark/reports/dev.eval.json `
  --markdown benchmark/reports/dev.eval.md
```

Hệ phân loại: `keyword` (mốc từ khóa), `matcher-v2@e5-base`, `matcher-v3@e5-base` (tham chiếu),
`--predictions name=file.jsonl` cho hệ ngoài như Gemini chấm hoặc classifier ở bước 2
(mỗi dòng `{"item", "outcome", "evidence"}`). Hệ truy xuất: `bm25`, `e5@<encoder>`,
`hybrid@<encoder>` (BM25 + E5 ghép bằng Reciprocal Rank Fusion, k=60: chỉ dùng thứ hạng nên
không phụ thuộc thang điểm BM25/cosine). `--model ft=<path>` thêm encoder đã fine-tune cho cả
matcher lẫn truy xuất. `--rules-only` thêm `matcher-*@rules` chạy không cần E5: quyết định
`met` giống runtime (do luật), nhưng không có `partial` từ cosine; dùng khi chưa cài E5.
Hybrid hiện chỉ là hệ so sánh offline; chỉ đưa vào `jd_matcher.py` nếu thắng E5 trên dev.

Chỉ số:

- A: accuracy, macro-F1, κ với gold, precision/recall của `met`, tỷ lệ `met` sai
  (quan trọng vì hệ chủ trương thận trọng), evidence hit rate, citation lỗi, ms/CV.
- B: Recall@1, Recall@3, MRR trên yêu cầu gold có dẫn chứng.
- Khoảng tin cậy: bootstrap 1000 lần, lấy mẫu theo **CV** (các yêu cầu cùng CV phụ thuộc nhau);
  so sánh cặp với hệ tham chiếu trên cùng mẫu (Δ macro-F1, CI95).
- Hai góc nhìn gold: `--view lenient` (suy luận công nghệ rõ ràng được tính `met`) và
  `--view strict` (`met` dựa trên suy luận tính là `partial`, gần với nguyên tắc hiện tại của Matcher).

### Thử độ bền (không cần nhãn)

```powershell
python scripts/bench/robustness.py --cases benchmark/data/dev.cases.json --rules-only `
  --output benchmark/reports/dev.robustness.json --markdown benchmark/reports/dev.robustness.md
```

Biến đổi CV, giữ nguyên JD, so kết quả với lượt gốc của cùng hệ. Bất biến (tỷ lệ item đổi
kết quả, nên ≈0): đảo thứ tự dòng, thêm dòng nhiễu trung tính, bỏ dấu tiếng Việt. Có hướng
(phải bằng 0): với mỗi item `met`, phủ định các dòng được trích; `met` mà vẫn trích dòng đã phủ
định là vi phạm. Kiểm tra độ ổn định, không phải độ đúng: sai ổn định vẫn qua.

Lượt đầu 2026-12-06 (30 CV pilot + đợt 2, `--rules-only`): đảo dòng/dòng nhiễu 0%, phủ định
0 vi phạm cho keyword, v2, v3. Bỏ dấu đổi 5–7% item: `denied()` trong `text_rules.py` không
nhận "Khong co kinh nghiem", "Chua tung" nên dòng phủ định thành bằng chứng (keyword +5 `met`
sai, v3 `not_evidenced`→`partial`); v2 mất `met` số năm vì "nam" không khớp "năm". Chưa sửa
runtime; sửa cần đổi phiên bản rubric.

Quy tắc: test chỉ chạy sau khi đã chốt hệ trên dev; mọi lần chạy test được ghi lại, không
chọn lần đẹp nhất. Nhãn LLM không bao giờ dùng làm gold.

## Ứng viên rubric condition-evidence-v3.1 (2026-12-06)

`app/services/requirement_verifier_v31.py` + `jd_matcher_v31.py`, chạy bằng `--systems matcher-v3.1`.
Runtime (`app.jd_main`) **vẫn dùng v3**; `JdMatcher` chỉ thêm thuộc tính lớp `score_version/verify/deny`
để lớp con thay luật, hành vi v3 không đổi.

Quy trình chống tự lừa: nhãn silver đợt 2 (138 item) được gán **trước** khi viết luật; luật chỉ sửa
theo lỗi trên pilot (57 item); đợt 2 là tập giữ riêng. Sáu nhóm lỗi trên pilot đều có trạng thái
`unsupported`: danh sách từ cho phép quá hẹp ("kiến thức", "kinh nghiệm"), "Experience with X" bị coi là
yêu cầu số năm, "bằng" (by) bị xếp vào học vấn, luật bằng cấp/kỹ năng mềm không bao giờ `met`,
thiếu suy luận công nghệ, phủ định/ý định không dấu.

Kết quả `--rules-only`, nhãn silver (LLM gán, chưa người duyệt — chỉ định hướng):

| Tập | Hệ | Macro-F1 [CI95] | P(met) | R(met) | Met sai | Δ vs v3 [CI95] |
|---|---|---|---|---|---|---|
| Pilot (dùng để sửa luật) | v3 | 0.336 [0.255, 0.403] | 0.80 | 0.13 | 20% | ref |
| | v3.1 | 0.806 [0.683, 0.957] | 0.97 | 1.00 | 3% | +0.348…+0.603 |
| Đợt 2 (giữ riêng) | keyword | 0.440 | 0.79 | 0.60 | 21% | +0.034…+0.137 |
| | v3 | 0.354 [0.278, 0.421] | 1.00 | 0.16 | 0% | ref |
| | v3.1 | 0.630 [0.526, 0.713] | 1.00 | 0.65 | 0% | +0.210…+0.337 |

Thử độ bền v3.1: đảo dòng, dòng nhiễu, bỏ dấu đều 0% đổi kết quả; phủ định 0/85 vi phạm.
Lỗi còn lại trên đợt 2: 21 `met`→`not_evidenced` (suy luận ngoài bảng IMPLIES, ví dụ on-call ⇒
production support), 15 `partial`→`not_evidenced` (chạy không E5; E5/hybrid sẽ bù). Không sửa luật
theo đợt 2 để giữ nó làm tập kiểm tra.

Giới hạn: người soạn case, người gán silver và người viết luật là cùng một mô hình (Claude), và đã đọc
đợt 2 khi gán nhãn; con số đợt 2 vì vậy vẫn có thể lạc quan. Rollout v3.1 cần: nhãn người trên dev,
chạy lại với E5 thật, test 50 case chưa ai nhìn, thêm `condition-evidence-v3.1` vào danh sách
`scoreVersion` ở `frontend/src/features/matching/MatchingResults.tsx`, rồi đổi import trong `app/jd_main.py`.

### Chạy với E5 thật (2026-12-06)

Môi trường đánh giá nằm ngoài OneDrive: `C:\cvision-bench\venv` (Python 3.11, torch 2.15 CPU,
sentence-transformers 5.7) và model pin `C:\cvision-bench\models\multilingual-e5-small` (checksum khớp).

```powershell
$py = 'C:\cvision-bench\venv\Scripts\python.exe'; $m = 'C:\cvision-bench\models\multilingual-e5-small'
& $py scripts\bench\evaluate.py --cases benchmark\drafts\dev-batch2.cases.json `
  --gold benchmark\drafts\dev-batch2.silver.gold.json --model-path $m --rules-only `
  --output benchmark\reports\batch2.silver.eval.json --markdown benchmark\reports\batch2.silver.eval.md
```

Ngưỡng related của v3.1: quét 0.82–0.92 **chỉ trên pilot**, tốt nhất 0.87–0.88 (macro-F1 0.831),
khóa 0.87 trong `jd_matcher_v31.py`. Kiểm chứng trên đợt 2: 0.82 → 0.570, 0.87 → 0.675, không E5 → 0.630.
Runtime v3 giữ 0.82.

| Đợt 2 giữ riêng (silver) | Macro-F1 [CI95] | R(met) | Met sai | Δ vs v3@e5 [CI95] |
|---|---|---|---|---|
| keyword | 0.440 [0.371, 0.503] | 0.60 | 21% | −0.006…+0.214 |
| matcher-v3@e5-base | 0.339 [0.252, 0.413] | 0.16 | 0% | ref |
| matcher-v3.1@e5-base (0.87) | **0.675 [0.584, 0.754]** | 0.65 | 0% | +0.227…+0.456 |

Truy xuất trên đợt 2: E5 R@1 0.800 / R@3 0.913 / MRR 0.870; BM25 0.696 / 0.817 / 0.781; hybrid RRF
0.678 / 0.896 / 0.793. **Hybrid kém E5 thuần** (pilot cũng vậy) nên không đưa vào runtime; kết quả âm
này vẫn nên báo cáo. Thử độ bền với E5: v3.1 không đổi `met` ở mọi phép biến đổi, phủ định 0/85;
bỏ dấu đổi 7.3% item nhưng chỉ giữa `partial`/`not_evidenced` vì cosine E5 nhạy với dấu — lý do
để fine-tune E5 có thêm cặp không dấu.

## Lịch đề xuất

| Tuần | Việc | Đầu ra |
|---|---|---|
| 1 | Chốt hướng dẫn, viết 8 CV pilot, hai người gán, κ, sửa hướng dẫn | κ pilot, guideline v1 |
| 2 | Viết/sinh và rà 30 CV dev và 50 CV test; gán dev | `dev.gold.json` |
| 3 | Gán test, phân xử; chạy baseline trên dev, phân tích lỗi | `test.gold.json`, `dev.eval.md` |
| 4 | Chạy test một lần cho baseline; viết chương thực nghiệm phần 1 | bảng kết quả baseline |

Bước 2 (fine-tune) dùng dev để chọn mô hình, rồi chạy test đúng một lần cho hệ cuối.

## Rủi ro và giới hạn

- Dữ liệu giả lập không đại diện cho CV thật; ghi rõ trong luận văn và báo cáo theo `origin`.
- Người gán nhãn là sinh viên, không phải chuyên viên tuyển dụng; nhãn đo "có dẫn chứng trong
  CV", không đo năng lực thật hay khả năng trúng tuyển.
- Cùng một tác giả viết case và hệ thống dễ thiên lệch; viết test trước khi xem lỗi trên dev,
  và để người thứ hai viết ít nhất một phần case test nếu có thể.
- Thiếu người gán nhãn thứ hai thì không có κ; khi đó phải ghi rõ là nhãn một người.

### Dòng liên hệ không được làm dẫn chứng (2026-12-07)

Lỗi thực tế: yêu cầu cắt cụt "software anomalies required" trích dòng ngày sinh/SĐT/email vì
cosine E5 dồn trong khoảng 0.73–0.87 (dòng liên hệ giả lập đạt 0.834 > ngưỡng 0.82, cao hơn dòng
đúng 0.809). `robustness.py` thêm phép biến đổi `contact` (chèn tên/ngày sinh/SĐT/email/link giả lập
vào đầu CV, đặt `cv.name` như Parser) và đếm item trích các dòng đó. Trên 30 CV dev với E5 thật:
tắt bộ lọc, v3 có 9 item trích nhầm và 7 item đổi kết quả; bật bộ lọc (`passage_filter.py`) còn 0/0.
Đợt 2 silver không đổi (v3@e5 0.339, v3.1@e5 0.675).

### Đợt 3 "ca khó" và ngưỡng tương đối (2026-12-07)

`scripts/bench/build_batch3.py` tạo 12 CV / 72 item (25 met, 14 partial, 33 not_evidenced) có nhiễu
thật: glyph icon, ngày sinh, SĐT, email, link, địa chỉ không nhãn, người tham chiếu, tiêu đề mục, yêu
cầu ESCO cắt cụt. Nhãn `CLAUDE` silver viết cùng lúc với case, trước khi chạy hệ thống; gold
`drafts/dev-batch3.silver.gold.json`. Giới hạn: cùng một model viết case, nhãn và luật.

`scripts/bench/calibrate_relative.py` quét `related_min_z` × `related_margin` trên pilot + đợt 2,
chọn macro-F1 cao nhất (hòa trong 0.005 thì chọn ít chặt hơn), báo một lần trên đợt 3. Kết quả
(`reports/relative-calibration.md`): v3 chọn margin ≥ 0.02 (đỉnh bên trong lưới: 0.433, margin 0.03
còn 0.405). Đợt 3: v3 0.242 → v3.0.2 0.386 [0.329, 0.431], Δ +0.062…+0.222; recall not_evidenced
0.30 → 0.97; đoạn chỉ-E5 46 → 12, đúng dòng gold 28% → 75%. v3.1 (0.87) không cần thêm điều kiện.

Luật bỏ tiêu đề mục (`is_heading`) được thêm sau khi xem lỗi của đợt 3 (trích "SKILLS", "KINH
NGHIỆM"…), nên với riêng luật này đợt 3 không còn là tập chưa nhìn. Đánh đổi: bỏ dấu làm v3.0.2 đổi
partial↔not_evidenced 18.2% (v3: 9.8%); điểm không đổi vì cả hai đều 0 điểm.
Runtime: rubric `condition-evidence-v3.0.2`, `JD_RELATED_MARGIN=0.02` (0 để tắt). Benchmark có hệ
`matcher-v3.0.2` = runtime; `matcher-v3` giữ margin tắt để so với báo cáo cũ.
