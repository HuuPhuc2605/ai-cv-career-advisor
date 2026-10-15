# Lịch sử CV/JD và matching — báo cáo2026-10-15

## Đã triển khai trong code

Service4 sở hữu original_filename, extraction/revision/history RPC; Service5 sở hữu list/detail matching, giữ nguyên Workflow orchestration. Frontend có mục Lịch sử hai tab, tìm/lọc/phân trang và mở bản đã lưu, các lần extraction và lựa chọn Đang xem. Tiếp tục CV confirmed hoặc cặp CV/JD không upload lại, không tạo revision khi chỉ xem. Match superseded hiển thị cảnh báo/read-only, không áp sang đầu vào mới. Tên nghề vẫn dùng bản dịch UI; score/rubric/source snapshot cũ được giữ.

Metadata tên tệp gửi bằng header percent-encoded UTF-8, query filename vẫn tên chung, Parser bỏ local path/control characters và chỉ ghi tên đầu tiên. Không đổi S3 key, không public file gốc. Mọi endpoint lịch sử qua JWT Gateway và backend, SQL kiểm owner/deleted/tombstone; cursor keyset timestamp/id,20 mặc định/50 tối đa. Không tạo service/bảng sao chép toàn bộ history.

## Kiểm chứng

- Parser **122 tests PASS**; Matcher **56 PASS**; Gateway **5 PASS**; frontend **15 unit PASS** và build PASS.
- PostgreSQL16 container riêng `cvision-history-db/history_test`: apply cả2 migrations; owner/cross-owner, cursor trùng timestamp cho documents và matches, filename immutable replay/search, exact extraction cũ, saved revision, hai mode, scoreVersion frozen/superseded, deletion/tombstone, public RPC grants đều PASS. Script `scripts/verify-history-local.py` chỉ reset schema trong fixture DB/user cố định, không kết nối cloud.
- Browser toàn bộ **21 PASS (22,2s)** sau UX fixes và mở rộng hai mode; gồm history desktop1440/mobile390, có reload, lỗi/retry, pagination, extraction cũ, no POST khi xem, confirmed CV và CV/JD resume không AI.
- Judge độc lập từ design-ux đã chấm Nielsen10/Fitts/overflow/disclosure trên ảnh thật. Findings selected extraction chưa rõ, raw English, inline action và UNKNOWN đã sửa, rerender. Final không còn blocker/major trên wide/narrow sáng/tối/superseded/error. Ảnh synthetic `.local/ui-review/history`, không đưa CV thật vào repo.
- Các tests API/unit mock không chứng minh cloud E2E; không chạy lại Gemini vì tính năng lịch sử không cần inference. Chưa benchmark p95/10phiên hoặc đạt1s.

## Rollout đang chờ

Probe cloud trước áp SQL: cả `parser_history`/`matcher_history` trả404/PGRST202. Người dùng đã nhận yêu cầu chạy Parser007 rồi Matcher004 và trả lời sẽ chạy/báo kết quả. Không có SQL connection hoặc management credential để agent tự apply cloud. Chưa deploy Parser mới khi thiếu migration vì upload kiểm history capability; app Docker đang chạy được giữ.

Đã build frontend/Gateway/Parser API-worker và image Matcher history overlay. Overlay chỉ thay `app/jd_main.py` và module cursor trên image đang deploy `cvision-matcher:pre-history-20261015`; không đưa source verifier accuracy-v3 chưa được duyệt vào runtime. Trước restart cần probe schema success. Không công bố nghiệm thu cloud/history thật khi chưa thực hiện.

## Giới hạn đã làm rõ

History matching theo task và attempt đang lưu; schema hiện tại overwrite retry cùng task, nên không có snapshot từng retry kỹ thuật. Dữ liệu cũ không có tên gốc dùng nhãn loại/ID; không bịa tên. Lịch sử tài liệu giữ nguyên extraction gốc, tiếp tục dùng latest saved revision riêng, không lẫn hai bản. JD độc lập hiện cho xem; dùng lại cặp qua history matching. Chưa xóa lẻ, tải raw file, so sánh giữa rubric hoặc tự retry job khi xem. Xóa tài khoản hiện có tiếp tục áp tombstone/dọn owner.
