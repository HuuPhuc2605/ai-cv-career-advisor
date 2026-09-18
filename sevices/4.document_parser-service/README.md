# Document Parser Service

Python 3.11 FastAPI/Celery pipeline for CV parsing.

## Flow

`cv.parse.requested` -> RabbitMQ consumer -> Celery `process_cv` -> validate/download -> S3/MinIO -> PDF/DOCX extraction -> normalization -> LLM structured extraction -> skill normalization -> PostgreSQL result write -> `cv.parsed` or `cv.parse.failed`.

The service does not perform matching, gap analysis, recommendations, BERT, embeddings, vector search, or workflow status ownership.

## Configuration

Configure these values through environment variables; secrets are not committed:

- `DATABASE_URL`
- `RABBITMQ_URL`
- `REDIS_URL`
- `S3_ENDPOINT`
- `S3_ACCESS_KEY`
- `S3_SECRET_KEY`
- `S3_BUCKET`
- `LLM_API_KEY`
- `LLM_MODEL`
- `LLM_ENDPOINT`
- `LLM_TIMEOUT_SECONDS` (default `30`)
- `MAX_FILE_SIZE_MB` (default `10`)

## Run

```text
pip install -r requirements.txt
uvicorn app.main:app --host 0.0.0.0 --port 8001
celery -A app.workers.parse_worker.celery_app worker --loglevel=INFO
```

Health check: `GET /health`.

Internal routes are under `/internal/parse`. The status route uses the verified PostgreSQL schema. Retry dispatch still requires the RabbitMQ publisher/runtime wiring.

## Verified database mapping

The live PostgreSQL database was inspected before implementing persistence:

- `cvs`: `id`, `file_url`, `file_type`, `version`, `file_hash`, `uploaded_at`
- `cv_analyses`: `id`, `task_id`, `cv_id`, `extracted_data`, `created_at`
- `skills`: `id`, `name`, `normalized_name`
- Foreign key: `cv_analyses.cv_id -> cvs.id`

The live schema has no `cv_analyses.status`, no embedding/vector columns, and no separate alias column. The parser therefore writes only `extracted_data` and lets Workflow Orchestrator own workflow status. `skills.normalized_name` is used for catalog lookup; no new skill rows are inserted.

No migration was created. The conceptual `data.sql` still contains vector fields and should be reconciled by the schema owner separately; it was not used to override the live database.

## Runtime configuration still required

`build_pipeline()` intentionally requires the deployment-specific LLM provider and object-storage wiring. Configure the documented environment variables before starting workers. No provider, endpoint, credential, queue topology, or secret value is hard-coded by this service.

## Tests

```text
python -m pytest -q
```
