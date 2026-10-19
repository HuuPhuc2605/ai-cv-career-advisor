# Kế hoạch upload → JSON khoảng 5 giây

Ngày 2026-10-19. **Đã được duyệt triển khai; đã làm một phần, chưa đạt SLO5s.** Người dùng đã chấp nhận mục tiêu phần lớn khoảng 5 giây và xử lý nền cho lượt chậm.

## Phạm vi và tiêu chí

Sinh viên IT; giữ JSON đầy đủ, nguồn/dẫn chứng, xác thực, ownership, revision và xóa. Không OCR, không thêm dịch vụ trả phí hoặc đổi model trong đợt đầu. Tái sử dụng Docker, Supabase, RabbitMQ/Celery và Gemini đang có; miễn phí nghĩa là không phát sinh dịch vụ trả phí, vẫn phụ thuộc quota hiện có. Nhóm tự vận hành, chưa yêu cầu 24/7.

**Giả định đo đề xuất:** CV PDF có lớp chữ/DOCX 1–2 trang, ≤1 MB; một lượt hoạt động, dịch vụ đã sẵn sàng. “Phần lớn” tạm định nghĩa ≥80% lượt thành công có JSON hiển thị trong ≤5 giây; báo riêng tỷ lệ thành công trên toàn bộ lượt hợp lệ. Tệp tới 10 MB vẫn được hỗ trợ, không đưa vào nhóm mục tiêu này. Đo thêm cold start và 10 lượt đồng thời riêng, không hứa cùng SLO. Không loại mẫu chậm/lỗi khỏi báo cáo.

Đồng hồ bắt đầu khi người dùng bấm trích xuất, kết thúc khi JSON đã lưu và được render. Quá 5 giây vẫn tiếp tục cùng job, không tạo lượt AI thứ hai. Mốc 5 giây là mục tiêu trải nghiệm, không phải timeout hoặc cam kết SLA.

## Lựa chọn kỹ thuật

**Ưu tiên:** giảm round trip, Supabase Storage và bản tạm dùng chung API/worker, giữ Workflow/claim/outbox làm nguồn sự thật. So với chỉ đổi storage, cách này giảm thêm lần tải lại; đổi lại phải quản lý bản tạm. Parse hoàn toàn trong request trước khi lưu có thể nhanh hơn nhưng tăng rủi ro mất job, gọi AI trùng và chi phí quota; chưa chọn. SSE/long-poll chỉ thêm nếu đo thấy nhận kết quả là nút thắt.

## Công việc theo thứ tự

- [ ] **1. Đo baseline đúng lượt:** thêm trace upload/storage/register/Workflow/outbox/accept/claim/LLM/commit/read/render tại `document_upload.py`, `parse_worker.py`, Workflow và `LiveParserPanel.tsx`. **Đạt khi:** có breakdown cùng task, dùng monotonic/User Timing; không suy queue latency từ `JOB_AGE`, không log tài liệu/key.
- [ ] **2. Hoàn tất Supabase:** kiểm capability migration009, bucket private, deploy đồng bộ API/worker theo `docs/supabase-storage.md`. **Đạt khi:** upload CV/JD giả lập, đọc JSON, xóa và đọc S3 lịch sử đều đạt; ghi baseline trước/sau cùng fixture.
- [ ] **3. Giảm HTTP lặp:** kiểm schema khi startup/TTL có giới hạn, reuse client/connection theo process, kết hợp RPC metadata/filename khi an toàn; rà soát gọi mạng nối tiếp ở claim/read. **Đạt khi:** đo giảm round trip; quyền/trạng thái tài khoản/tombstone vẫn kiểm trực tiếp, không cache quyền để tăng tốc.
- [ ] **4. Tránh tải lại trên máy Docker:** thêm volume tạm chỉ API/worker truy cập; ghi atomic bytes đã validate, khóa owner/document/hash; worker chỉ đọc sau claim hợp lệ, xác minh hash, cache miss thì dùng Supabase. Có TTL/quota, dọn sau finish/xóa và fencing chống upload/job muộn. **Đạt khi:** cache hit không GET storage; sai owner/hash bị chặn; restart/cache miss vẫn hoàn tất.
- [ ] **5. Chồng lấp phần an toàn:** trích chữ từ bytes đã validate đồng thời lưu Supabase, tái sử dụng nguồn theo hash/schema khi có lợi. Chỉ gọi AI sau durable upload và job được nhận hợp lệ; không đưa CV vào broker. **Đạt khi:** nguồn/dẫn chứng không đổi; storage lỗi không báo thành công; không tạo hai lượt AI khi retry/replay.
- [ ] **6. Rút ngắn điều phối có điều kiện:** từ trace bước1, tối ưu relay/publish confirm đang có, gộp thao tác DB cùng owner và loại kiểm tra lặp. **Đạt khi:** không bỏ durable intake, Workflow attempt/generation, lease hoặc atomic result/outbox. Nếu overhead tối thiểu vẫn vượt ngân sách, báo mục tiêu chưa khả thi trước khi đề xuất đổi kiến trúc lớn.
- [ ] **7. Nhận kết quả và UX:** cập nhật cả `LiveParserPanel.tsx` và `useDocumentInput.ts`; trạng thái thật, tiếp tục nền sau5s và mở lại theo job. Chỉ chọn long-poll/SSE nếu tốt hơn polling sau đo; kiểm auth/reconnect/timeout Gateway. **Đạt khi:** UI nhận kết quả đã commit, không JSON một phần giả hoàn tất, không retry AI do ngắt kết nối.
- [ ] **8. Kiểm chứng cuối:** Parser `python -B -m pytest -q`; Workflow/Gateway tests nếu sửa; frontend `npm run typecheck`, `npm test`, `npm run build` và browser tests liên quan. Benchmark thật qua Gateway/JWT/browser trên ≥20 lượt, ≥10 CV giả lập khác nhau Việt/Anh/PDF/DOCX, có thể chia đợt theo quota. **Đạt khi:** báo p50/p80/p95, tỷ lệ≤5s, success/quota/error, cold/warm/10 concurrent riêng; kiểm retry/crash/replay/xóa và chất lượng dẫn chứng. Hết quota → NOT_RUN, không coi lỗi nhanh là đạt.

**Đường găng:** 1 → 2 → 3 → 4 → 5 → 6 → 7 → 8. Mỗi mục là gói việc cần chia nhỏ theo seam khi triển khai; không phải cam kết hoàn thành trong vài phút. Chỉ rollout sau kiểm thử, capability/migration và phương án quay lại đã xác minh.

## Nhật ký quyết định

- Đã chốt: phần lớn khoảng5s, miễn phí, lượt chậm tiếp tục nền; thay yêu cầu mọi lượt dưới5s để phù hợp quota/độ trễ biến động.
- Đã duyệt triển khai: SLO p80≤5s cho CV ngắn lúc ít tải; bản tạm giữ quyền và durability.
- Giữ chất lượng và durability thay vì cắt dữ liệu, trả trước commit hoặc hạ timeout5s. AI gần nhất3,34s nên ngân sách còn rất hẹp; tối ưu chỉ được xác nhận bằng đo thật.

## Tiến độ thực tế

Đã triển khai cache raw RAM/API-worker, schema TTL, trace Parser, client theo process, supervisor consumer và UX cùng job sau5s.153 Parser/15 frontend/14 browser tests đạt. Hai smoke cloud DOCX9.733/9.137s, chưa browser/p80. Supabase rollout bị chặn migration009; bước2/5/6 và nghiệm thu tổng thể chưa hoàn tất. Chi tiết: [báo cáo](doc/parser-five-second-implementation.md).
