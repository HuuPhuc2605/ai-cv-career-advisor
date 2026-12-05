# Advisor runtime contract rollout

Advisor now preserves the shared `X-Request-Id` correlation header at the HTTP
boundary. Valid UUID values are echoed and missing or invalid values receive a
new UUID. GitHub, chat, internal Builder evidence and admin behavior remain
unchanged.

Verification: 42 tests passed and 2 existing environment-guarded tests were
skipped. The rebuilt Advisor Docker container is healthy.
