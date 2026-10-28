# Workflow service contract rollout

The Workflow service now applies the shared correlation contract at runtime.

- Accepts a valid UUID from `X-Request-Id`; generates one when missing or invalid.
- Echoes the correlation id in the response `X-Request-Id` header.
- Uses the same UUID in `meta.requestId` for success and error envelopes.
- Emits `meta.version: 1`.
- Allows `X-Request-Id` through the service CORS configuration.

Business validation, ownership checks, state transitions, idempotency and event
ownership remain implemented by Workflow. Gateway shape validation does not
replace these service-level checks.

Verification: `mvn -B test` in the Maven 3.9 / Eclipse Temurin 17 container;
40 tests passed and 3 tests were skipped by existing environment guards.
