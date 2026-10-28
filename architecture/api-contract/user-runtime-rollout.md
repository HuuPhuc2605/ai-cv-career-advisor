# User/Auth runtime contract rollout

User service now preserves a valid UUID from `X-Request-Id` and generates one
when the header is missing or invalid. The value is returned on every response,
including authentication and validation errors. CORS explicitly allows the
correlation header.

JWT validation, CSRF protection, account ownership, blocked-account behavior,
cookie security and Supabase error handling remain unchanged.

Verification: 26 tests passed. The rebuilt User service container is healthy.
