# CV Builder — service 7

Kỹ năng technology được người dùng chọn và xác nhận mine/partial được đưa vào
CV như kỹ năng tự khai, giữ level technology và implementationVerified=false.
Chỉ có dependency không chứng minh đã triển khai; Gemini chỉ được liệt kê tên
kỹ năng, không biến thành kinh nghiệm/thành tích. Quy tắc này thay ghi chú loại
technology ở mô tả phiên bản đầu bên dưới. PromptVersion2 cần xem/duyệt payload mới.

Tạo CV từ bằng chứng GitHub đã xác nhận, có hoặc không có CV đầu vào. Builder sở
hữu hồ sơ/bản nháp/revision/PDF; bộ đọc GitHub vẫn tại Advisor. Không đổi Matcher.
Hợp đồng: [REST v1](../../architecture/cv-builder-api-contract.md).

## Chuẩn bị và chạy

Chẩn đoán từ root: `python scripts/cv-builder-doctor.py`. Mỗi điều kiện trả
`ready` riêng cho cấu hình, Builder RPC, Advisor004 và bucket private; không in
secret. Lỗi PGRST202 là thiếu migration, không phải lỗi thư viện tạo PDF.
Bundle SQL: `./scripts/build-cv-builder-migrations.ps1`, kết quả tại
`.local/cv-builder/cv-builder-reviewed.sql`. Sau khi áp SQL, chạy
`./scripts/start-cv-builder.ps1` để bật đúng profile API/worker và các điểm tích hợp.

1. Review và áp `services/6.advisor_chatbot-service/migrations/202610200004_builder_evidence.sql`
   sau Advisor001/002; tiếp theo `migrations/202610200001_builder.sql`. Không sửa
   migration cũ đã phát hành. Chưa có tự động áp SQL cloud.
2. Tạo bucket **private** `cv-builder-exports`, chỉ PDF, giới hạn6MB; không cấp
   policy public/authenticated trực tiếp. Backend dùng secret key qua adapter.
3. Sao chép `.env.example` thành `.env`, điền cấu hình. `CV_BUILDER_INTERNAL_KEY`
   là secret ngẫu nhiên >=32 ký tự giống Advisor; không gửi qua chat/commit.
   Chọn `CV_BUILDER_MODEL` đang khả dụng. Docker có thể dùng `ADVISOR_MODEL` hiện có.
4. Trong service: `python -m pip install -r requirements.txt`,
   `python -m pip install ../../packages`, `uvicorn app.main:app --port 8007`.
   Terminal riêng: `python -m app.worker`. Advisor phải bật App và worker GitHub.
5. Docker từ root: `./scripts/start-cv-builder.ps1`; script sinh key vào .env
   Advisor nếu thiếu, chuẩn bị Docker env, kiểm RPC chỉ đọc trước build/rollout.
   Không cần khởi động lại Parser/Matcher/Workflow. Profile `cv-builder` mặc định tắt.

## Luồng sử dụng

Đăng nhập → Tạo CV & PDF → chọn repo/đọc hoặc chọn lượt đã đọc → chọn CV confirmed
hoặc “Tôi chưa có CV” → tạo hồ sơ → kiểm từng skill/vai trò, bổ sung hồ sơ → lưu →
xem đúng JSON gửi Gemini và consent riêng → biên soạn → chỉnh sửa từng mục → lưu,
duyệt phiên bản → tạo PDF → tải. Mở lại qua danh sách hồ sơ đã lưu.

Không thu thập lại khi xem lịch sử. Thay hồ sơ/lựa chọn/nội dung vô hiệu approval;
đổi nguồn cần hồ sơ mới. Chỉ technology hoặc role unsure/notmine không tự thành
kỹ năng đã thực hiện. CV gốc còn nguyên; đoạn gốc chưa được model cite được giữ
thành mục riêng để người dùng xem/sửa/bỏ. Xác nhận không phải chứng minh năng lực.

## Xóa, lỗi và giới hạn

DELETE draft trả202/deletionPending; xem `/cv-builder/deletions/{id}` để biết đã
dọn object chưa. Xóa GitHub job, purge connection, CV nguồn hoặc account tombstone
đều dọn dữ liệu dẫn xuất Builder qua trigger do Builder sở hữu. Purge GitHub trả
deletionPending nếu còn object. Ngắt không purge giữ lịch sử, chặn sử dụng mới.

Registry chỉ giữ object key/draftId/timestamp, không giữ nội dung CV; sau xóa
storage thành công vẫn được quét lại mỗi giờ để dọn worker bị pause/upload muộn.
Worker fail sau upload đăng ký cleanup lại; crash được xử lý nhờ registry bền vững.
Đợt dọn đầu chờ180s sau purge, nhằm giảm tranh chấp lease120s/storage15s; việc dọn
không chỉ dựa vào khoảng chờ này. PDF ngoài thiết bị và dữ liệu provider không
thể thu hồi bằng thao tác xóa trong hệ thống. Chưa nghiệm thu retention provider.

Các job có input version/token/lease, tối đa3 lần claim sau crash; lỗi provider
kết thúc FAILED, không retry vô hạn. UI giữ requestId khi lỗi mạng không rõ kết
quả, cấp ID mới khi server đã xác nhận FAILED. 2 active jobs/owner; LLM35s,
Storage15s, input64KB, tối đa30 sections/40000 ký tự nội dung; chưa là SLO.
Không log CV/repo code/secret. Worker heartbeat và readiness không chứng minh
quota, chất lượng LLM hoặc cloud E2E. Không dùng dữ liệu cho training.

## Kiểm thử

`python -m pytest -q`; bổ sung `pytest`, `pypdf`, `psycopg[binary]` vào môi trường
test. Integration chỉ nhận `BUILDER_TEST_DSN` với localhost:55447 và tạo database
fixture mới, không xóa database có sẵn. Ví dụ container test riêng:

```powershell
docker run -d --name cvision-builder-test -p 127.0.0.1:55447:5432 -e POSTGRES_PASSWORD=builder_fixture_only postgres:16-alpine
$env:BUILDER_TEST_DSN='postgresql://postgres:builder_fixture_only@127.0.0.1:55447/postgres'
python -m pytest -q
```

Gateway: `npm.cmd test`; frontend: `npm.cmd test`, `npm.cmd run build`,
`npx.cmd playwright test`. Mock browser/LLM không phải cloud E2E. Nghiệm thu thật
cần GitHub App/quyền repo, migration cloud, bucket private và quota LLM.

## Renderer

ReportLab4.4.10, A4, escape toàn bộ chuỗi, không render HTML hay tải URL/ảnh/font
từ người dùng. Font NotoSans-Regular đóng gói tại app/assets cùng OFL license;
nguồn `notofonts/noto-fonts` hinted/ttf/NotoSans/NotoSans-Regular.ttf. Preview/tải
dùng cùng PDF approved; header no-store. Có thể cấu hình CV_BUILDER_FONT để test.
Thư viện/font không yêu cầu dịch vụ trả phí; việc gọi Gemini theo quota tài khoản.

## Performance update (2026-10-21)

Apply `migrations/202610210001_pdf_fast_path.sql` after the existing Builder migration and before deploying the API. It adds the owner-scoped PDF metadata/recheck and compact Builder job-status RPCs. Apply Advisor migration `services/6.advisor_chatbot-service/migrations/202610210002_github_job_status.sql` after `202610200004_builder_evidence.sql` for compact GitHub status polling. Repository listing now returns five entries and an opaque continuation cursor; the UI prefetches one next page after the initial page renders and reveals it through ?Xem th?m repo?. No permission result is cached. The PDF remains streamed through the Builder from private storage, with a source check before download and an owner/version/source recheck after download.

Advisor and Builder emit privacy-safe `request_timing` and `stage_timing` records (route templates, stage names and elapsed milliseconds only). To compute nearest-rank p50/p95 from observed Docker traffic:

```powershell
docker compose logs --no-color --since=24h advisor advisor-worker cv-builder cv-builder-worker | python scripts/cv_performance_report.py
```

The report is meaningful only after real traffic. Do not treat synthetic provider timings as GitHub/Gemini/storage SLO evidence.



## Performance SLO follow-up (2026-10-21)

See doc/github-cv-builder-performance-audit-2026-10-21.md. The implementation caps collection at 22 seconds and up to six total GitHub reads across three selected repositories. Gemini, live-source, private-storage and Builder DB timeouts are 12, 5, 6 and 5 seconds. Advisor/Builder logs use workflow_id and include queue wait; python scripts/cv_performance_report.py calculates end-to-end p50/p95 after enough successful live traffic. Apply Advisor 202610210003_queue_age.sql and Builder 202610210002_queue_age.sql along with the previously required job-status/PDF migrations before rebuilding/restarting dvisor, dvisor-worker, cv-builder and cv-builder-worker. No end-to-end 30s SLO has been established until real-repository p95 is measured.

## PDF delivery and deletion update (2026-10-21)

Migration `202610210004_hard_delete_drafts.sql` must be applied to the same Supabase database after the Builder base migration, followed by `202610270001_export_approved_snapshot.sql`. It keeps a deleted draft tombstone only while private PDF cleanup is pending, then physically deletes the row. Deleting a GitHub job physically deletes that job and database triggers purge dependent CV drafts and chat context. The API has a source-checked fallback for PDF metadata when `202610210001_pdf_fast_path.sql` is missing; deploy that migration as the preferred path. The export-snapshot migration is required so already-approved legacy CVs can render from their owner-bound revision even when the current source is unavailable or uses the newer profile schema. Rebuild/restart the CV Builder API and worker after applying migration and code changes.

GitHub history supports selected and all-run deletion through `DELETE /cv-builder/github-jobs`; selected IDs are limited to 500. It calls Advisor's `advisor_github_delete_jobs` RPC with the authenticated owner and invalidates bootstrap cache only after success. Apply Advisor migration `202610210004_github_bulk_delete.sql` before deploying the Builder API. Repo findings in the UI are grouped by repository/commit and show concise status badges; this display enrichment is read-only and is not added to the LLM payload.

## Infographic PDF and progressive list loading (2026-10-21)

Repository lists contain five visible items initially. Other GitHub and CV pages load in the background and are revealed page-by-page using “Xem thêm”. Contact is optional; only name and target role are needed for generation. Existing CV revisions are copied into a new Builder draft and are never overwritten. The approved PDF uses a two-column A4 infographic with categorized skills, user-entered language proficiency, contact details, project links and editable factual descriptions. The per-skill month estimate counts distinct months in dated commit/PR references within the collector limit; it is not a work-experience estimate.
