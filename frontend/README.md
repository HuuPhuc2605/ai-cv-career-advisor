# CViva — Giao diện React

UI tương tác bằng React + TypeScript + Vite theo [thiết kế đã chốt](docs/frontend-design.md) và [rule frontend](AGENTS.md).

## Chạy

Trong thư mục frontend:

```powershell
npm ci
npm run dev
```

Mở địa chỉ Vite in trong terminal (mặc định http://127.0.0.1:5173). Không mở index.html trực tiếp hoặc dùng Python server cho mã TSX.

```powershell
npm run typecheck
npm test
npm run build
```

## Màn hình và cách thử

- Landing → Tối ưu CV ngay → đăng nhập/đăng ký/OTP/quên/reset mật khẩu. Các form chỉ minh họa, chưa gửi xác thực.
- Nút “Khám phá bản demo” hoặc “Mở workspace demo” mở phiên giả lập rõ nhãn.
- Vùng CV/JD riêng, PDF/DOCX tối đa 10 MB; chế độ tự suy ra theo JD. JD lỗi phải thay hoặc bỏ, không fallback ngầm.
- Dùng CV & JD mẫu → kiểm tra nội dung → xác nhận → phân tích mẫu.
- Bỏ JD để thử chỉ CV; cần chọn vị trí và xác nhận.
- Mở dẫn chứng kỹ năng, chat theo chủ đề với streaming có nút dừng.
- Duyệt/giữ nguyên từng đề xuất, lưu trạng thái mẫu và mở hộp thoại in để lưu PDF mẫu.
- Tài khoản có consent mặc định tắt và xác nhận xóa demo.

## Giới hạn

Chưa kết nối Gateway, AI, OTP, cookie refresh, lưu server hoặc export PDF backend. Không upload/đọc nội dung tệp; chỉ kiểm tra tên/dung lượng và giữ metadata trong bộ nhớ. Nội dung kiểm tra và kết quả luôn từ fixtures giả lập; sửa nội dung mẫu chưa làm AI phân tích lại. Dữ liệu mất khi tải lại; điều hướng hiện dùng state trong bộ nhớ, chưa có URL router/deep link. Chat/duyệt được giữ khi đổi tab kết quả nhưng đặt lại khi rời màn hình hoặc tạo phiên mới. Dữ liệu mẫu của một phiên, chưa hỗ trợ lịch sử nhiều phiên.

Mock là chế độ duy nhất và được ghi nhãn, không fallback khi API lỗi. Không lưu token, CV hoặc chat vào localStorage. Các tệp app.js/styles.css cũ không còn được index.html sử dụng. Font Inter tải tùy chọn từ Google Fonts, có fallback Segoe UI. Xem [ghi chú UI](docs/ui-implementation.md).

## Giao di?n s?ng/t?i

N?t g?c ph?i d??i chuy?n light/dark v? nh? l?a ch?n; m?c ??nh theo h? ?i?u h?nh n?u ch?a ch?n. Hover nh? tr?n n?t, th? t?nh n?ng v? v?ng upload, h? tr? reduced motion. Landing c? FAQ m?/??ng. Ch? preference giao di?n ???c l?u trong localStorage.
