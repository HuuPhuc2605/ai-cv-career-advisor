# Google Cloud deployment baseline

Baseline này dành cho một Compute Engine VM chạy Docker Compose, phù hợp staging
hoặc demo có kiểm soát. Nó không tuyên bố HA/24x7: Redis và RabbitMQ vẫn là
container có persistent disk; production lớn nên chuyển Redis sang Memorystore,
RabbitMQ sang dịch vụ broker được quản lý hoặc GKE có backup/monitoring riêng.

## Chuẩn bị

1. Tạo Artifact Registry repository và một VM Linux có Docker Compose v2.
2. Copy `.env.production.example` thành `.env.production`, thay bằng project,
   domain HTTPS và tag image bất biến (Git SHA/digest).
3. Tạo các env file trong `env/` từ Secret Manager. Không đặt secret vào Git,
   image hoặc command history.
4. Review và áp dụng migrations Supabase theo runbook từng service; kiểm tra
   capability RPC, private storage bucket, Auth email/OTP và tài khoản Admin
   staging trước khi bật traffic.
5. Không bật public traffic cho tới khi release gate pass:

```powershell
./scripts/gcp/check-public-readiness.ps1
```

Gate này fail-closed nếu thiếu gcloud/project, image, env/secret, migration/E2E
evidence, backup/restore, monitoring, TLS hoặc working tree còn thay đổi. Tạo
evidence từ `public-readiness.example.json` trong `.local/gcp/`; không đánh dấu
`true` nếu chưa kiểm tra thực tế trên project đích.

Đăng nhập Docker vào Artifact Registry trước khi push:

```powershell
gcloud auth configure-docker asia-southeast1-docker.pkg.dev
```

Trên VM, lấy các env-file từ Secret Manager bằng service account riêng cho
deployment rồi đặt vào `deploy/gcp/env/` với quyền `600`. Không dùng service
account key dạng JSON trong repository hoặc image.

## Build và push image

Từ root repository, sau khi đã chuẩn bị model/wheels cho Matcher:

```powershell
./scripts/gcp/build-push-images.ps1 `
  -Registry 'asia-southeast1-docker.pkg.dev/YOUR_PROJECT/cvision' `
  -Tag (git rev-parse --short=12 HEAD)
```

Script dùng Docker build và push từng image. Matcher cần `.local/models` và
`.local/wheels` theo `DOCKER_README.md`; không truyền secret qua build args.

## Khởi chạy trên VM

```bash
docker compose --env-file deploy/gcp/.env.production \
  -f deploy/gcp/compose.production.yaml config --quiet
docker compose --env-file deploy/gcp/.env.production \
  -f deploy/gcp/compose.production.yaml up -d
docker compose --env-file deploy/gcp/.env.production \
  -f deploy/gcp/compose.production.yaml ps
```

Chỉ mở cổng HTTPS của reverse proxy/load balancer ra Internet. Không mở trực
tiếp Gateway, Redis, RabbitMQ hoặc management port. Đặt TLS ở Google HTTPS Load
Balancer hoặc reverse proxy trên VM; `PUBLIC_ORIGIN` phải là origin HTTPS thật.

## Gate trước public traffic

- Tất cả image build/push thành công và được pin bằng SHA/digest.
- `config --quiet`, health/readiness và restart test đều pass.
- Auth, upload PDF/DOCX, queue, Parser, Matcher, Advisor, CV Builder/PDF và
  deletion chạy E2E bằng dữ liệu synthetic.
- Kiểm tra hai tài khoản khác nhau không đọc được dữ liệu; kiểm tra CSRF,
  refresh cookie, rate limit, private bucket và log không chứa CV/token.
- Có backup Supabase/storage/VM disk và đã thử restore.
- Có Cloud Logging/Monitoring alert cho 5xx, queue age, worker heartbeat,
  restart loop và disk usage.
