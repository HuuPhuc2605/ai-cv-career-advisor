# Sửa lỗi duyệt CV — 2026-10-21

Logic Fix All, phạm vi luồng biên soạn → duyệt → PDF; không audit toàn repository.

## Kết quả truy vết

| Mức | Vị trí | Lỗi và cách sửa |
| --- | --- | --- |
| Warning | `frontend/src/features/cv-builder/CvBuilderPanel.tsx` | Polling ghi trạng thái terminal trước khi đọc draft mới. React cleanup effect khi `working` đổi thành false, đặt `cancelled=true` và bỏ kết quả đọc. Phiên bản cũ gây approve 409. Chỉ adopt đồng thời nội dung/version/jobs sau read thành công; read lỗi vẫn tiếp tục polling. |
| Warning | `services/7.cv-builder-service/app/main.py` | Approve không dùng cùng tùy chọn validation với save: chữ số trong tên/URL repo-project hợp lệ bị chặn 422. Đồng bộ tùy chọn cho nội dung dự án do owner duyệt; validation citation và kiểm số của mục do AI tạo vẫn giữ. |

Log Docker xác nhận hai lỗi `action=approve status=400 code=22023`.
Không đọc/sửa dữ liệu CV người dùng, không chạy migration cloud, không tự duyệt CV.

## Kiểm chứng

- Trình duyệt: 4 ca desktop/mobile, sáng/tối đi qua generate RUNNING → COMPLETED; cố ý trì hoãn đọc draft 150 ms; kiểm phiên bản approve bằng phiên bản server.
- Cả 4 ca in `ok`; runner Windows bị treo lúc đóng preview server, đã dừng runner sau khi các ca hoàn tất (không có exit code 0 toàn lệnh).
- Backend: 16 passed, 14 skipped (thiếu BUILDER_TEST_DSN); có ca approve tên repo chứa số và ca vẫn chặn số không có căn cứ trong mục AI.
- TypeScript/Vite build đạt. Chưa kiểm chứng authenticated browser end-to-end với CV thật.
- Đã rebuild/recreate Docker frontend, cv-builder và cv-builder-worker; cả ba healthy, `http://127.0.0.1:8080` trả 200.
- Một vòng sửa, một vòng rà soát lại; không thấy lỗi mới trong đường đã truy vết. Không chấm Logic Score vì bản cài skill thiếu `_shared/common.md` chứa quy tắc tính điểm.

Các tệp Builder/frontend liên quan đang untracked từ trước nhiệm vụ; diff Git không phản ánh chúng. Bản sửa không commit/push và giữ các thay đổi hiện có.
