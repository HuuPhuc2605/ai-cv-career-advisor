"""Provision a private bucket and verify synthetic bytes; never print credentials."""
import argparse
import asyncio
import logging
from pathlib import Path
import sys
import time
from uuid import uuid4

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core.config import Settings
from app.core.supabase import SupabaseClient
from app.storage.supabase_storage_client import SupabaseStorageClient


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--env-file", default=".env")
    parser.add_argument("--provision", action="store_true")
    parser.add_argument("--smoke", action="store_true")
    args = parser.parse_args()
    logging.getLogger("httpx").setLevel(logging.WARNING)
    settings = Settings(_env_file=args.env_file)
    try:
        storage = SupabaseStorageClient(settings.supabase_url or "", settings.supabase_secret_key or "",
            settings.supabase_storage_bucket, settings.max_file_size_bytes, settings.storage_timeout_seconds)
        response = storage.http.get(f"bucket/{storage.bucket}")
        if not response.is_success and args.provision:
            # Storage may return HTTP400 for a missing bucket; only create after a
            # successful list confirms absence, never overwrite existing settings.
            listing = storage.http.get("bucket")
            storage._check(listing)
            if any(row.get("id") == storage.bucket for row in listing.json()):
                storage._check(response)
            created = storage.http.post("bucket", json={"id": storage.bucket, "name": storage.bucket,
                "public": False, "file_size_limit": settings.max_file_size_bytes,
                "allowed_mime_types": ["application/pdf",
                    "application/vnd.openxmlformats-officedocument.wordprocessingml.document"]})
            storage._check(created)
        storage.check_ready()
        print("PASS private bucket")
        if args.smoke:
            key = f"cv/storage-smoke/{uuid4()}/fixture.pdf"
            content = b"%PDF-1.4\n% Synthetic storage transport fixture, no personal data\n%%EOF"
            reference = f"supabase://{storage.bucket}/{key}"
            try:
                start = time.monotonic()
                storage.upload(content, key, "application/pdf")
                print(f"PASS synthetic upload seconds={time.monotonic()-start:.3f}")
                for index in range(3):
                    start = time.monotonic()
                    assert asyncio.run(storage.download(reference)) == content
                    print(f"PASS synthetic download run={index+1} seconds={time.monotonic()-start:.3f}")
            finally:
                storage.delete(reference)
            print("PASS synthetic cleanup")
        database = SupabaseClient(settings.supabase_url, settings.supabase_secret_key,
                                  settings.supabase_timeout_ms / 1000)
        result = database.request("POST", "rpc/parser_upload_health", {})
        if "supabase" not in result.get("storageSchemes", []):
            print("BLOCKED apply migrations/202610190009_supabase_storage.sql before rollout")
            return 2
        print("PASS upload RPC supports Supabase references")
        return 0
    except Exception as exc:
        print(f"FAILED type={type(exc).__name__} status={getattr(exc, 'status', 'unknown')}")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
