# Kế hoạch triển khai tiếp theo cho khóa luận

Ngày: 07/10/2026. Kế hoạch đề xuất sau khi rà soát; chưa triển khai các mục dưới đây trong nhiệm vụ soạn báo cáo. Chi tiết trình bày: [kịch bản báo cáo](thesis-periodic-report-script.md).

Mục tiêu: hoàn thiện và nghiệm thu web phân tích CV/CV+JD, tạo đề xuất có dẫn chứng để người dùng duyệt; đánh giá baseline trước khi tích hợp mô hình tinh chỉnh.

## Công việc và tiêu chí hoàn thành

- [ ] 1. Nghiệm thu login → upload → Workflow → Parser → JSON theo `LOCAL_DEMO_README.md`, với CV giả lập và dịch vụ thật. **Kiểm chứng:** browser hiển thị đúng JSON/tác vụ, lỗi không fallback mẫu; lưu điều kiện chạy và log.
- [ ] 2. Chốt hợp đồng analysis/mode/revision/attempt/evidence và bước chờ xác nhận; đồng bộ Workflow, Parser, Matcher, Gateway, UI. **Kiểm chứng:** contract khớp schema/code; có ca kết quả cũ/trùng và chuyển state. Phụ thuộc 1.
- [ ] 3. Nối Matcher cho chế độ chỉ CV với vị trí đã xác nhận và nguồn nghề đã kiểm duyệt; kiểm tra adapter DB/model/broker và attempt. **Kiểm chứng:** UI có tiêu chí, lý do và đúng bản CV; Workflow hoàn tất với worker thật. Phụ thuộc 2.
- [ ] 4. Hoàn thiện CV+JD, metadata JD, xác nhận, đối chiếu từng yêu cầu với bằng chứng. **Kiểm chứng:** JD lỗi không chuyển mode ngầm, sửa tạo revision mới; thử bốn tổ hợp Việt/Anh. Phụ thuộc 2–3.
- [ ] 5. Triển khai Advisor đề xuất/hỏi bổ sung, duyệt từng mục, lưu phiên bản và xuất một mẫu PDF. **Kiểm chứng:** đề xuất có nguồn; chưa duyệt chưa áp dụng; giữ bản gốc và xuất đúng bản. Phụ thuộc 3–4.
- [ ] 6. Chốt nguồn dữ liệu, consent, ba nhóm vị trí, nhãn và rubric; tách train/validation/test trước biến thể/bản dịch. **Kiểm chứng:** dữ liệu có quyền sử dụng, có kiểm duyệt và không rò rỉ hồ sơ/nhóm JD giữa tập. Bắt đầu sau 2.
- [ ] 7. Đánh giá baseline và thử tinh chỉnh Matcher/Editor trên cùng test set; lưu model/schema/scoring version. **Kiểm chứng:** có Macro-F1/dẫn chứng, rubric giữ sự thật và phân tích lỗi; ghi giới hạn tài nguyên. Phụ thuộc 3–6.
- [ ] 8. Nghiệm thu cuối: quyền dữ liệu, consent/xóa, timeout/restart/event trùng, prompt injection, tải 10 phiên và độ trễ. **Kiểm chứng:** số đo có điều kiện/số mẫu; báo rõ mục tiêu nào chưa đạt; demo lặp lại được. Phụ thuộc 1–7.

## Điều kiện hoàn tất

Hai chế độ chạy xuyên suốt trên dữ liệu giả lập, đầu ra gắn đúng phiên bản và được người dùng duyệt; có bằng chứng kiểm thử thật, đánh giá mô hình và giới hạn. Mục tiêu dưới 60 giây và 10 phiên là tiêu chí cần đo, chưa phải kết quả đạt được. Không áp dụng migration/cloud hoặc thay đổi secret chỉ từ kế hoạch này.
