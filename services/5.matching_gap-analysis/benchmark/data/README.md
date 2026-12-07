# Dữ liệu benchmark CV–JD

Định dạng và quy trình: [../../docs/benchmark-plan.md](../../docs/benchmark-plan.md).

| File | Trạng thái |
|---|---|
| `example.cases.json` | 2 case minh họa định dạng, dùng cho unit test; không dùng để báo cáo |
| `dev.cases.json` | Pilot: 8 case, 57 yêu cầu; **chưa rà soát, chưa gán nhãn** |
| `../drafts/dev-batch2.cases.json` | 22 case dev còn lại, 138 yêu cầu; nháp, chỉ gộp vào `dev.cases.json` sau khi pilot đạt κ và chốt hướng dẫn |
| `../drafts/dev-batch3.cases.json` | 12 case "ca khó" (CV có nhiễu, yêu cầu mơ hồ/không có), 72 yêu cầu; sinh bằng `scripts/bench/build_batch3.py`, giữ riêng để kiểm tra ngưỡng tương đối |
| `annotations/` | Nhãn từng người (`<split>.<annotator>.jsonl`), tạo bằng `annotate.py`; một người gán thì `A1` + bản gán lại `A1R` |
| `<split>.gold.json` | Do `agreement.py` tạo; không sửa tay |
| `dev.silver.gold.json`, `../drafts/dev-batch2.silver.gold.json`, `../drafts/dev-batch3.silver.gold.json` | Gold **silver** từ nhãn `CLAUDE` (`agreement.py --silver`); chỉ để định hướng, không báo cáo như nhãn người |

## Nguồn gốc pilot (`dev.cases.json`, v0.1)

- Soạn ngày 2026-12-06 bằng Claude (Claude Code), `origin: synthetic-llm`. Toàn bộ là nhân vật
  và công ty hư cấu ("Ứng viên B", "công ty Y"); không có CV thật hay dữ liệu cá nhân.
- Dàn ý: 8 lĩnh vực (backend, frontend, data, mobile, devops, QA, full-stack, AI), mỗi CV 8–14 dòng,
  3 vi / 3 en / 2 mixed (CV và JD khác ngôn ngữ), 7–8 yêu cầu mỗi JD. Mỗi case cài sẵn ca khó:
  suy luận công nghệ, phủ định, ý định học, số năm thiếu hoặc không nêu, bằng đang học, AND thiếu vế.
- Mô hình **không** gán nhãn. Tác giả cần đọc lại từng case, sửa hoặc bỏ trước khi gán nhãn.
  Sửa case sau khi đã gán nhãn thì `agreement.py` sẽ báo item cần gán lại.
- Đợt 2 (cùng ngày, cùng cách soạn) mở rộng sang .NET, Go, PHP, Django, Angular, Vue, React Native,
  Android, iOS, data engineering, BI, MLOps, bảo mật, nhúng, game, BA và Azure. Sau gộp: 30 CV,
  195 yêu cầu, 12 vi / 13 en / 5 mixed. Pilot sửa một yêu cầu (đổi "Tiếng Anh đọc hiểu tài liệu
  kỹ thuật" thành "Đóng gói ứng dụng bằng Docker") vì yêu cầu cũ không có dòng dẫn chứng.
- `skills` của CV và JD mô phỏng đầu ra Parser đã duyệt (danh sách công nghệ xuất hiện trong văn bản).
