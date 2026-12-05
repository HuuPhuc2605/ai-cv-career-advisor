"""Short-lived encrypted presentation metadata; never an authorization cache."""
import base64
import hashlib
import json
import os

from cryptography.fernet import Fernet


class BootstrapCache:
    def __init__(self):
        self.client = None
        self.cipher = None
        url = os.getenv('CV_BUILDER_REDIS_URL')
        key = os.getenv('CV_BUILDER_INTERNAL_KEY', '')
        if url and len(key) >= 32:
            import redis
            self.client = redis.Redis.from_url(url, socket_connect_timeout=0.15, socket_timeout=0.15)
            self.cipher = Fernet(base64.urlsafe_b64encode(hashlib.sha256(key.encode()).digest()))

    def key(self, user):
        return 'cv-builder:bootstrap:v1:' + hashlib.sha256(user.encode()).hexdigest()

    def get(self, user):
        try:
            raw = self.client.get(self.key(user)) if self.client else None
            return json.loads(self.cipher.decrypt(raw, ttl=30)) if raw else None
        except Exception:
            return None

    def put(self, user, value):
        try:
            if self.client:
                self.client.setex(self.key(user), 15, self.cipher.encrypt(json.dumps(value).encode()))
        except Exception:
            pass

    def invalidate(self, user):
        try:
            if self.client:
                self.client.delete(self.key(user))
        except Exception:
            pass

    def close(self):
        if self.client:
            self.client.close()
