# Parser polling and chat validation fixes

The document status endpoint previously checked pending workflows only when no
parser job existed. Re-uploading the same CV/JD can reuse the document ID, so
`latest` returns an older task until the consumer accepts the new task. The
endpoint now checks the owner-bound pending workflow on task mismatch as well.
It does not return the old extraction under the new task ID. Missing or unowned
workflows still return 404; persistence failures still return 503.

Earlier explanations attributing these repeated failures to INIT or PostgREST
state filtering were not supported. INIT is a workflow history event, not a
workflow state in the schema. Completed jobs do not become missing simply
because processing completed.

For chat, a live generation diagnostic reproduced `Unsupported numbers`: the
provider returned a factual block containing a numeric token absent from its
cited evidence. Keep the validator. Allow one corrective generation after a
validation failure, within the existing 18-second deadline; validate again and
commit only after source rechecks. Persistent validation failures remain 503.
Log stage/type/status without question, document content or provider response.

Validation: Parser 162 passed; Advisor 44 passed, 2 opt-in integration tests
skipped. Regression tests cover an older completed parser job while a new task
is pending, unrelated tasks remaining 404, a successful chat repair, and a
second invalid response never being committed. Live checks do not constitute
a full browser end-to-end or latency benchmark.
