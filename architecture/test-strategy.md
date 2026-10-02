# Test Strategy — AI CV Career Advisor

## 1. Mục tiêu

Đảm bảo từng service hoạt động đúng theo `contract.md` của nó, các luồng bất đồng bộ (event) không bị mất/trùng message, và phần AI (skill matching, gap analysis) đạt chất lượng đo lường được — không chỉ "chạy không lỗi" mà còn "kết quả đúng".

## 2. Các tầng kiểm thử

| Tầng                | Phạm vi                                              | Công cụ đề xuất                     |
| ---------------------- | -------------------------------------------------------- | ---------------------------------------- |
| Unit test                | Từng thành phần trong 1 service (vd `SkillNormalizer`, `GapAnalysisRules`) | Jest (Node.js services), Pytest (Python services) |
| Contract test              | Kiểm tra request/response và event payload đúng với `contract.md` của service | Pytest + JSON Schema / Zod (Node.js)              |
| Integration test              | 1 service + dependency thật (DB, RabbitMQ) trong Docker Compose | Testcontainers / Docker Compose test env             |
| End-to-end (E2E) test            | Toàn bộ luồng qua nhiều service (upload CV → nhận kết quả → chat) | Postman/Newman hoặc script Python gọi API Gateway       |
| AI Evaluation                      | Đo chất lượng Skill Matching, Career Recommendation, Skill Gap | Tập dữ liệu test có ground truth (gán nhãn thủ công)      |

## 3. Unit test theo service

- **API Gateway:** test `JwtAuthGuard` (token hợp lệ/hết hạn/thiếu), `ResponseEnvelopeInterceptor`, route mapping.
- **Workflow Orchestrator:** test `WorkflowStateMachine` (mọi transition hợp lệ/không hợp lệ), `IdempotencyService`, `RetryPolicy` (backoff đúng thứ tự, đúng số lần).
- **Document Parser Service:** test `FileValidator` (đúng/sai định dạng, quá size), `SkillNormalizer` (alias mapping đúng — vd bộ test case ở mục 5), `DocumentNormalizer`.
- **Matcher & Gap Analysis Service:** test `MatchingEngine.score()` với input cố định (kỳ vọng đúng công thức), `GapAnalysisRules.analyze()` (đúng thứ tự ưu tiên), `BERTSemanticMatcher` (mock model, kiểm tra chỉ chạy cho skill chưa exact-match).
- **Advisor Chatbot Service:** test `ContextBuilder` (ghép đúng dữ liệu từ nhiều bảng), `ResponseGuardrails` (chặn đúng nội dung bị lọc), `LLMClient` (timeout → trả đúng fallback message).

## 4. Integration & Event test

- Dựng môi trường test bằng Docker Compose: PostgreSQL, RabbitMQ, mock AI/LLM Provider (trả response giả định có thể cấu hình delay/lỗi).
- Test theo kịch bản:
  1. Publish `cv.parse.requested` giả → assert Document Parser publish đúng `cv.parsed` với `extractedData.skills` đã chuẩn hoá.
  2. Publish `cv.parsed` giả → assert Workflow Orchestrator publish tiếp `match.requested`.
  3. Giả lập Document Parser timeout → assert Workflow Orchestrator retry đúng số lần rồi chuyển `status = failed` + publish `workflow.failed`.
  4. Publish `career.matched` giả → assert `career_recommendations`/`skill_gaps` được lưu đúng, `status = done`.

## 5. AI Evaluation (Skill Matching / Career Recommendation / Skill Gap)

| Thành phần              | Metric                            | Cách đo                                              |
| --------------------------- | ------------------------------------ | --------------------------------------------------------- |
| Skill Normalization             | Accuracy (alias → skill chuẩn)          | Bộ test case cố định, so khớp output với nhãn đúng            |
| BERT Semantic Matching             | Precision / Recall / F1                   | Tập cặp skill đã gán nhãn "match"/"không match" thủ công        |
| Matching Score / Career Recommendation | Top-1 / Top-3 / Top-5 Accuracy       | So sánh career gợi ý với career "đúng" theo ground truth (hồ sơ mẫu đã biết trước nên khớp career nào) |
| Skill Gap                            | Precision / Recall / F1                | So khớp danh sách gap dự đoán với danh sách gap thực tế của hồ sơ mẫu |

**Test case Skill Normalization/BERT gợi ý (tối thiểu):**
```
"ReactJS" ↔ "React"
"React.js" ↔ "React"
"SpringBoot" ↔ "Spring Boot"
"RESTful API" ↔ "REST API"
"My SQL" ↔ "MySQL"
```

> Ghi chú: vì model BERT cụ thể và trọng số scoring **chưa chốt** (xem ADR-004), bộ metric ở trên nên được đo lại mỗi khi đổi model/trọng số, và kết quả nên được lưu lại để so sánh qua các lần thử nghiệm (baseline embedding vs BERT-based).

## 6. End-to-end test (theo Main Business Flow)

Kịch bản chính cần cover:
1. Đăng ký/đăng nhập → nhận JWT.
2. Upload CV hợp lệ → nhận `taskId` → poll tới khi `status = done` → có `career_recommendations` + `skill_gaps`.
3. Upload CV sai định dạng → `status = failed`, `reason = CV_FILE_TYPE_NOT_SUPPORTED`.
4. Tạo phiên chat, gửi tin nhắn → nhận câu trả lời có nhắc tới skill gap thực tế của user (kiểm tra context được dùng đúng, không phải câu trả lời chung chung).
5. Chat qua WebSocket → nhận đủ các `chat.chunk` rồi `chat.done`, nội dung ghép lại khớp với bản lưu trong `chat_messages`.

## 7. Tích hợp vào CI/CD

- Unit test chạy ở mọi PR (bắt buộc pass mới merge).
- Contract test chạy khi có thay đổi trong `contract.md` hoặc code liên quan tới input/output của service đó.
- Integration/E2E test chạy trước khi deploy lên môi trường staging (không chạy ở mọi PR vì tốn thời gian khởi động Docker Compose).
- AI Evaluation chạy thủ công/theo lịch (không phải mỗi lần merge) — vì cần dữ liệu ground truth cố định để so sánh xuyên suốt các lần thử nghiệm.
