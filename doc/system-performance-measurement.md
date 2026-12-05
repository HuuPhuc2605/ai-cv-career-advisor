# Kế hoạch đo lường performance toàn hệ thống

## Phạm vi

Đo từ trình duyệt qua API Gateway, service đồng bộ, queue, worker, database,
object storage và provider ngoài. Log chỉ chứa metadata vận hành; không ghi CV,
JD, chat, source code GitHub, token hoặc PII.

## Correlation

- `workflow_id`: một luồng nghiệp vụ; lấy từ `X-CV-Workflow-ID`.
- `request_id`: một HTTP request hoặc lần retry.
- `job_id`: job bền vững trong queue.
- `attempt_id`: một lần worker claim/processing.

Timing dùng milliseconds và các format `request_timing`, `stage_timing`,
`flow_timing`, `workflow_result`.

## Thu thập

```powershell
docker compose logs --no-color --since=24h gateway parser parser-worker matcher advisor advisor-worker cv-builder cv-builder-worker |
  python scripts/cv_performance_report.py
```

Frontend chỉ tạo User Timing và event nội bộ `cvision:request-timing`, gồm route,
method, status, durationMs và workflowId; không gửi nội dung người dùng.

## Đọc kết quả

Ưu tiên xem queue wait, p95 stage, lỗi/retry và critical path. Không cộng các
stage chạy song song hai lần. Chỉ kết luận SLO sau tối thiểu 30 workflow thành
công trên traffic/provider thật.

## Baseline ban đầu

| Luồng | Mục tiêu p95 |
|---|---:|
| Gateway request | < 500 ms |
| Upload acknowledgement | < 1 s |
| Parse CV/JD | < 10 s |
| Matching đã có dữ liệu | < 3 s |
| GitHub tối đa 3 repo | < 20 s |
| GitHub → PDF | < 30 s |
