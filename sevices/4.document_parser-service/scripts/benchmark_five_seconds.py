"""Synthetic DOCX extraction + live LLM benchmark; no DB or real documents.

This is a component measurement, not upload/Gateway/queue/persistence latency.
Exit nonzero if any response fails quality checks or exceeds the 5 second target.
"""
import asyncio
from io import BytesIO
import json
from pathlib import Path
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from docx import Document
import httpx

from app.core.config import get_settings
from app.services.http_llm_provider import HttpLlmProvider
from app.services.llm_client import LlmClient
from app.services.text_extractor import TextExtractor
from scripts.benchmark_latency import FIXTURES


async def main() -> int:
    settings = get_settings()
    if not settings.llm_api_key:
        print(json.dumps({"status": "BLOCKED", "reason": "LLM_API_KEY_MISSING"}))
        return 1
    rows = []
    for role in ("cv", "jd"):
        for language in ("en", "vi"):
            document = Document()
            lines = FIXTURES[language] if role == "cv" else (
                ["Backend Intern", "Requirements", "Python and FastAPI required.",
                 "SQL required.", "Responsibilities", "Build and test APIs."] if language == "en" else
                ["Thực tập sinh Backend", "Yêu cầu", "Yêu cầu Python và FastAPI.",
                 "Yêu cầu SQL.", "Trách nhiệm", "Xây dựng và kiểm thử API."])
            for line in lines:
                document.add_paragraph(line)
            content = BytesIO()
            document.save(content)
            row = {"role": role, "language": language}
            started = time.monotonic()
            try:
                segments = TextExtractor().extract_segments(content.getvalue(), "docx")
                provider = HttpLlmProvider(settings.llm_endpoint, settings.llm_api_key,
                    settings.llm_model, settings.llm_timeout_seconds,
                    thinking_budget=settings.llm_thinking_budget, compact_citations=True)
                usage = {}

                async def generate(prompt, document_type):
                    response = await provider.generate_document(prompt, document_type)
                    usage.update(response.usage)
                    return response

                result = await LlmClient(provider.generate_content,
                    timeout_seconds=settings.llm_timeout_seconds, compact_citations=True,
                    generate_document=generate).extract_structured_data(
                        "\n".join(s["text"] for s in segments), role, segments)
                skills = {s.casefold() for s in result.skills}
                quality = {"skills": {"python", "fastapi", "sql"} <= skills,
                           "evidence": bool(result.evidence)}
                if role == "cv":
                    quality.update(education=bool(result.education),
                        experience=bool(result.experience), projects=bool(result.projects))
                else:
                    quality["requirements"] = len(result.requirements) >= 2
                row.update(status="PASS" if all(quality.values()) else "QUALITY_FAIL",
                           quality=quality, usage=usage)
            except Exception as exc:
                row.update(status="FAIL", errorType=type(exc).__name__)
                if isinstance(exc, httpx.HTTPStatusError):
                    row["httpStatus"] = exc.response.status_code
            row["seconds"] = round(time.monotonic() - started, 3)
            row["targetMet"] = row["status"] == "PASS" and row["seconds"] <= 5
            rows.append(row)
            print(json.dumps(row), flush=True)
    report = {"scope": "synthetic DOCX text extraction + live LLM only; NOT E2E",
              "targetSeconds": 5, "allTargetMet": all(r["targetMet"] for r in rows), "rows": rows}
    output = Path("../../.local/parser-five-seconds.json")
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return 0 if report["allTargetMet"] else 1


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
