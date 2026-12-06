# Tối ưu upload → JSON — 2026-10-19

## Cập nhật: Supabase đã rollout

Người dùng đã áp migration009; probe RPC và private bucket PASS. Đã chuyển
STORAGE_PROVIDER=supabase trong `.env` Parser và Docker env (giữ credentials S3
cho lịch sử), recreate API/worker. Runtime xác nhận SupabaseStorageClient;
cả hai container healthy. Nội dung nói bị chặn/S3 bên dưới là lịch sử trước rollout.

Smoke sau chuyển: CV DOCX7.945s (upload1.145s), JD DOCX4.922s (upload1.059s),
COMPLETED/JSON có dẫn chứng và cleanup fixture PASS. Đo từ container qua storage,
Workflow RPC/broker/worker/Gemini/persistence, chưa Gateway/JWT/browser; chỉ hai mẫu,
chưa chứng minh đa số CV dưới5s. Nhãn `scope` trong script cũ vẫn ghi S3; runtime
đã kiểm tra trực tiếp là Supabase, không dùng nhãn đó để suy provider.

## Kết quả và giới hạn

**Chưa đạt phần lớn dưới5s.** Hai lượt DOCX giả lập qua storage/Workflow RPC/
RabbitMQ/Celery/Gemini/cloud persistence: **9.733s và9.137s**, cả hai có JSON và
dẫn chứng hợp lệ, cleanup thành công. Không phải cùng CV của người dùng, không
so sánh trực tiếp với21.1s; không gồm Gateway/JWT/browser. Không công bố p80/p95
từ hai mẫu. Một lần thử trước đó timeout47.997s, không tạo job; cũng được ghi nhận,
không tính là lượt trích xuất thành công. Đã bổ sung phục hồi consumer sau startup lỗi.

Lượt9.137s: upload3.318s, tạo Workflow0.546s, chờ JSON5.273s. Worker pipeline2.242s,
LLM1.836s, tải tệp bản tạm0.003s; schema0.269s và claim0.168s được đo riêng.
Lượt9.733s: worker pipeline2.349s, LLM1.847s, tải tệp0.005s. Không suy queue latency
từ JOB_AGE vì clock host/database lệch. Phần wait gồm dispatch/intake/worker/polling.

## Đã triển khai

- Cache capability schema thành công30s theo client/process; lỗi không cache.
  Quyền tài khoản, document owner, Workflow state/attempt/generation, claim,
  tombstone và finish vẫn kiểm trực tiếp trong các RPC hiện tại.
- Cache raw bytes giữa API/worker bằng SQLite transaction trong **RAM volume private**;
  TTL120s, giới hạn payload64MB, volume160MB dành thêm chỗ journal. Không chứa JSON
  AI hoặc cache kết quả theo hash. API chỉ ghi sau durable object upload;
  worker đọc sau claim hợp lệ, reference chứa owner/uploadId/hash và kiểm SHA256.
  Cache miss/hỏng/quá quota tải storage như cũ. Không gửi CV vào RabbitMQ.
- Cache được xóa sau finish thành công, khi xóa object/dedup, và sweep theo recovery.
  delete_start cloud tạo tombstone trước cache block-owner + cleanup; transaction
  chặn ghi muộn trong các instance dùng chung volume. Không ACK deletion khi cleanup
  cache lỗi. SQLite secure_delete; volume RAM không phải persistent disk/backup.
  TTL cleanup có thể trễ một recovery interval; khi service dừng, lần recovery sau
  dọn tiếp. Không xóa volume trong lúc còn job; triển khai nhiều máy dùng fallback storage.
- Client Supabase và storage không tái sử dụng socket của process cha sau fork.
- Trace upload/schema/register/filename/accept/claim/processing; chỉ log identity,
  trạng thái, thời gian, không raw text, key hoặc provider body.
- Supervisor thử lại consumer khi initial connection lỗi; coroutine gốc vẫn đóng
  kết nối, giữ ACK/claim semantics. Readiness chặn khi parse broker chưa kết nối.
- UI hai luồng vẫn theo dõi cùng job sau5s, không tải/gọi AI lại; bỏ kiểm Workflow
  sớm khi Parser đã RUNNING nhưng vẫn phát hiện sớm lỗi trước khi có job.

## Runtime và bước bị chặn

Parser API/worker/frontend đã rebuild và rollout Docker; ba service healthy,
Parser /ready200. Docker env đặt **STORAGE_PROVIDER=s3** để giữ backend đang chạy:
cloud `parser_upload_health` vẫn thiếu storageSchemes supabase. Chuyển Supabase
trước migration009 sẽ làm upload lỗi, nên chưa chuyển. Không thay .env gốc.

Cần áp `services/4.document_parser-service/migrations/202610190009_supabase_storage.sql`
vào đúng project Supabase. Agent chưa có kết nối quản trị SQL; backend secret
không tự cho phép thực thi SQL. Sau đó đổi STORAGE_PROVIDER=supabase trong
`.local/docker/env/parser.env`, chạy setup smoke theo `docs/supabase-storage.md`,
recreate API/worker rồi đo lại. Giữ biến S3 để đọc/xóa lịch sử.

Gộp RPC registration/filename, chồng lấp extraction/upload và thay đổi dispatch
Workflow chưa triển khai: phép đo hiện chỉ ra cần hoàn tất storage và đo lại trước
khi đổi transaction/ownership. Không tự bỏ durability để đạt số5s. Bộ benchmark
≥20 lượt/10 CV, browser JWT, cold/warm và10 concurrent còn **NOT_RUN/BLOCKED**;
không hứa miễn phí luôn có quota hoặc đảm bảo5s.

## Kiểm chứng và review

153 Parser pytest PASS;15 frontend unit PASS; TypeScript/Vite build PASS;
14 Playwright Parser/Matching PASS sau sửa regression phát hiện lỗi Workflow chậm.
Compose config và build images PASS. Review thủ công: owner/hash/TTL/quota,
deletion race, fork sockets, retry/ACK, no partial JSON và rollback scope.
Không sửa model/prompt/schema JSON hoặc dữ kiện để giảm thời gian.
Rollback code có image `cvision-parser:before-five-second`; tắt cache bằng bỏ
UPLOAD_CACHE_DIRECTORY; chỉ thao tác volume sau khi dừng và drain job liên quan.
