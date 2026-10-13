# Parser LLM_UNAVAILABLE — 2026-10-12

Phạm vi: lỗi Parser do Gemini 404 và retry liên quan; không audit toàn repository hoặc triển khai AgentFlow/Kanban. Không gửi CV thật để thử, không in API key/provider body.

## Nguyên nhân

Log worker cho thấy download và extraction thành công, generateContent trả HTTP404. Probe cùng key: GET metadata model trả200, nhưng POST generateContent 404 với nguyên nhân model 2.5 Flash-Lite không còn khả dụng cho người dùng mới. ListModels không chứng minh quyền generateContent. Tài liệu Google: https://ai.google.dev/gemini-api/docs/models/gemini-2.5-flash-lite.md.

## Sửa

- Đổi duy nhất GOOGLE_AI_MODEL trong .env local sang gemini-3.1-flash-lite; giữ key và endpoint. Đồng bộ default config và .env.example cho tài khoản mới. Không commit .env.
- HTTP404 phân loại LLM_MODEL_UNAVAILABLE, không retry nội bộ. Workflow xử lý reason này như lỗi permanent, dùng state/history hiện có để dừng retry nghiệp vụ; không đổi schema database.
- Frontend có thông báo tiếng Việt yêu cầu cập nhật model, không chỉ hiện mã lỗi.
- Khởi động lại Workflow, Parser API và worker để nạp cấu hình/code.

## Kiểm chứng và giới hạn

Gemini3.1 Flash-Lite generateContent với schema thật thành công; extraction qua LlmClient trên văn bản tổng hợp vượt schema/dẫn chứng, nhận hai kỹ năng. Lượt kiểm chứng này15,92s nên chưa đạt mục tiêu dưới15s; không coi là upload-to-JSON E2E hoặc benchmark p95. Không chứng minh quota cao hơn/billing Paid của project mới.

105 Parser tests PASS (thêm regression HTTP404 permanent/private-body), Workflow31 PASS/3 SKIPPED; frontend build và browser tests kiểm tra riêng. Gemini3.1 Flash-Lite là model stable hỗ trợ structured output theo https://ai.google.dev/gemini-api/docs/models/gemini-3.1-flash-lite.
