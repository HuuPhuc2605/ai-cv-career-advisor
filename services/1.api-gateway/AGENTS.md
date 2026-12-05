# Gateway development rules

Read root context/design and this service README before changes. Node 22 local Gateway owns routing/JWKS/body limits, never database, S3, LLM or workflow state. Frontend uses Gateway; backend repeats JWT/ownership validation. Keep loopback binding, route allowlist and fixed configured upstream ports. Do not expose internal/admin routes or forward to client-provided hosts.

Never log cookies, bearer tokens, CV bytes or provider bodies. Preserve auth cookies/CSRF and stream uploads with a byte limit. Return 503 for identity-provider outages rather than treating them as expired sessions. Keep JWKS fetch bounded and cached. Update contracts/runbook when routes change; run `npm.cmd test`. Mocked tests do not prove cloud E2E. Preserve existing user edits.
