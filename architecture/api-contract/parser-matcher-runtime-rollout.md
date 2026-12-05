# Parser and Matcher runtime contract rollout

Parser and Matcher now preserve the shared `X-Request-Id` correlation header at
their HTTP boundary. A valid UUID from the caller is echoed; a missing or
invalid value is replaced with a generated UUID. Existing response bodies,
event payloads, ownership checks and business errors are unchanged.

RabbitMQ event validation remains service-owned and is performed by the
existing Pydantic models before Parser accepts a parse command or Matcher
processes a match command.

Verification:

- Parser: 159 tests passed.
- Matcher: 62 tests passed.
- Parser Docker image rebuilt and container healthy.
- Matcher container remains healthy; a fresh image build requires the existing
  external `.local/wheels` and `.local/models/multilingual-e5-small` assets.
