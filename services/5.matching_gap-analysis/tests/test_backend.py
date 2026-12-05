import httpx
import pytest
from cvision_runtime.backend import Backend, PersistenceError


def test_opaque_backend_key_is_not_sent_as_user_bearer():
    def provider(request):
        assert request.headers['apikey']=='sb_secret_test'
        assert 'authorization' not in request.headers
        return httpx.Response(200,json={'status':'ready'})
    store=Backend('https://example.supabase.co','sb_secret_test',transport=httpx.MockTransport(provider))
    assert store.rpc('matcher_jd_health')['status']=='ready'


def test_malformed_provider_payload_is_dependency_failure():
    store=Backend('https://example.supabase.co','sb_secret_test',
        transport=httpx.MockTransport(lambda request:httpx.Response(200,text='not json')))
    with pytest.raises(PersistenceError) as raised:
        store.rpc('matcher_jd_health')
    assert raised.value.status==502
