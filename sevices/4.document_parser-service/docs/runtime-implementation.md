# Runtime Parser — 2026-10-07

Cập nhật persistence đã được người dùng xác nhận: runtime dùng Supabase Data API/PostgREST + RPC cùng project Service 2/3; [setup hiện tại](supabase-setup.md) thay thế các ghi chú DSN/SQLAlchemy trước đây. Data API metadata đã kết nối được; năm bảng parser_* chưa có, RPC health 404/PGRST202. Cần review/ap dụng migration 001 + 002; agent chưa chạy DDL cloud.

## Đã triển khai

Luồng CV: DIRECT `document_parsing` → validate event/owner/source/attempt bằng metadata `cvs` và `workflows` → commit `parser_jobs` trước ACK → recovery dispatcher → Celery claim lease → tải object giới hạn → signature/PDF/DOCX/source segments → LLM JSON/evidence → normalize giữ unknown skills → transaction `cv_analyses` + job result + `parser_outbox` → publisher confirm → Workflow. Listener Workflow bỏ result có attempt cũ.

Ngân sách retry được lưu trong job, không mất khi worker khởi động lại. Job terminal không chạy lại; lease hết hạn cho phép phục hồi. Consumer message sai được quarantine bằng mã lỗi đã bỏ nội dung; không requeue vô hạn. Cache hash xuyên owner bị tắt; chưa có cache theo model/catalog version, ưu tiên tính đúng trước tối ưu.

Schema extraction có projects, experience description/achievements, language, requirements JD, source segments và quote evidence. DOCX đọc cả bảng, PDF giữ page location; không OCR. Validator kiểm signature/rỗng/kích thước/ZIP; storage chỉ chấp nhận bucket đã cho phép và key hoặc `s3://bucket/key`. HTTP/signed URL hiện bị từ chối; chuẩn hóa `cvs.file_url` sang object reference trước chạy tích hợp. Runtime đọc object đã đăng ký trong storage, không tải từ Internet rồi upload bản thứ hai.

API internal yêu cầu `X-Internal-Token`; đọc job/result theo CV. Retry trả 409 và yêu cầu đi qua Workflow có attempt đúng. API `/documents` dùng Supabase JWKS JWT ES256/RS256, kiểm issuer/audience/expiry và owner. Có đọc kết quả, tạo revision hiệu chỉnh bất biến theo parent và xác nhận revision; chưa kết nối xác nhận này vào state machine Workflow/Gateway/frontend.

Deletion consumer nghe TOPIC `workflow-exchange`, `account.deletion.requested`; tombstone và account lock chặn commit/claim/relay sau xóa. Xóa object+Parser result/revisions/jobs trước ACK. DB và object storage không atomic: deletion retry idempotent; nếu FK từ service khác chặn xóa `cvs` thì chưa ACK thành công, cần workflow deletion coordination. Không xóa tombstone tự động. Runtime hiện không upload mới nên không có race worker upload tạo lại object.

Liveness `/health`; readiness `/ready` kiểm background tasks, schema DB, kết nối broker và worker ping. Không gọi LLM tốn quota trong health. Log runtime chỉ job/error type, không exception text/provider prompt/URL.

## Chuẩn bị môi trường

1. Cấu hình `SUPABASE_URL`, `SUPABASE_SECRET_KEY`, `SUPABASE_TIMEOUT_MS`; không dùng `DATABASE_URL` cho runtime. Đã xác minh schema metadata qua Data API thật; xem setup Supabase.
2. Review và áp dụng lần lượt `migrations/202610070001_parser_runtime.sql`, `migrations/202610070002_supabase_rpc.sql`. **Chưa áp dụng cloud.** Năm bảng bật RLS; RPC SECURITY DEFINER chỉ service_role execute. Không cấp quyền anon/authenticated, không dùng publishable key cho backend RPC.
3. Metadata thật đã xác minh id/user_id/cv_id varchar; identity UUID Supabase là giá trị chuỗi, không đổi kiểu cột. cvs có deleted_at; workflows có retry_count/state/deleted_at; cv_analyses có status default PENDING; skills không có normalized_name. RPC skill lookup theo name, finish giữ default status legacy. Không tự sửa schema từ data.sql.
4. Giữ `RABBITMQ_EXCHANGE=document_parsing`; queue/binding Workflow đã cấu hình. S3 reference phải đúng bucket metadata, quyền GetObject/DeleteObject; source object phải đã upload. Bucket bổ sung khai báo `ALLOWED_S3_BUCKETS` dạng JSON array.
5. Thêm `INTERNAL_API_TOKEN` riêng nếu gọi API internal. SUPABASE_URL/SECRET_KEY bắt buộc cho cả event persistence, URL dùng chung JWT verification. API internal fail closed 503 nếu thiếu token. Không gửi key/token vào chat hoặc commit `.env`.

Trong thư mục Service 4:

```powershell
python -m pip install -r requirements.txt
docker compose config --quiet
docker compose up --build
```

Compose chạy API + worker concurrency 2; dùng DB/broker/S3/Gemini bên ngoài từ env. Recovery và outbox relay chạy trong API; không cần Redis result backend, job/results nằm trong PostgreSQL. Không chạy nhiều API khi chưa đo queue dispatch/replay; worker lease vẫn bảo vệ duplicate. Chưa build/run Docker trong lượt này; compose config đã kiểm tra.

Chạy dev API: `python -m uvicorn app.main:app --port 8001`; worker entrypoint: `celery -A app.workers.parse_worker.celery_app worker --loglevel=INFO`. Dùng Linux/container cho worker; chưa kiểm chứng Windows Celery runtime.

## API hiện có

| Method/path | Identity | Hành vi |
| --- | --- | --- |
| GET `/health` | Công khai | Process live |
| GET `/ready` | Công khai | 503 khi schema/broker/worker/background không sẵn sàng |
| GET `/internal/parse/{cv_id}` | X-Internal-Token | Job/result mới nhất |
| POST `/internal/parse/{cv_id}/retry` | X-Internal-Token | 409; retry qua Workflow |
| GET `/documents/{cv_id}` | Bearer JWT | Kết quả của owner, 404 khi không thuộc owner |
| POST `/documents/{cv_id}/revisions` | Bearer JWT | Body parentId và data theo extraction schema; 201 revisionId |
| POST `/documents/revisions/{revision_id}/confirm` | Bearer JWT | Xác nhận đúng revision, 409 nếu đã có bản mới |

API chưa có public upload/register hoặc route Gateway. Luồng event sử dụng metadata/object hiện có, không tự tạo `cvs` hoặc FK tài khoản legacy. Đây là phần cần phối hợp với Gateway và schema ownership.

## Kiểm chứng và giới hạn

Parser: 48 kiểm thử local đạt, gồm 34 ca component/reference SQLite trước đó và 14 ca HTTP mock Supabase adapter. Hai migration qua kiểm tra PostgreSQL/PLpgSQL syntax. SQLite/mock không chứng minh locking/RPC PostgreSQL thật. Workflow build/tests trước đó đạt: 22 ca, 2 AWS skipped, không failure/error.

Chưa có E2E DB/RabbitMQ/S3/Gemini hoặc phép đo 10 phiên. Không tuyên bố các ca V01–V22 đầy đủ PASS. Broker confirm/unroutable, PostgreSQL concurrent locking, deletion FK và provider quota cần integration thật.

Phần kế hoạch còn mở: JD có extractor/schema nhưng chưa có document metadata riêng và điều phối JD end-to-end; confirmation API chưa nối Workflow chờ xác nhận; Gateway/Matcher phải đọc exact revision; public upload/register và cache version chưa triển khai. Giữ các phần này chưa hoàn tất trong kế hoạch, không coi kết nối CV v1 là hoàn thiện toàn scope CV/JD.
