import json
from contextlib import nullcontext
from types import SimpleNamespace

import pytest

from app.services.llm_client import LlmClient
from app.services.text_extractor import TextExtractor


@pytest.mark.asyncio
async def test_pdf_nul_replacement_preserves_locations_and_valid_citations(monkeypatch):
    text = "Python\x00 FastAPI\nTiếng Việt"
    document = SimpleNamespace(pages=[SimpleNamespace(extract_text=lambda: text)])
    monkeypatch.setattr("app.services.text_extractor.pdfplumber.open",
                        lambda _: nullcontext(document))
    extractor = TextExtractor()
    segments = extractor.extract_segments(b"synthetic", "pdf")
    expected = text.replace("\x00", "\ufffd")
    assert extractor.extract(b"synthetic", "PDF") == expected
    assert segments == [{"sourceId": "page-1", "text": expected,
                         "location": {"page": 1}}]
    assert len(expected) == len(text)

    async def generate(prompt):
        assert "\\u0000" not in prompt
        return json.dumps({"education": [], "experience": [], "skills": ["Python"],
                           "evidence": [{"citationId": "c1"}]})

    result = await LlmClient(generate, compact_citations=True).extract_structured_data(
        expected, "cv", segments)
    payload = result.model_dump(mode="json", by_alias=True)
    assert payload["evidence"][0]["quote"] == "Python\ufffd FastAPI"
    assert "\\u0000" not in json.dumps(payload)
