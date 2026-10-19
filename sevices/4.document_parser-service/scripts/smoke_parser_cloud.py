"""Explicit synthetic integration test with narrowly scoped fixture cleanup.

Uses a registered account as owner, never reads/uploads a real CV. Creates a
random CV and Workflow, uses real S3/RabbitMQ/worker/Gemini/DB, then deletes only
the IDs created by this run. No credentials, owners or extracted content printed.
"""
import json
from pathlib import Path
import sys
import time
import argparse
from uuid import uuid4
from datetime import datetime, timezone
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from docx import Document
from io import BytesIO
from app.core.supabase import get_supabase, SupabaseError
from app.runtime import get_job_store, build_storage
from app.services.document_upload import DocumentUploadService
from scripts.benchmark_latency import pdf_fixture


def save_report(report):
    print(json.dumps(report), flush=True)
    report_path = Path("docs/parser-cloud-smoke.json")
    previous = json.loads(report_path.read_text()) if report_path.exists() else []
    if isinstance(previous, dict):
        previous = [previous]
    report_path.write_text(json.dumps([*previous, report], indent=2), encoding="utf-8")


def main(file_type="docx", document_type="cv", target_seconds=15):
    client = get_supabase()
    store = get_job_store()
    run_id = uuid4().hex
    cv_id = "cv_" + run_id
    task_id = "task_" + uuid4().hex
    owners = client.rows("cvs", select="user_id", order="uploaded_at.desc", limit="1")
    if not owners:
        raise RuntimeError("No registered test owner available")
    owner = owners[0]["user_id"]
    doc = Document()
    lines = ["Synthetic Candidate", "Example University - Computer Science",
                 "Experience: Example Labs - Backend Intern", "Built Python and FastAPI endpoints.",
                 "Skills: Python, FastAPI, SQL, Docker", "Project: Task Board",
                 "Built a task management API with Python, SQL and Docker.", "Synthetic run: " + run_id]
    if document_type == "jd":
        lines = ["Backend Intern", "Requirements: Python, FastAPI and SQL.",
                 "Responsibilities: Build and test APIs.", "Synthetic run: " + run_id]
    if file_type == "pdf" and document_type == "jd":
        raise ValueError("JD fixture currently supports DOCX only")
    for line in lines:
        doc.add_paragraph(line)
    content = BytesIO()
    doc.save(content)
    raw = content.getvalue() if file_type == "docx" else pdf_fixture("vi") + b"\n% synthetic " + run_id.encode()
    storage = build_storage()
    job_ids = []
    reference = None
    started = time.monotonic()
    try:
        result = DocumentUploadService(10 * 1024 * 1024, storage=storage).upload(
            raw, "synthetic." + file_type, owner, run_id, document_type)
        uploaded_at = time.monotonic()
        if result["cvId"] != cv_id:
            raise RuntimeError("Unexpected fixture deduplication")
        reference = client.rows("cvs", select="file_url", id="eq." + cv_id, limit="1")[0]["file_url"]
        client.request("POST", "rpc/workflow_create", {"p_task_id": task_id, "p_user_id": owner, "p_cv_id": cv_id})
        client.request("POST", "rpc/workflow_transition", {"p_task_id": task_id,
            "p_expected_state": "PENDING", "p_state": "PARSING", "p_status": "PROCESSING",
            "p_error_code": None, "p_history": [{"from_state": "PENDING", "to_state": "PARSING",
                "event": "START", "triggered_by": "SYNTHETIC_TEST", "error_code": None}]})
        workflow_at = time.monotonic()
        deadline = time.monotonic() + 45
        while time.monotonic() < deadline:
            row = store.latest(cv_id, owner)
            if row and row["task_id"] == task_id:
                job_ids = [row["id"]]
                if row["state"] in ("COMPLETED", "FAILED", "CANCELLED"):
                    data = (row.get("result") or {}).get("extractedData")
                    seconds = round(time.monotonic() - started, 3)
                    passed = row["state"] == "COMPLETED" and bool(data and data.get("evidence"))
                    report = {"status": "PASS" if passed else "FAIL", "state": row["state"],
                              "fileType": file_type,
                              "documentType": document_type, "targetSeconds": target_seconds,
                              "targetMet": passed and seconds <= target_seconds,
                              "secondsUploadToPersistedJson": seconds, "under15Seconds": passed and seconds < 15,
                              "uploadSeconds": round(uploaded_at-started, 3),
                              "workflowSetupSeconds": round(workflow_at-uploaded_at, 3),
                              "waitForJsonSeconds": round(time.monotonic()-workflow_at, 3),
                              "reason": (row.get("result") or {}).get("reason"),
                              "scope": "synthetic upload/S3/Workflow RPC/outbox/RabbitMQ/worker/Gemini/persistence; no browser"}
                    if report["reason"] == "LLM_QUOTA_EXHAUSTED":
                        # Verify the real Workflow consumer stops business retry
                        # too, without counting this as successful extraction.
                        end = time.monotonic() + 20
                        while time.monotonic() < end:
                            wf = client.rows("workflows", select="current_state,retry_count,last_error_code",
                                             id="eq." + task_id, limit="1")[0]
                            if wf["current_state"] == "FAILED":
                                break
                            time.sleep(.5)
                        report["workflow"] = wf
                        report["quotaHandledWithoutBusinessRetry"] = wf["current_state"] == "FAILED" and wf["retry_count"] == 0
                        report["status"] = "BLOCKED"
                    save_report(report)
                    return 0 if passed and seconds <= target_seconds else 1
            time.sleep(.3)
        save_report({"status": "FAIL", "reason": "SMOKE_TIMEOUT", "fileType": file_type,
                     "lastJobState": row["state"] if row else None,
                     "seconds": round(time.monotonic()-started, 3), "under15Seconds": False})
        return 1
    finally:
        # Freeze the fixture Workflow before removing rows so late worker events
        # cannot advance it. Existing user Workflows are never touched.
        client.request("PATCH", "workflows", {"deleted_at": datetime.now(timezone.utc).isoformat()}, {"id": "eq." + task_id})
        jobs = client.rows("parser_jobs", select="id", task_id="eq." + task_id)
        for job in jobs:
            client.request("DELETE", "parser_outbox", params={"job_id": "eq." + job["id"]})
        for table in ("parser_jobs", "cv_analyses", "workflow_outbox", "workflow_histories", "workflow_retries", "notifications"):
            client.request("DELETE", table, params={"task_id": "eq." + task_id})
        client.request("DELETE", "workflows", params={"id": "eq." + task_id})
        client.request("DELETE", "cvs", params={"id": "eq." + cv_id})
        if reference:
            storage.delete(reference)
        print("Synthetic fixture cleanup completed", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--file-type", choices=("pdf", "docx"), default="docx")
    parser.add_argument("--document-type", choices=("cv", "jd"), default="cv")
    parser.add_argument("--target-seconds", type=float, default=15)
    args = parser.parse_args()
    try:
        raise SystemExit(main(args.file_type, args.document_type, args.target_seconds))
    except Exception as exc:
        print(json.dumps({"status": "FAIL", "errorType": type(exc).__name__,
                          "httpStatus": exc.status if isinstance(exc, SupabaseError) else None,
                          "code": exc.code if isinstance(exc, SupabaseError) else None}))
        raise SystemExit(1)
