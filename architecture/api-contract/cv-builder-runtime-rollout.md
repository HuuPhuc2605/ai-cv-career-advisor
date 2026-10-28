# CV Builder runtime contract rollout

CV Builder now preserves the shared `X-Request-Id` correlation header at its
HTTP boundary. A valid UUID is echoed; missing or invalid values are replaced
with a generated UUID. PDF preview and download response bodies remain binary
and unchanged.

The service continues to own draft validation, source fencing for preview and
approval, optimistic version checks, approved-revision export fencing and
owner-scoped PDF metadata/storage checks.

Verification: 62 tests passed and 14 existing environment-guarded integration
tests were skipped. The rebuilt Docker container is healthy.
