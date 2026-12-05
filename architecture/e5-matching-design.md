# Matching CV–JD: E5-small, Docker, CPU

Trạng thái: người dùng đã xác nhận lựa chọn model/runtime. Chưa triển khai hoặc chứng minh chất lượng/latency. Ngày 2026-10-12.

## Quyết định

Service 5 dùng intfloat/multilingual-e5-small, Sentence Transformers/PyTorch CPU, Docker Linux amd64. Local Windows chạy Linux container; EC2 dùng kiến trúc tương ứng. Cố định revision model, tokenizer, dependency và image digest. Model chạy trong container, không gọi API embedding bên ngoài; tải artifact ở bước build/chuẩn bị, không tải mỗi request. Nạp một lần và warmup trước readiness.

Không cần vector database cho một cặp CV–JD. Service 4 sở hữu trích xuất/revision; 5 sở hữu matching/gap/evidence; 6 tạo gợi ý và quản lý duyệt; 2 điều phối. LLM tạo đề xuất chỉ sử dụng sự thật có dẫn chứng, hỏi bổ sung khi thiếu, không tự áp dụng.

Hiện service 5 đã có LocalBertSemanticMatcher và rule engine mức skill/career. Đổi model name đơn thuần chưa hoàn thành tính năng CV–JD: cần adapter E5 đúng prefix query:/passage:, phân đoạn theo giới hạn token, nguồn dẫn chứng, phân biệt độ liên quan với đáp ứng, ownership và phiên bản JD. ADR004 cũ chưa đủ cho yêu cầu evidence cấp đoạn; không bỏ baseline cũ hoặc dùng lại threshold 0.75 khi chưa đánh giá.

## Luồng đề xuất

Sau người dùng xác nhận dữ liệu trích xuất, nhận đúng CV/JD revision. Tách yêu cầu JD thành tiêu chí độc lập, giữ nguồn và yêu cầu bắt buộc. Chuẩn hóa alias/exact match trước; dùng embedding tìm đoạn CV liên quan. Số năm kinh nghiệm, chứng chỉ và điều kiện cụ thể kiểm tra bằng dữ liệu có bằng chứng, không suy ra từ cosine. Phân loại đáp ứng/liên quan chưa đủ/chưa thấy bằng chứng; tổng hợp theo trọng số và chính sách tiêu chí đã version hóa. Chưa chốt trọng số/ngưỡng cuối cùng; không diễn giải điểm tổng là xác suất được tuyển.

Cache embedding nếu bổ sung phải gắn owner, revision, model revision và preprocessing version; không log CV/JSON/token. Chỉnh sửa đầu vào tạo phiên bản mới; không tái dùng kết quả sai phiên bản. Lỗi model/matching báo lỗi rõ; lỗi Advisor giữ kết quả match đã commit, retry giới hạn/idempotent.

## Kế hoạch triển khai

1. Rà soát contract/schema/service 5 hiện có; bổ sung CV–JD revisions, yêu cầu, evidence, outcome và score version; thiết kế ownership/idempotency với Workflow. Giữ career_reference hiện có.
2. Tạo adapter E5 CPU: pin revision, prefix, tokenizer/chunking, normalization, batch encode, startup warmup/readiness. Benchmark artifact FP32 trước, không thêm ONNX/quantization ở bước đầu.
3. Implement requirement matching và rule scoring, kiểm tra điều kiện bắt buộc; test exact/alias, khác ngôn ngữ, negation, số năm, không đủ bằng chứng và đếm trùng tiêu chí.
4. Docker image reproducible, model artifact có checksum, dependencies khóa phiên bản; local/EC2 cùng image amd64. Giới hạn CPU threads/concurrency, đo RAM trước chọn EC2. Secrets chỉ truyền lúc chạy.
5. Tích hợp kết quả matching và Advisor: mỗi gợi ý có đoạn gốc/mới, lý do, evidence và trạng thái duyệt. Không tạo thành tích/số liệu mới; thiếu thông tin trả câu hỏi.
6. Đánh giá tập CV–JD giả lập/được phép sử dụng, gán nhãn ba mức theo requirement; chia tập theo hồ sơ/JD để tránh leakage. Báo Macro-F1, độ đúng dẫn chứng, false-positive yêu cầu bắt buộc, độ giữ sự thật của gợi ý, p50/p95/RAM/cold startup và tải đồng thời. Cùng image trên local/EC2 nhưng thời lượng có thể khác.

## Giả định và việc chưa chốt

Ưu tiên CPU, demo nhỏ; 10 người đồng thời là giả định kiểm thử cần xác nhận. Matching đo riêng với parser; không mặc định thêm matching/Advisor vào SLO parser 15s. Ngân sách EC2, timeout/p95 matching, thresholds, dataset và mức chất lượng còn mở. Chưa có benchmark model trong repo cho lựa chọn này, không hứa SLA. Nếu CPU không đủ, đo tối ưu backend hoặc tăng tài nguyên trước cân nhắc đổi model.

## Phương án khác

BGE-M3 và cross-encoder để đối chứng/nâng cấp sau benchmark; API embedding ngoài làm tăng phụ thuộc quota/network. ONNX chỉ xem xét sau baseline, phải kiểm tra sai lệch điểm. E5-small + CPU được chọn nhằm đơn giản vận hành và thống nhất local/deploy; không khẳng định là model tốt nhất cho CV–JD.

Tham khảo: https://huggingface.co/intfloat/multilingual-e5-small và https://sbert.net/docs/sentence_transformer/usage/efficiency.html.
