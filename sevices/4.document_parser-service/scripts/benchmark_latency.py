"""Synthetic-only Gemini benchmark. No DB writes, document logging or real CVs.

Run from service root: python scripts/benchmark_latency.py --runs 3 --concurrency 1
Measures extraction+LLM only; never label this upload-to-JSON E2E latency.
"""
import argparse
import asyncio
from io import BytesIO
import json
from pathlib import Path
import statistics
import math
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from docx import Document
from app.core.config import get_settings
from app.services.http_llm_provider import HttpLlmProvider
from app.services.llm_client import LlmClient
from app.services.text_extractor import TextExtractor
import httpx

FIXTURES = {
    "en": ["Synthetic Candidate", "Education", "Example University - Computer Science",
           "Experience", "Example Labs - Backend Intern", "Built API endpoints with Python and FastAPI.",
           "Skills", "Python, FastAPI, SQL, Docker", "Projects", "Task Board",
           "Developed a task management API using Python, FastAPI, SQL and Docker."],
    "vi": ["Ứng viên giả lập", "Học vấn", "Đại học Ví dụ - Công nghệ thông tin",
           "Kinh nghiệm", "Example Labs - Backend Intern", "Xây dựng API bằng Python và FastAPI.",
           "Kỹ năng", "Python, FastAPI, SQL, Docker", "Dự án", "Task Board",
           "Xây dựng API quản lý công việc với Python, FastAPI, SQL và Docker."],
}


def fixture(language):
    document = Document()
    for line in FIXTURES[language]:
        document.add_paragraph(line)
    buffer = BytesIO()
    document.save(buffer)
    return buffer.getvalue()


def pdf_fixture(language):
    """Minimal synthetic one-page PDF with a Unicode text map, no extra dependency."""
    lines = FIXTURES[language]
    chars = sorted(set("".join(lines)))
    mapping = "\n".join(f"<{ord(c):04X}> <{ord(c):04X}>" for c in chars)
    cmap = ("/CIDInit /ProcSet findresource begin 12 dict begin begincmap\n"
            "/CIDSystemInfo << /Registry (Adobe) /Ordering (UCS) /Supplement 0 >> def\n"
            "/CMapName /Synthetic def /CMapType 2 def\n"
            "1 begincodespacerange <0000> <FFFF> endcodespacerange\n"
            f"{len(chars)} beginbfchar\n{mapping}\nendbfchar\n"
            "endcmap CMapName currentdict /CMap defineresource pop end end").encode("ascii")
    content = ("BT /F1 11 Tf 40 780 Td 18 TL\n" + "\n".join(
        f"<{line.encode('utf-16-be').hex()}> Tj T*" for line in lines) + "\nET").encode("ascii")
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Resources << /Font << /F1 4 0 R >> >> /Contents 7 0 R >>",
        b"<< /Type /Font /Subtype /Type0 /BaseFont /Arial /Encoding /Identity-H /DescendantFonts [5 0 R] /ToUnicode 6 0 R >>",
        b"<< /Type /Font /Subtype /CIDFontType2 /BaseFont /Arial /CIDSystemInfo << /Registry (Adobe) /Ordering (Identity) /Supplement 0 >> /DW 500 /FontDescriptor 8 0 R >>",
        b"<< /Length " + str(len(cmap)).encode() + b" >>\nstream\n" + cmap + b"\nendstream",
        b"<< /Length " + str(len(content)).encode() + b" >>\nstream\n" + content + b"\nendstream",
        b"<< /Type /FontDescriptor /FontName /Arial /Flags 4 /FontBBox [0 -200 1000 900] /ItalicAngle 0 /Ascent 800 /Descent -200 /CapHeight 700 /StemV 80 >>",
    ]
    output = bytearray(b"%PDF-1.7\n")
    offsets = [0]
    for index, obj in enumerate(objects, 1):
        offsets.append(len(output))
        output.extend(f"{index} 0 obj\n".encode() + obj + b"\nendobj\n")
    xref = len(output)
    output.extend(f"xref\n0 {len(offsets)}\n0000000000 65535 f \n".encode())
    for offset in offsets[1:]:
        output.extend(f"{offset:010d} 00000 n \n".encode())
    output.extend(f"trailer << /Size {len(offsets)} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF".encode())
    return bytes(output)


async def main(args):
    settings = get_settings()
    if not settings.llm_api_key:
        print(json.dumps({"status": "BLOCKED", "reason": "LLM_API_KEY_MISSING"}))
        return
    semaphore = asyncio.Semaphore(args.concurrency)
    rows = []

    async def run(name, compact, budget, language, iteration):
        async with semaphore:
            start = time.monotonic()
            row = {"variant": name, "language": language, "iteration": iteration}
            captured = {}
            try:
                content = pdf_fixture(language) if args.file_type == "pdf" else fixture(language)
                segments = TextExtractor().extract_segments(content, args.file_type)
                provider = HttpLlmProvider(settings.llm_endpoint, settings.llm_api_key,
                    settings.llm_model, settings.llm_timeout_seconds,
                    thinking_budget=budget, compact_citations=compact)
                async def generate(prompt):
                    response = await provider.generate_content(prompt)
                    captured.update(response.usage)
                    return response
                result = await LlmClient(generate, settings.llm_timeout_seconds,
                    compact_citations=compact).extract_structured_data(
                    "\n".join(s["text"] for s in segments), "cv", segments)
                skill_keys = {s.casefold() for s in result.skills}
                facts = [all(s.casefold() in skill_keys for s in ("Python", "FastAPI", "SQL", "Docker")),
                         any(p.name == "Task Board" for p in result.projects),
                         any(e.company == "Example Labs" for e in result.experience),
                         bool(result.education)]
                row.update(status="PASS" if all(facts) else "QUALITY_FAIL",
                           expectedFacts=sum(facts), evidenceCount=len(result.evidence))
            except Exception as exc:
                row.update(status="FAIL", errorType=type(exc).__name__)
                if isinstance(exc, httpx.HTTPStatusError):
                    row["httpStatus"] = exc.response.status_code
            row.update(seconds=round(time.monotonic() - start, 3), usage=captured)
            rows.append(row)
            print(json.dumps(row), flush=True)

    variants = [("baseline", False, None), ("thinking-zero", False, 0),
                ("compact-zero", True, 0), ("compact-default", True, None)]
    # Rotate variant order between iterations rather than comparing separate time windows.
    pending = []
    for iteration in range(args.runs):
        ordered = variants[iteration % len(variants):] + variants[:iteration % len(variants)]
        pending.extend(run(name, compact, budget, language, iteration)
            for name, compact, budget in ordered for language in FIXTURES)
    await asyncio.gather(*pending)
    summary = {}
    for name, _, _ in variants:
        samples = [r for r in rows if r["variant"] == name]
        values = sorted(r["seconds"] for r in samples if r["status"] == "PASS")
        summary[name] = {"samples": len(samples), "passed": sum(r["status"] == "PASS" for r in samples),
                         "failed": sum(r["status"] != "PASS" for r in samples),
                         "successP50": statistics.median(values) if values else None,
                         "successP95": values[max(0, math.ceil(.95 * len(values)) - 1)] if values else None}
    report = {"scope": f"synthetic {args.file_type.upper()} extraction+LLM, not E2E", "model": settings.llm_model,
              "concurrency": args.concurrency, "rows": rows, "summary": summary}
    if args.output:
        Path(args.output).write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({"summary": summary}), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--runs", type=int, default=3)
    parser.add_argument("--concurrency", type=int, choices=range(1, 11), default=1)
    parser.add_argument("--output")
    parser.add_argument("--file-type", choices=("pdf", "docx"), default="docx")
    args = parser.parse_args()
    if args.runs < 1:
        parser.error("runs must be positive")
    asyncio.run(main(args))
