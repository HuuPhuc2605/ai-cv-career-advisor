import base64
import hashlib
import json
from cryptography.fernet import Fernet
from app.cache import BootstrapCache


def test_encrypted_user_scoped_cache_invalidation_and_redis_outage():
    class Redis:
        data={}
        def get(self,key):return self.data.get(key)
        def setex(self,key,ttl,value):
            assert ttl==15
            self.data[key]=value
        def delete(self,key):self.data.pop(key,None)
    cache=BootstrapCache();cache.client=Redis()
    cache.cipher=Fernet(base64.urlsafe_b64encode(hashlib.sha256(b'synthetic').digest()))
    value={'drafts':{'items':[{'name':'Sensitive synthetic name'}]}}
    cache.put('owner-a',value)
    assert cache.get('owner-a')==value and cache.get('owner-b') is None
    assert 'Sensitive' not in str(cache.client.data)
    cache.invalidate('owner-a');assert cache.get('owner-a') is None
    cache.client.get=lambda *_: (_ for _ in ()).throw(ConnectionError())
    assert cache.get('owner-a') is None
