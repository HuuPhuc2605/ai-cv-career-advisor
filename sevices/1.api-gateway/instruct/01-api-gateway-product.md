# API Gateway (BFF) — Product

## Vai trò trong hệ thống
API Gateway là **cổng vào duy nhất** (single entry point) cho toàn bộ client (Web, Mobile) khi giao tiếp với hệ thống AI CV Career Advisor. Đây là lớp BFF (Backend for Frontend), không chứa nghiệp vụ, chỉ xác thực, định tuyến và tổng hợp response theo một chuẩn thống nhất.

## Người dùng / bên gọi
- Web Client, Mobile Client (người dùng cuối — ứng viên tìm việc)
- Admin (theo C2, cùng đi qua Gateway để quản trị)

## Nghiệp vụ chính (theo Business Flow)
1. Nhận request từ Web/Mobile (Login, Register, Upload CV, View Analysis, Chat AI…).
2. Authenticate JWT — xác thực người gọi trước khi cho đi tiếp vào hệ thống.
3. Route request đến đúng service phía sau:
   - Quản lý tài khoản / hồ sơ → User Service
   - Upload CV, theo dõi tiến trình phân tích → Workflow Orchestrator
   - Hỏi đáp / tư vấn nghề nghiệp → Advisor Chatbot Service
4. Trả response (hoặc `task_id` cho các nghiệp vụ bất đồng bộ như phân tích CV) về lại cho client theo đúng format response chuẩn của hệ thống (`success/data/meta` hoặc `success/error`).

## Input / Output nghiệp vụ
- **Input:** REST request từ client (kèm JWT Bearer token, trừ các endpoint public như login/register).
- **Output:** Response JSON đã chuẩn hoá, hoặc `task_id` để client tiếp tục poll/nhận sự kiện tiến trình từ Workflow Orchestrator.

## Không thuộc phạm vi (Out of scope)
- Không thực hiện logic nghiệp vụ (parse CV, matching, chat AI…) — chỉ điều phối.
- Không lưu trữ dữ liệu nghiệp vụ, không truy cập PostgreSQL trực tiếp.
