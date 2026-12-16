import json
import httpx
import pytest

from app.services.llm_client import LlmClient, LlmProviderResponse, LlmResponseError
from app.schemas.llm_extraction import extraction_schema
from app.services.http_llm_provider import HttpLlmProvider
from app.services.skill_normalizer import SkillNormalizer
from app.repositories.supabase_repositories import SupabaseSkillCatalogRepository
from app.core.supabase import SupabaseClient, SupabaseError


@pytest.mark.parametrize("compact", [True, False])
def test_provider_schema_requires_nonempty_evidence(compact):
    schema = extraction_schema(compact)
    assert "evidence" in schema["required"]
    assert schema["properties"]["evidence"]["minItems"] == 1
    assert "default" not in schema["properties"]["evidence"]


@pytest.mark.asyncio
@pytest.mark.parametrize("role", ["cv", "jd"])
async def test_role_schema_preserves_public_json_and_exact_evidence(role):
    def handler(request):
        schema = json.loads(request.content)["generationConfig"]["responseJsonSchema"]
        props = schema["properties"]
        assert set(schema["required"]) <= set(props)
        if role == "jd":
            assert not {"education", "experience", "projects"} & set(props)
            data = {"skills": ["Python"], "requirements": [
                {"description": "Python required", "evidence": [{"citationId": "c1"}]}]}
        else:
            assert "requirements" not in props and "responsibilities" not in props
            data = {"skills": ["Python"], "education": [], "experience": []}
        data["evidence"] = [{"citationId": "c1"}]
        return httpx.Response(200, json={"candidates": [{"finishReason": "STOP",
            "content": {"parts": [{"text": json.dumps(data)}]}}]})
    provider = HttpLlmProvider("https://example.test", "test", "gemini-3.5-flash-lite", 1,
        compact_citations=True, transport=httpx.MockTransport(handler))
    result = await LlmClient(provider.generate_content, compact_citations=True,
        generate_document=provider.generate_document).extract_structured_data(
            "Python required", role, [{"sourceId": "p1", "text": "Python required"}])
    assert result.document_type == role
    assert result.education == [] and result.experience == []
    assert result.evidence[0].quote == "Python required"
    assert bool(result.requirements) == (role == "jd")


def test_role_schema_leaves_legacy_output_unchanged():
    assert extraction_schema(False, "jd") == extraction_schema(False)


@pytest.mark.asyncio
async def test_gemini3_lite_uses_recommended_sampling_and_minimal_thinking():
    def handler(request):
        config = json.loads(request.content)["generationConfig"]
        assert config["temperature"] == 1
        assert "topP" not in config
        assert config["thinkingConfig"] == {"thinkingLevel":"minimal"}
        return httpx.Response(200, json={"candidates":[{"finishReason":"STOP", "content":{"parts":[{"text":"{}"}]}}]})
    await HttpLlmProvider("https://example.test", "test", "gemini-3.1-flash-lite", 1,
        transport=httpx.MockTransport(handler)).generate_content("synthetic")


@pytest.mark.asyncio
async def test_provider_fails_over_when_primary_model_is_unavailable():
    calls = []

    def handler(request):
        calls.append(request.url.path)
        if request.url.path.endswith("gemini-3.5-flash-lite:generateContent"):
            return httpx.Response(503, request=request, json={"error": {"status": "UNAVAILABLE"}})
        return httpx.Response(200, request=request, json={"candidates": [{
            "finishReason": "STOP", "content": {"parts": [{"text": "{}"}]}
        }]})

    provider = HttpLlmProvider(
        "https://example.test", "test", "gemini-3.5-flash-lite", 1,
        fallback_model="gemini-3.1-flash-lite",
        transport=httpx.MockTransport(handler),
    )
    response = await provider.generate_content("synthetic")

    assert response.finish_reason == "STOP"
    assert calls == [
        "/models/gemini-3.5-flash-lite:generateContent",
        "/models/gemini-3.1-flash-lite:generateContent",
    ]


@pytest.mark.asyncio
async def test_compact_citations_preserve_exact_sources_and_jd_requirements():
    text = "  Python  FastAPI\r\nYêu cầu SQL\n"
    async def generate(prompt):
        assert prompt.count("Python  FastAPI") == 1
        return json.dumps({"education": [], "experience": [], "skills": ["SQL"],
            "evidence": [{"citationId": "c1"}, {"citationId": "c1"}],
            "requirements": [{"description": "SQL", "evidence": [{"citationId": "c2"}]}]})
    result = await LlmClient(generate, compact_citations=True).extract_structured_data(
        text, "jd", [{"sourceId": "p1", "text": text, "location": {"page": 1}}])
    assert result.document_type == "jd"
    assert result.evidence[0].quote == "  Python  FastAPI"
    assert len(result.evidence) == 1
    assert result.requirements[0].evidence[0].quote == "Yêu cầu SQL"
    assert "citationId" not in result.model_dump_json(by_alias=True)
    assert result.source_segments[0]["text"] == text


@pytest.mark.asyncio
@pytest.mark.parametrize("evidence", [[{"citationId": "fake"}], [], [{"sourceId": "p1", "quote": "Python"}]])
async def test_compact_invalid_evidence_is_rejected(evidence):
    async def generate(_):
        return json.dumps({"education": [], "experience": [], "skills": [], "evidence": evidence})
    with pytest.raises(LlmResponseError):
        await LlmClient(generate, compact_citations=True).extract_structured_data(
            "Python", "cv", [{"sourceId": "p1", "text": "Python"}])


@pytest.mark.asyncio
async def test_truncated_json_never_becomes_success_even_if_parseable():
    async def generate(_):
        return LlmProviderResponse('{"education":[],"experience":[],"skills":[]}',
                                   finish_reason="MAX_TOKENS")
    with pytest.raises(LlmResponseError):
        await LlmClient(generate).extract_structured_data("Python")


@pytest.mark.asyncio
async def test_provider_uses_compact_schema_and_preserves_usage_without_thought_text():
    def handler(request):
        config = json.loads(request.content)["generationConfig"]
        assert config["thinkingConfig"] == {"thinkingBudget": 0}
        props = config["responseJsonSchema"]["properties"]
        assert "sourceSegments" not in props
        assert "citationId" in json.dumps(config["responseJsonSchema"])
        return httpx.Response(200, json={"usageMetadata": {"promptTokenCount": 123},
            "candidates": [{"finishReason": "STOP", "content": {"parts": [
                {"text": "private thinking", "thought": True}, {"text": "{}"}]}}]})
    provider = HttpLlmProvider("https://example.test", "test", "gemini-2.5-flash", 1,
        thinking_budget=0, compact_citations=True, transport=httpx.MockTransport(handler))
    response = await provider.generate_content("synthetic")
    assert response.text == "{}"
    assert response.usage == {"promptTokenCount": 123}
    assert response.finish_reason == "STOP"


def test_skill_batch_one_request_preserves_aliases_unknown_and_duplicates():
    calls = []
    def handler(request):
        calls.append(request)
        assert request.url.path == "/rest/v1/rpc/parser_skills_lookup"
        assert json.loads(request.content) == {"p_names": ["custom", "python"]}
        return httpx.Response(200, json={"python": "Python"})
    client = SupabaseClient("https://project.example", "sb_secret_test", transport=httpx.MockTransport(handler))
    catalog = SupabaseSkillCatalogRepository(client)
    normalizer = SkillNormalizer(catalog.find_canonical, catalog.find_many)
    assert normalizer.normalize(["ReactJS", "python", " Python ", "Custom", " "]) == ["Custom", "Python", "React"]
    assert len(calls) == 1
    assert normalizer.normalize(["ReactJS"]) == ["React"]
    assert len(calls) == 1


def test_skill_batch_failure_is_not_silently_treated_as_unknown():
    client = SupabaseClient("https://project.example", "sb_secret_test",
        transport=httpx.MockTransport(lambda _: httpx.Response(503)))
    with pytest.raises(SupabaseError):
        SupabaseSkillCatalogRepository(client).find_many(["python"])


def test_missing_batch_rpc_falls_back_and_probes_only_once_per_minute():
    calls = []
    def handler(request):
        calls.append(request.url.path)
        if request.url.path.endswith("parser_skills_lookup"):
            return httpx.Response(404, json={"code": "PGRST202"})
        return httpx.Response(200, json=[{"id": "1", "name": "Python"}])
    client = SupabaseClient("https://project.example", "sb_secret_test", transport=httpx.MockTransport(handler))
    catalog = SupabaseSkillCatalogRepository(client)
    assert catalog.find_many(["python"]) == {"python": "Python"}
    assert catalog.find_many(["python"]) == {"python": "Python"}
    assert len(calls) == 2  # One capability probe + one reusable metadata snapshot.


@pytest.mark.parametrize("language", ["vi", "en"])
def test_synthetic_pdf_unicode_text_is_not_lost(language):
    from scripts.benchmark_latency import pdf_fixture, FIXTURES
    from app.services.text_extractor import TextExtractor
    assert TextExtractor().extract(pdf_fixture(language), "pdf").splitlines() == FIXTURES[language]
