"""Run from the service directory: python scripts/verify_runtime.py.

Reads metadata only; the worker heartbeat uses temporary exclusive queues.
Never prints credentials, URLs, provider responses or document contents.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import boto3
import httpx
from botocore.config import Config
from kombu import Connection

from app.core.config import get_settings
from app.core.supabase import SupabaseError, get_supabase


def main() -> int:
    settings = get_settings()
    failures = []

    def check(name, operation):
        try:
            operation()
            print(f"PASS {name}")
        except Exception as exc:
            failures.append(name)
            code = f" HTTP={exc.status} code={exc.code}" if isinstance(exc, SupabaseError) else ""
            print(f"BLOCKED {name}: {type(exc).__name__}{code}")

    client = get_supabase()
    for table in ("parser_account_locks", "parser_deletions", "parser_jobs",
                  "parser_outbox", "parser_revisions"):
        check(table, lambda table=table: client.rows(table, select="*", limit="0"))

    def rpc_health():
        result = client.rpc("health", {})
        if not isinstance(result, dict) or result.get("status") != "ready" or result.get("contractVersion") != 2:
            raise RuntimeError("RPC not ready")

    check("Supabase RPC health", rpc_health)
    from app.services.document_upload import UploadRepository
    check("Upload RPC health", UploadRepository().check_schema)

    def broker():
        if not settings.rabbitmq_url:
            raise RuntimeError("Broker not configured")
        with Connection(settings.rabbitmq_url, connect_timeout=5) as connection:
            connection.ensure_connection(max_retries=0)
            connection.channel().exchange_declare(
                exchange=settings.rabbitmq_exchange, type="direct", durable=True, passive=True)

    check("RabbitMQ connection/exchange", broker)

    def workers():
        from app.workers.parse_worker import celery_app
        from app.core.worker_health import check_parser_workers
        check_parser_workers(celery_app, settings.celery_task_queue,
                             settings.worker_inspection_timeout_seconds)

    check("Celery worker heartbeat", workers)

    def storage():
        client = boto3.client("s3", endpoint_url=settings.s3_endpoint,
                              aws_access_key_id=settings.s3_access_key,
                              aws_secret_access_key=settings.s3_secret_key,
                              region_name=settings.s3_region,
                              config=Config(connect_timeout=5, read_timeout=5,
                                            retries={"max_attempts": 0}))
        client.head_bucket(Bucket=settings.s3_bucket)

    check("S3 bucket metadata (does not test GetObject)", storage)

    def model():
        if not settings.llm_api_key:
            raise RuntimeError("LLM key missing")
        response = httpx.get(settings.llm_endpoint.rstrip("/") + "/models/" + settings.llm_model,
                             headers={"x-goog-api-key": settings.llm_api_key}, timeout=10)
        response.raise_for_status()

    check("Gemini model metadata (does not generate)", model)

    def internal_auth():
        if not settings.internal_api_token:
            raise RuntimeError("Internal token missing")

    check("Internal API token configured", internal_auth)
    print("E2E NOT_RUN: metadata/heartbeat checks do not process a document.")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
