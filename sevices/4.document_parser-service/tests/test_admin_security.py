import asyncio
import time
from types import SimpleNamespace
import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import ec
from fastapi import HTTPException
from app.api import documents_router as documents
from app.core import supabase


def test_direct_parser_checks_old_token_against_live_user_state(monkeypatch):
    key=ec.generate_private_key(ec.SECP256R1())
    monkeypatch.setattr(documents,'get_settings',lambda:SimpleNamespace(supabase_url='https://identity.example.invalid',jwt_audience='authenticated'))
    monkeypatch.setattr(documents,'jwks_client',lambda _:SimpleNamespace(get_signing_key_from_jwt=lambda _:SimpleNamespace(key=key.public_key())))
    state={'role':'user','blocked':False}
    monkeypatch.setattr(supabase,'get_supabase',lambda:SimpleNamespace(request=lambda *a,**k:state))
    token=jwt.encode({'sub':'11111111-1111-4111-8111-111111111111','role':'authenticated','aud':'authenticated',
                     'iss':'https://identity.example.invalid/auth/v1','exp':int(time.time())+60},key,algorithm='ES256')
    assert asyncio.run(documents.current_user('Bearer '+token)).startswith('11111111')
    state['blocked']=True
    with pytest.raises(HTTPException) as denied:
        asyncio.run(documents.current_user('Bearer '+token))
    assert denied.value.status_code==403
    def unavailable(*a,**k): raise supabase.SupabaseError(503)
    monkeypatch.setattr(supabase,'get_supabase',lambda:SimpleNamespace(request=unavailable))
    with pytest.raises(HTTPException) as outage:
        asyncio.run(documents.current_user('Bearer '+token))
    assert outage.value.status_code==503
