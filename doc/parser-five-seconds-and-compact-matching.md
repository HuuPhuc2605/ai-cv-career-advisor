# Trích xuất và matching gọn — 2026-10-15

Người dùng xác nhận mục tiêu CV/JD không quá 5 giây và thu gọn màn hình matching. Đã cập nhật code và container local frontend/parser/parser-worker; tám container CVision healthy sau triển khai.

## Kết quả

| DOCX synthetic: text extraction + Gemini | CV Anh | CV Việt | JD Anh | JD Việt |
| --- | ---: | ---: | ---: | ---: |
| Thời gian | 2,609s | 2,281s | 1,766s | 1,609s |

Các ca đạt kiểm tra kỹ năng Python/FastAPI/SQL, exact evidence và các mục CV hoặc requirements JD. Một mẫu mỗi tổ hợp; không phải p95, quality evaluation độc lập hoặc latency upload đến UI. Script `services/4.document_parser-service/scripts/benchmark_five_seconds.py` trả mã lỗi nếu quality fail hoặc vượt 5s. Metadata tại `.local/parser-five-seconds.json`, không lưu tài liệu/prompt.

Pipeline Docker/cloud thật bằng DOCX synthetic: CV **21,156s**, JD **8,625s** từ upload qua S3/Workflow RPC/outbox/RabbitMQ/worker/Gemini đến JSON persisted. Cả hai COMPLETED, dọn dữ liệu thử nghiệm thành công. **Không đạt mục tiêu 5 giây**; smoke exit1 phản ánh target fail dù extraction thành công. Chưa gồm Gateway/JWT/browser; PDF, CV dài, p95 và 10 phiên chưa đo. Chưa có baseline đối chứng cùng điều kiện để kết luận mức cải thiện latency.

Lượt CV: worker 6,757s; download 1,196s; text extraction 0,071s; LLM 4,467s; skill normalization 0,510s; commit 0,307s. Phần còn lại gồm upload/điều phối/mạng/quan sát kết quả. Có TLS handshake timeout khi Celery trả lời health inspection lúc khởi động; chưa xác định ảnh hưởng. Không coi JOB_AGE là queue latency vì clock chưa đồng bộ.

Validation: 115 Parser tests PASS, frontend build PASS. Playwright trên frontend Docker local, API fixture mock: **8 passed (49,6s), exit0**, dùng config tạm `.local/matching-verify.config.ts` và không khởi chạy Vite preview riêng. Lượt trước qua launcher Vite trên Windows đã chạy hết ca nhưng bị treo khi dọn web server, phải ngắt; lượt Docker sau xác minh hoàn tất lệnh. Ảnh desktop/mobile sáng/tối ở `.local/ui-review/matching`; đã xem mobile và browser kiểm tra không tràn ngang. Unit tests cuối dùng `-p no:cacheprovider`: 115 passed, chỉ còn warning Starlette/httpx.

## Thay đổi

- Schema LLM compact theo vai trò: CV trích lịch sử/dự án; JD trích điều kiện học vấn/kinh nghiệm thành requirements có dẫn chứng, tránh sinh lịch sử ứng viên từ JD. Adapter giữ JSON public, nguồn và exact citation validation; legacy schema không đổi. Model/token cap/timeout giữ nguyên.
- JSON nguồn gọn, không cắt text hoặc dữ kiện CV để đạt latency. Không hạ timeout 5s rồi tính lỗi nhanh là extraction thành công.
- Poll 500ms trong 5s đầu, sau đó 1200ms; request nối tiếp, giữ task identity/terminal/phục hồi lỗi.
- CV thu gọn kinh nghiệm/dự án/học vấn; chỉ mount khi mở. JD hiện ba yêu cầu đầu, mở nguồn/chỉnh sửa khi cần, xem thêm và thêm yêu cầu vẫn hoạt động. Nội dung gốc chỉ mount khi mở; UI mở rộng reset khi job đổi.
- Matching hiện năm yêu cầu, xem thêm từng nhóm năm; đổi filter reset giới hạn. Toàn bộ tiêu chí vẫn tham gia score và revision, không cắt dữ liệu gửi server. Không đổi màu.

## Logic Fix All — phạm vi có giới hạn

Đã đọc hướng dẫn phase 0–9 sau xác nhận. Thiếu `_shared/common.md` và companion methodology nên không công bố chạy đầy đủ skill, Logic Score hoặc số lần gọi methodology. Dùng tracing/tests/diff review trong phạm vi Parser và frontend matching; không audit toàn repo. Đã áp dụng hướng dẫn FastAPI/Python/plugin-management, dùng công cụ local hiện có, không cần cài plugin.

| Phát hiện theo trace | Sửa | Trạng thái |
| --- | --- | --- |
| Schema chung sinh candidate history và JD criteria | Schema theo role, public adapter tương thích | Mock + Gemini + pipeline đã kiểm tra |
| Render toàn bộ form và tới 300 thẻ kết quả | Mở theo mục, giới hạn render, giữ toàn dữ liệu | Browser đã kiểm tra |
| Poll 1200ms làm chậm nhận kết quả sớm | Poll 500ms trong 5s đầu | Luồng browser đạt |
| Upload → JSON vượt 5s | Tách phép đo và ghi target fail | Chưa giải quyết |

Vòng 1 triển khai/test; vòng 2 thu gọn thêm JD, build/render/test lại. Không phát hiện critical mới trong các đường đã kiểm tra. Cần tracing upload/Workflow/broker và đo cold/warm lặp trước khi đánh giá co-location database/storage/broker. Không tự đổi provider hoặc bỏ durability/ownership để giảm thời gian.
