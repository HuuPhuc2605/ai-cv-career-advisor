# Parser — Supabase Storage

## Rollout đã hoàn tất — 2026-10-19

Người dùng đã áp migration009. Probe capability RPC/private bucket và synthetic
upload/download/delete PASS. Local `.env` và Docker env đã dùng STORAGE_PROVIDER=supabase;
API/worker recreate và healthy, runtime SupabaseStorageClient đã xác nhận.
Smoke CV DOCX7.945s/JD DOCX4.922s, JSON có dẫn chứng/cleanup PASS; chưa browser
hoặc p80. Các ghi chú chưa migration/chưa rollout ở cuối là lịch sử trước cập nhật này.

Ngày 2026-10-19: tệp upload mới dùng Supabase Storage REST, bucket private
`parser-documents`. Metadata dùng `supabase://parser-documents/cv/{owner}/{uploadId}/{sha256}.{ext}`;
đây là tham chiếu nội bộ, không phải URL công khai. API/JWT/owner/revision và
event không đổi; Workflow tiếp tục chuyển nguyên `fileUrl` từ metadata đã kiểm tra.

## Chuyển runtime

1. Áp `../migrations/202610190009_supabase_storage.sql` trong SQL Editor của
   project Supabase hiện tại. Migration giữ nguyên owner/tombstone/idempotency
   và thêm hỗ trợ tham chiếu Supabase; không thay đổi bản ghi hoặc di chuyển tệp cũ.
2. Cấu hình trong `.env` của Parser và `.local/docker/env/parser.env` của Docker:

   ```dotenv
   STORAGE_PROVIDER=supabase
   SUPABASE_STORAGE_BUCKET=parser-documents
   STORAGE_TIMEOUT_SECONDS=15
   ```

   Dùng lại `SUPABASE_URL` và backend `SUPABASE_SECRET_KEY`; không gửi key ra frontend.
   Giữ các biến S3 cũ để đọc/xóa tài liệu lịch sử. Không xóa bucket S3.
3. Từ thư mục service, kiểm tra trước rollout:

   ```powershell
   python scripts/setup_supabase_storage.py --env-file ../../.local/docker/env/parser.env --provision --smoke
   ```

   Script chỉ tạo bucket khi chưa tồn tại, từ chối bucket public, thử upload/download
   bằng bytes giả lập rồi xóa fixture; kiểm tra capability RPC. Không tự chạy SQL.
4. Khi script exit 0, từ root chạy:

   ```powershell
   docker compose build parser parser-worker
   docker compose up -d --no-deps parser-worker parser
   docker compose ps
   ```

5. Thử upload CV/JD giả lập qua giao diện, kiểm tra JSON, lịch sử và xóa.
   `STORAGE_PROVIDER=s3` quay lại upload S3 nhưng không đọc được tệp Supabase mới;
   tránh rollback sau khi có upload mới nếu chưa lập kế hoạch tương thích.

## Quyền và giới hạn

Bucket private, tối đa 10 MB, PDF/DOCX. Chỉ backend dùng secret/service_role;
không cần cấp policy trực tiếp cho anon/authenticated. Server kiểm tra chủ sở hữu
trước truy cập. Adapter không theo redirect, không nhận URL tùy ý và giới hạn bytes
download kể cả thiếu Content-Length. Key do backend tạo, không lấy tên file người dùng.
Upload kiểm tra bucket private trước ghi. Tham chiếu S3 cũ được xử lý bằng adapter
S3 allowlist cũ khởi tạo khi cần, không sao chép hoặc xóa hàng loạt.

## Kiểm chứng

145 pytest PASS (16 storage mới), bao gồm storage success/error/timeout/public bucket/
oversize/source restrictions/legacy read-delete. Cloud private bucket provisioned;
fixture transport upload 0.547s, download 0.906/0.547/0.516s, cleanup PASS.
Đây là tệp giả lập nhỏ, đo từ host; không phải benchmark Docker upload-to-JSON/p95.
RPC cloud báo chưa có capability Supabase: migration009 chưa áp, runtime chưa rollout.

REST/auth tham chiếu tài liệu chính thức:
https://supabase.com/docs/guides/storage/management/download-objects
https://supabase.com/docs/guides/storage/security/access-control

Docker image cvision-parser:supabase-storage build PASS. Synthetic private Storage
upload/download/delete from Docker PASS (download + delete 1.376s). SQL and PLpgSQL
syntax validated with pglast; database function execution after migration NOT_RUN.
Code review checked source policy, private bucket, bounded reads, error mapping,
legacy cleanup and migration ordering.
