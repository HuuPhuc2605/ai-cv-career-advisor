# Runtime env files

Các file `gateway.env`, `user-service.env`, `workflow.env`, `parser.env`,
`matcher.env`, `advisor.env` và `cv-builder.env` được tạo trên máy deploy từ
Secret Manager hoặc secret store tương đương. Không commit các file runtime này.

Mỗi file cần chứa các biến tương ứng từ `.env.example` của service. Backend
phải dùng `SUPABASE_SECRET_KEY`, không dùng publishable key cho RPC/service-role
operations. Parser/Advisor/Builder cần provider keys thật; không đưa CV thật vào
image hoặc Git.

Quyền file tối thiểu trên Compute Engine:

```bash
chmod 600 deploy/gcp/.env.production deploy/gcp/env/*.env
```
