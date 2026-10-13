# Parser LLM_RESPONSE_INVALID — 2026-10-12

Nguyên nhân đã tái hiện trên tài liệu của lượt thất bại: Gemini trả finishReason STOP và JSON có học vấn/kinh nghiệm/kỹ năng/dự án nhưng không có evidence. CompactExtraction.evidence có default [] khiến schema provider không bắt buộc evidence; LlmClient lại yêu cầu dẫn chứng khi có source segments. Đây là mâu thuẫn contract, không phải JSON bị cắt hoặc model không truy cập được.

Sửa: CompactExtraction yêu cầu evidence với min_length=1; extraction_schema cho cả compact/legacy yêu cầu evidence và minItems=1, không có default rỗng. Giữ public schema, exact source validation, unknown citation rejection, sourceIds, ownership và finish/outbox hiện có. Không tạo dẫn chứng giả hoặc bỏ validator để nhận dữ liệu thiếu căn cứ.

Kiểm chứng: 107 Parser tests PASS, gồm provider contract compact/legacy và các ca dẫn chứng sai/rỗng/unknown/truncated hiện có. Gemini thực tế trên cùng tài liệu lỗi sau sửa: STOP, hai evidence, schema/source validation PASS, 23 kỹ năng. Không in/lưu nội dung CV, prompt hoặc JSON thô; diagnostic đọc trong bộ nhớ. Không áp migration hoặc tự sửa trạng thái Workflow đã failed. Đây là kiểm chứng extraction thật, chưa phải upload-to-JSON E2E và không chứng minh SLA dưới15s.

Nạp bằng scripts/start-parser.ps1 -RestartApi -RestartWorker; trên UI tạo lượt trích xuất mới vì job cũ đã FAILED. Phạm vi Logic Fix All là lỗi phản hồi/schema được cung cấp, không phải audit toàn repository. Brainstorming áp dụng đối chiếu contract trong phạm vi sửa lỗi đã được người dùng yêu cầu, không mở scope tính năng mới.
