# API Gateway (BFF) — Structure

## Kiểu kiến trúc
Theo sơ đồ C2, API Gateway là một **lớp định tuyến tập trung** (routing layer), đứng giữa Client Interface (Web/Mobile) và các service phía sau. Không có kiến trúc nội bộ nhiều lớp phức tạp như các service nghiệp vụ khác — bản chất là một reverse-proxy/router có xác thực.

## Các thành phần bên trong
- **Ingress / Router:** tiếp nhận toàn bộ REST JSON request từ Web & Mobile Client (một điểm vào duy nhất).
- **Auth Middleware:** xác thực JWT Bearer token, giải mã claims (userId, role) trước khi route tiếp.
- **Route Table:** ánh xạ path/method sang service đích:
  - `/api/v1/auth/*`, `/api/v1/users/*` → User Service
  - `/api/v1/cv/*`, `/api/v1/tasks/*` → Workflow Orchestrator
  - `/api/v1/chat/*` → Advisor Chatbot Service
- **Response Adapter:** chuẩn hoá lại response/error trả về theo format chung của hệ thống trước khi trả cho client.

## Luồng dữ liệu nội bộ
```
Web/Mobile Client --REST JSON--> API Gateway
   1) Authenticate JWT
   2) Route request theo path
   3) Forward tới service phía sau (sync request)
   4) Nhận response/task_id
API Gateway --REST JSON--> Web/Mobile Client
```

## Giao tiếp với service khác
- **manages user accounts** → User Service (sync request)
- **starts workflow** → Workflow Orchestrator (sync request, trả về ngay `task_id`)
- **provides chat advice** → Advisor Chatbot Service (sync request / có thể nâng cấp lên WebSocket cho chat REST/WebSocket theo C3 Advisor Chatbot)

Tất cả các liên kết trên đều là **sync request** (mũi tên liền nét theo legend C3), Gateway không tham gia vào các event bất đồng bộ nội bộ của Workflow Orchestrator.

## Dữ liệu liên quan
Không sở hữu bảng dữ liệu nào trong `data.sql` — Gateway stateless, không truy cập PostgreSQL.
