# Kế hoạch tinh gọn chức năng và tái cấu trúc hệ thống

Ngày: 2026-10-27  
Trạng thái: Đã duyệt phương án, chưa triển khai  
Phạm vi: Frontend information architecture, frontend orchestration, service boundaries và kế hoạch kiểm thử

## 1. Mục tiêu

Tổ chức lại trải nghiệm CVision AI thành một quy trình dễ hiểu hơn nhưng giữ nguyên nghiệp vụ, API, ownership, dữ liệu cũ, revision, evidence, approval và PDF đã xuất. Đợt đầu ưu tiên thay đổi navigation và frontend orchestration; không viết lại backend và không xóa dữ liệu.

## 2. Understanding summary

- Người dùng chính là ứng viên sử dụng CV, đối chiếu CV–JD, GitHub evidence, tư vấn AI và xuất CV PDF.
- Luồng cốt lõi là: nguồn CV/JD → xác nhận revision → đối chiếu/bằng chứng → biên soạn CV → duyệt → xuất PDF.
- Parser sở hữu CV/JD revision; Matcher sở hữu kết quả đối chiếu; Advisor sở hữu GitHub/chat; CV Builder sở hữu draft, approval và PDF job.
- Các service không được gộp chỉ vì có UI hoặc trạng thái job tương tự.
- Dữ liệu cũ và API hiện tại phải tiếp tục đọc được trong quá trình chuyển đổi.
- Không đưa analytics chứa CV, PII, token, prompt hoặc nội dung chat vào hệ thống.

## 3. Menu được duyệt

### Người dùng đăng nhập

1. **CV của tôi**: upload, parse, review và xác nhận revision.
2. **Đối chiếu & bằng chứng**: matching CV–JD, GitHub collection, review evidence.
3. **Tạo CV & PDF**: draft, chỉnh nội dung, thiết kế, approval và export.
4. **Lịch sử**: parser revision, matching result, GitHub run, CV draft và PDF job.
5. **Tư vấn AI**: chat chung, CV, matching và GitHub.
6. **Tài khoản & dữ liệu**: account, privacy và deletion.

### Quản trị

Giữ riêng menu Tổng quan, Tài khoản, Nghề & kỹ năng, JD mẫu và Nhật ký. Không trộn admin navigation với workspace người dùng.

`Phiên bản CV` placeholder không đưa vào menu người dùng cho tới khi có contract và nghiệp vụ hoàn chỉnh.

## 4. Quyết định giữ, gộp và chuyển

| Chức năng | Quyết định | Ghi chú |
|---|---|---|
| Trích xuất CV | Giữ | Là nguồn tạo revision |
| Đối chiếu CV | Giữ | Không gộp domain với Parser |
| GitHub & CV | Gộp giao diện, giữ service | Là bước evidence của matching/builder |
| Tạo CV & PDF | Giữ riêng | Có approval và PDF snapshot riêng |
| Tư vấn AI | Giữ riêng | Giữ session/context ownership |
| Parser/matching/GitHub/CV history | Gộp màn hình | Mỗi service vẫn sở hữu API và dữ liệu |
| Chat history | Giữ trong Tư vấn AI | Không nhân bản sang History tổng |
| Demo flow | Tách nhãn và boundary | Không fallback demo khi API thật lỗi |

Không xóa endpoint, bảng hoặc migration cũ trong đợt đầu. Việc loại bỏ code legacy chỉ được thực hiện sau khi chứng minh không còn route, test hoặc flow sử dụng.

## 5. Kiến trúc frontend mục tiêu

```text
frontend/src/
├── app/
│   ├── App.tsx
│   └── navigation/
│       ├── user-navigation.ts
│       └── admin-navigation.ts
├── pages/
│   ├── CvWorkspacePage.tsx
│   ├── HistoryPage.tsx
│   └── AdminPage.tsx
├── features/
│   ├── cv-source/
│   │   ├── parser/
│   │   ├── github-evidence/
│   │   └── revision/
│   ├── cv-analysis/
│   │   ├── matching/
│   │   └── history/
│   ├── cv-builder/
│   ├── advisor/
│   └── account/
└── shared/
    ├── api/
    ├── auth/
    ├── job-status/
    └── ui/
```

`WorkspacePage` hoặc page tương đương chỉ điều phối view và navigation. State nghiệp vụ ở lại feature sở hữu. `shared/job-status` chỉ chuẩn hóa cách hiển thị trạng thái, không biến các domain job thành một model backend chung.

## 6. Service boundaries

- **Parser**: upload, parse, confirmed CV/JD revision.
- **Matcher**: matching task, score, requirement và evidence.
- **Advisor**: GitHub connection, collection, repository evidence và chat.
- **CV Builder**: draft, profile, sections, approval revision, export job và private PDF storage.
- **Gateway**: authentication, routing, allowlist và correlation header.
- **Workflow**: orchestration, retry, quota và state machine.
- **User**: account, OTP, JWT và account lifecycle.

Frontend chỉ gọi Gateway. Không đọc trực tiếp database của service khác. Không chuyển ownership chỉ để giảm số menu.

## 7. Kế hoạch triển khai theo thứ tự

### Bước 1 — Navigation adapter

File dự kiến:

- `frontend/src/app/App.tsx`
- `frontend/src/app/navigation/user-navigation.ts`
- `frontend/src/features/admin/navigation.ts`

Tiêu chí: menu mới, active state, deep link, mobile menu, keyboard và admin guard không đổi.

### Bước 2 — Tách workspace orchestration

File dự kiến:

- `frontend/src/pages/WorkspacePage.tsx`
- `frontend/src/pages/CvWorkspacePage.tsx`
- các container feature liên quan

Tiêu chí: không đổi API payload, không mất state khi chuyển bước, logout/account switch xóa state đúng.

### Bước 3 — Chuẩn hóa job status UI

Áp dụng adapter cho parser, GitHub, matching, advisor và CV Builder. Giữ polling, retry, ownership và version fence của từng service.

Tiêu chí: không tạo tiến trình giả; chỉ cho tải PDF khi job `COMPLETED` và đúng input version.

### Bước 4 — History tổng hợp

Gộp danh sách hiển thị bằng các adapter API; không tạo database history mới. Delete vẫn gọi đúng service sở hữu và giữ tombstone/cleanup hiện tại.

### Bước 5 — Dọn legacy có điều kiện

Chỉ xem xét `ChatPanel`, `versions` placeholder hoặc flow demo sau khi `rg`, route map, test và E2E chứng minh không còn consumer. Mỗi loại bỏ phải có rollback plan.

## 8. Kiểm thử hồi quy

- Frontend typecheck, unit test và production build.
- E2E desktop/mobile, light/dark cho navigation và từng bước CV.
- Parser: upload, revision, confirm, retry, owner isolation.
- Matcher: CV-only, CV+JD, superseded revision và history.
- GitHub: connection generation, SHA fence, partial collection, deletion.
- CV Builder: old profile shape, save/version conflict, approval, source change, PDF preview, export retry và download.
- Cross-service smoke: upload → revision → matching → evidence → CV Builder → approval → PDF.
- Không coi browser mock là bằng chứng cloud E2E; báo riêng các bài test skipped do thiếu migration/credential/service ngoài.

## 9. Analytics và đo lường

Hiện chưa có product analytics SDK; chỉ có User Timing trong memory. Nếu sau này cần đo funnel, dùng event tối thiểu, không chứa nội dung CV/PII:

| Event | Mục đích |
|---|---|
| `workspace_viewed` | Biết vùng nào được mở |
| `cv_revision_confirmed` | Đo hoàn tất chuẩn bị CV |
| `matching_started` | Đo nhu cầu đối chiếu |
| `github_evidence_reviewed` | Đo mức sử dụng evidence |
| `cv_draft_approved` | Đo hoàn tất biên soạn |
| `pdf_export_completed` | Đo conversion chính |
| `pdf_export_failed` | Phát hiện lỗi vận hành |

Chỉ triển khai sau khi thống nhất công cụ, consent, retention và quy tắc không thu thập dữ liệu nhạy cảm.

## 10. Decision log

1. **Chọn phương án A — workspace theo từng bước** thay vì gộp toàn bộ thành một màn hình. Lý do: giảm rủi ro, giữ ownership và dễ rollback.
2. **Gộp giao diện History nhưng không gộp database/service ownership**. Lý do: tránh tạo coupling và không phá revision/audit.
3. **Giữ GitHub là capability bổ trợ trong UI nhưng không xóa Advisor service**. Lý do: GitHub evidence có lifecycle, permission và deletion riêng.
4. **Không xóa legacy code ngay**. Lý do: repository vẫn có demo/authenticated flow và cần chứng minh consumer trước khi loại bỏ.
5. **Không triển khai analytics ngay**. Lý do: chưa có quyết định consent, retention và công cụ; tránh thu thập CV/PII ngoài mục đích.

## 11. Điều kiện bắt đầu triển khai

- Người dùng duyệt tài liệu này.
- Có inventory route/API/test cuối trước mỗi nhóm thay đổi.
- Có checklist rollback cho navigation và workspace state.
- Không áp dụng migration hoặc xóa dữ liệu như một phần của refactor frontend.

## 12. Trạng thái triển khai

- Bước 1 đã triển khai: navigation của user/demo được cấu hình tập trung tại `frontend/src/app/navigation/workspace-navigation.ts`.
- Bước 2 đã triển khai: luồng xác thực được tách sang `frontend/src/pages/CvWorkspacePage.tsx`; `WorkspacePage` tiếp tục giữ nguyên luồng demo.
- Bước 3 đã triển khai phần dùng chung cho CV Builder và History tại `frontend/src/shared/job-status.ts`; các polling và version fence theo service không thay đổi.
- Bước 4 chưa mở rộng API mới: History hiện tiếp tục hiển thị các nguồn đã có hợp đồng frontend; không tự tạo endpoint hoặc bảng dữ liệu chéo service.
- Bước 5 chưa xóa legacy; cần inventory consumer và E2E riêng trước khi loại bỏ.
- Kế hoạch hợp đồng API toàn hệ thống đã được xác nhận tại `architecture/api-contract-system-plan.md`; phạm vi gồm public REST, Admin, internal RPC và event/message.

Kiểm chứng sau đợt triển khai: frontend typecheck đạt, 18 unit test đạt, 4 E2E CV Builder đạt trên desktop/mobile và light/dark, production build đạt, Docker frontend ở trạng thái healthy.
