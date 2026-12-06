# Vận hành lịch sử CV/JD và matching

Phạm vi: lịch sử tài liệu, job trích xuất và kết quả matching theo task; không chạy AI khi mở lại. Parser/Matcher dùng dữ liệu đã lưu, không có service lịch sử riêng.

## Rollout

1. Review rồi chạy SQL trong Supabase SQL Editor, đúng thứ tự:
   - `services/4.document_parser-service/migrations/202610150007_history.sql`
   - `services/5.matching_gap-analysis/migrations/202610150004_history.sql`
2. Probe RPC history bằng owner thử nghiệm: trả items rỗng thay vì PGRST202. Không dùng owner thật hoặc in JSON tài liệu.
3. Chạy `powershell -File scripts/deploy-history.ps1` từ root: probe migrations trước, build/deploy Parser API/worker, Matcher, Gateway rồi frontend. Script dừng nếu schema thiếu. Matcher dùng `Dockerfile.history` overlay trên image cũ, chỉ thêm API/cursor, giữ core model đã deploy. Parser readiness chỉ yêu cầu schema upload cốt lõi. Khi thiếu đúng RPC lịch sử (404/PGRST202), upload vẫn thành công và bỏ qua tên hiển thị kèm cảnh báo không chứa dữ liệu cá nhân; các lỗi DB khác vẫn trả lỗi. API lịch sử trả503 cho đến khi áp migration007. Tên gốc của lượt upload trong giai đoạn này không được khôi phục tự động.
4. Mở Lịch sử sau đăng nhập; tài liệu cũ có tên thay thế theo loại/ID vì trước đây không lưu tên gốc. Không đổi hoặc suy đoán tên file cũ. Upload mới lưu display filename một lần; cùng hash replay/dedup giữ tên đầu tiên.

## Kiểm chứng

- `python scripts/verify-history-local.py`: chỉ chạy trên container `cvision-history-db`, database/user `history_test`, dữ liệu synthetic, kiểm schema/owner/cursor timestamp trùng/revision/exact job/frozen superseded/deletion/grant.
- Parser: `python -m pytest -q -p no:cacheprovider`; Matcher cùng lệnh; Gateway `npm.cmd test`; frontend `npm.cmd run build`, `npm.cmd test`, Playwright history/matching/parser.
- Browser fixture mock chứng minh thao tác đọc không POST AI/workflow và nạp lại confirmed CV không tạo revision; không chứng minh cloud integration/latency.

## Chính sách và giới hạn

Giữ dữ liệu qua đăng xuất, owner riêng, không localStorage CV/token, không tự hết hạn/training. Danh sách không tải toàn JSON, paging keyset20 tối đa50. Mở extraction cũ đọc jobId exact, hiển thị result gốc; tiếp tục dùng latest saved revision tách riêng. Match dùng CV revision đã tham chiếu để validate evidence; không áp result cũ sang revision mới. Nếu superseded thì chỉ xem; thay đầu vào qua luồng mới.

Lượt matching liệt kê theo task; retries kỹ thuật dùng kho hiện tại (có thể overwrite attempt cùng task), không khẳng định khôi phục score từng retry. S3 file gốc không được public/download qua lịch sử. Chưa xóa lẻ lịch sử; xóa tài khoản/tombstone hiện có chặn đọc và dọn dữ liệu như ownership từng service. Chưa benchmark p95/10 phiên hoặc cam kết1s. Tiêu chí nghề/history không đổi model đã deploy hoặc rollout accuracy-v3 chưa được duyệt.
