# Repository Guidelines

## Cấu trúc dự án

- `architecture/`: kiến trúc, giao tiếp, cơ sở dữ liệu, chiến lược kiểm thử; `ARD/` chứa các ADR.
- `services/`: các service đánh số 1–6. Giữ nguyên cách viết đường dẫn này.
- `services/3.user-service/src/`: Node.js/Express, chia thành routes, controllers, services, repositories, middlewares, config và utils. Avatar cục bộ nằm trong `uploads/`.
- `services/4.document_parser-service/app/`: Python/FastAPI, pipeline Celery, schemas, workers và tích hợp lưu trữ; `tests/` chứa kiểm thử.
- Các service 1, 2, 5, 6 hiện chủ yếu chứa `instruct/` và hợp đồng trong `architecture/`. `data.sql` là schema khái niệm, cần đối chiếu trước khi áp dụng.

## Cài đặt và chạy

Chạy lệnh trong thư mục service tương ứng; dùng Node.js 20+ và Python 3.11.

User Service:

```powershell
Set-Location services/3.user-service
npm ci
npm start
```

`npm ci` cài theo lockfile; `npm start` chạy `src/index.js`. `docker compose up --build` dựng service và Redis; cấu hình MySQL và SMTP riêng trước khi chạy.

Document Parser:

```powershell
Set-Location services/4.document_parser-service
python -m pip install -r requirements.txt
uvicorn app.main:app --port 8001
```

Chạy worker trong terminal riêng: `celery -A app.workers.parse_worker.celery_app worker --loglevel=INFO`. Hoàn tất cấu hình LLM và object storage trước khi xử lý CV.

## Quy ước mã nguồn

JavaScript dùng CommonJS, thụt lề 2 khoảng trắng, dấu chấm phẩy, tên hàm camelCase và tệp như `auth.service.js`. Python dùng 4 khoảng trắng, snake_case, lớp PascalCase và type hints. Giữ phân lớp; cập nhật hợp đồng khi đổi API hoặc event. Chưa có cấu hình lint/formatter chung.

## Kiểm thử

Trong Document Parser, chạy `python -m pytest -q`; đặt tệp `test_*.py`, hàm `test_*`. Bổ sung ca thành công, lỗi và timeout; mock dịch vụ ngoài. Chưa có ngưỡng coverage cấu hình.

User Service chưa có script `npm test`; dùng `TESTING.md` để kiểm tra health, OTP và JWT, với đường dẫn thực tế ở trên. Tham khảo `architecture/test-strategy.md` cho kiểm thử liên service.

## Commit và pull request

Lịch sử có `add: structure` và `Update data.sql`, chưa thống nhất chuẩn. Viết commit ngắn, rõ phạm vi. PR nêu mục đích, service bị ảnh hưởng, issue liên quan, lệnh kiểm tra và kết quả; kèm ảnh nếu thay đổi giao diện.

## Cấu hình và chỉ dẫn agent

Trước mỗi nhiệm vụ viết hoặc sửa code, bắt buộc đọc toàn bộ [.agents/learning/cv-jd-agent-context.md](.agents/learning/cv-jd-agent-context.md), kể cả khi bắt đầu phiên mới. Tài liệu tổng hợp scope, kiến trúc và quyết định đã chốt; đọc thêm hợp đồng service liên quan và kiểm tra code/schema thực tế. Khi người dùng đổi scope, cập nhật bản tổng hợp và `architecture/cv-jd-agent-design.md` nhất quán.

Frontend dùng React/TypeScript/Vite; đọc thêm [frontend/AGENTS.md](frontend/AGENTS.md). Nguồn thiết kế giao diện là [Stitch project 11193851809066605168](https://stitch.withgoogle.com/projects/11193851809066605168). Chỉ áp dụng bảng màu sau khi đối chiếu tài nguyên Stitch; dùng semantic tokens thống nhất, không tự chọn màu thay nguồn chưa truy cập được. Giữ phân biệt demo công khai và luồng xác thực/upload/JSON thật.

Không commit secret, `.env`, CV thật hoặc dữ liệu cá nhân. Dùng biến môi trường và giá trị mẫu; kiểm tra cấu hình Docker trước khi chạy. Agent luôn trả lời bằng tiếng Việt và ưu tiên PowerShell trên Windows.
