# Sửa launcher Docker — 2026-10-18

## Nguyên nhân

Chạy `./scripts/start-docker.ps1` thất bại ở Dockerfile Matcher: hai lệnh
`COPY .local/wheels/` và `COPY .local/models/multilingual-e5-small` không tìm
thấy thư mục trên máy. Container/image Matcher cũ vẫn có sẵn và đang healthy.
Thông báo chẩn đoán Parser của launcher làm khó nhận biết service gây lỗi build.

## Thay đổi

- Kiểm tra model trước khi build. Thiếu model nhưng có `cvision-matcher:local`
  thì dùng image hiện có và cảnh báo rõ source Matcher chưa được rebuild.
- Thiếu cả model và image thì dừng sớm, hướng dẫn lệnh `prepare_model.py`
  có tham số `--output` bắt buộc.
- Tạo thư mục wheel cache tùy chọn trước khi build Matcher.
- Build một lần cho mỗi image dùng chung API/worker; chạy `up --no-build` sau
  build để Compose không tự build lại Matcher đã bỏ qua.
- Lỗi build dừng ở thông báo build, không chuyển sang log Parser không liên quan.

## Kiểm thử

`./scripts/test-start-docker.ps1`: 5 kịch bản Docker giả lập PASS, không sửa
Docker/database: tái sử dụng image, thiếu model/image, có model nhưng thiếu wheel
cache, build thất bại, và `-NoBuild`.

Frontend trên máy cũng thiếu dependencies: đã chạy `npm ci --no-audit --no-fund`.
`npm run build` và 15 unit tests PASS. Không thay package/lockfile.

Chạy launcher thật sau sửa: build Frontend/Gateway/User/Workflow/Parser/Advisor
thành công, giữ image Matcher hiện có; cả 10 container healthy. Trang web, asset
JavaScript và `/health` qua `http://127.0.0.1:8080` đều HTTP 200. Build Advisor
lần này mất khoảng 9 phút do tải dependencies chậm; image đã được cache.

Không tự áp migration cloud. Health/startup không thay thế kiểm thử upload,
matching, Gemini hay GitHub App toàn luồng.
