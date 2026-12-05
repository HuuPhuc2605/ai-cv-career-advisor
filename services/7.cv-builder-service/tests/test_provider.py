import json
import httpx
from app.clients import Generator, Storage


def test_exact_provider_payload_and_truncated_response_rejected(monkeypatch):
    import pytest
    monkeypatch.setenv('CV_BUILDER_MODEL','fixture-model');monkeypatch.setenv('GEMINI_API_KEY','synthetic')
    payload={'model':'fixture-model','purpose':'cv_builder','profile':{'name':'Synthetic'},'facts':[]}
    seen=[]
    def response(req):
        seen.append(json.loads(req.content))
        return httpx.Response(200,json={'candidates':[{'finishReason':'STOP','content':{'parts':[{'text':'{"sections":[]}'}]}}]})
    generator=Generator(transport=httpx.MockTransport(response))
    assert generator.generate(payload)==[]
    assert json.loads(seen[0]['contents'][0]['parts'][0]['text'])==payload
    assert 'responseJsonSchema' in seen[0]['generationConfig']
    schema=seen[0]['generationConfig']['responseJsonSchema']
    encoded=json.dumps(schema)
    assert not any(k in encoded for k in ('$ref','$defs','maxLength','additionalProperties'))
    assert set(schema['properties']['sections']['items']['required'])=={'id','title','content','citations'}
    with pytest.raises(ValueError):generator.generate({**payload,'model':'changed-model'})
    generator.http.close()


def test_storage_uses_project_key_and_authorization_headers(monkeypatch):
    monkeypatch.setenv('SUPABASE_URL', 'https://fixture.supabase.co')
    monkeypatch.setenv('SUPABASE_SECRET_KEY', 'sb_secret_synthetic')
    captured = {}

    class Client:
        def __init__(self, **kwargs):
            captured.update(kwargs)

    monkeypatch.setattr('app.clients.httpx.Client', Client)
    Storage()

    assert captured['headers'] == {
        'apikey': 'sb_secret_synthetic',
        'Authorization': 'Bearer sb_secret_synthetic',
    }
