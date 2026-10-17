"""GitHub App user-token adapter. Fixed hosts, bounded bodies, no source persistence."""
import base64
import hashlib
import json
import os
import re
import time
from datetime import datetime, timezone
from urllib.parse import urlencode

import httpx
from cryptography.fernet import Fernet


class GithubError(Exception):
    def __init__(self, code):
        self.code = code
        super().__init__(code)


class GithubConfig:
    def __init__(self):
        self.client_id = os.getenv('GITHUB_CLIENT_ID', '')
        self.client_secret = os.getenv('GITHUB_CLIENT_SECRET', '')
        self.app_id = os.getenv('GITHUB_APP_ID', '')
        self.slug = os.getenv('GITHUB_APP_SLUG', '')
        self.redirect = os.getenv('GITHUB_REDIRECT_URI', '')
        self.key = os.getenv('GITHUB_TOKEN_KEY', '')

    @property
    def enabled(self):
        return all((self.client_id, self.client_secret, self.app_id, self.slug, self.redirect, self.key))

    def cipher(self):
        if not self.enabled or not self.app_id.isdigit() or not re.fullmatch(r'[a-z0-9-]+', self.slug):
            raise GithubError('APP_NOT_CONFIGURED')
        if not self.redirect.startswith(('https://', 'http://127.0.0.1:', 'http://localhost:')):
            raise GithubError('APP_NOT_CONFIGURED')
        try:
            return Fernet(self.key.encode())
        except ValueError:
            raise GithubError('APP_NOT_CONFIGURED') from None

    def authorize_url(self, state, verifier):
        self.cipher()
        challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b'=').decode()
        return 'https://github.com/login/oauth/authorize?' + urlencode({
            'client_id': self.client_id, 'redirect_uri': self.redirect, 'state': state, 'scope': 'offline_access',
            'code_challenge': challenge, 'code_challenge_method': 'S256'})

    def exchange(self, code, verifier):
        with httpx.Client(timeout=8, follow_redirects=False) as client:
            response = client.post('https://github.com/login/oauth/access_token', headers={'Accept': 'application/json'},
                data={'client_id': self.client_id, 'client_secret': self.client_secret, 'code': code,
                      'redirect_uri': self.redirect, 'code_verifier': verifier})
            if response.status_code != 200 or len(response.content) > 16000:
                raise GithubError('LINK_FAILED')
            data = response.json()
        if not isinstance(data.get('access_token'), str) or data.get('token_type', '').lower() != 'bearer':
            raise GithubError('LINK_FAILED')
        # Intentionally discard refresh token; relink explicitly after max 8h.
        return data['access_token'], min(int(data.get('expires_in', 28800)), 28800)


class GithubClient:
    def __init__(self, token, app_id, transport=None, budget=120, deadline=None):
        self.app_id = int(app_id)
        self.remaining = budget
        self.deadline = deadline or time.monotonic() + 110
        self.http = httpx.Client(base_url='https://api.github.com', timeout=8, follow_redirects=False,
            headers={'Authorization': f'Bearer {token}', 'Accept': 'application/vnd.github+json',
                     'X-GitHub-Api-Version': '2026-03-10'}, transport=transport)

    def get(self, path, params=None):
        if not path.startswith('/') or '://' in path or path.startswith('//'):
            raise GithubError('INVALID_ENDPOINT')
        for attempt in range(3):
            if self.remaining <= 0 or time.monotonic() >= self.deadline:
                raise GithubError('READ_LIMIT')
            self.remaining -= 1
            try:
                with self.http.stream('GET', path, params=params, timeout=max(.1, min(8, self.deadline-time.monotonic()))) as response:
                    status = response.status_code
                    if status == 401:
                        raise GithubError('RELINK_REQUIRED')
                    if status in (403, 429):
                        raise GithubError('QUOTA' if response.headers.get('x-ratelimit-remaining') == '0' or status == 429 else 'PERMISSION_REQUIRED')
                    if status == 404:
                        raise GithubError('PERMISSION_REQUIRED')
                    if status == 409:
                        # GitHub returns 409 (not an empty list) for an empty repo.
                        chunks, size = [], 0
                        for chunk in response.iter_bytes():
                            size += len(chunk)
                            if size > 4096:
                                break
                            chunks.append(chunk)
                        try:
                            message = json.loads(b''.join(chunks)).get('message', '')
                        except (ValueError, AttributeError):
                            message = ''
                        if path.endswith('/commits') and isinstance(message, str) and 'empty' in message.lower():
                            raise GithubError('EMPTY_REPOSITORY')
                        raise GithubError('GITHUB_UNAVAILABLE')
                    if status >= 500:
                        if attempt == 2:
                            raise GithubError('GITHUB_UNAVAILABLE')
                        wait = min(float(response.headers.get('retry-after', '1')), 2)
                    elif status != 200:
                        raise GithubError('GITHUB_UNAVAILABLE')
                    else:
                        chunks, size = [], 0
                        for chunk in response.iter_bytes():
                            size += len(chunk)
                            if size > 8 * 1024 * 1024 or time.monotonic() >= self.deadline:
                                raise GithubError('READ_LIMIT')
                            chunks.append(chunk)
                        return json.loads(b''.join(chunks))
            except httpx.RequestError:
                if attempt == 2:
                    raise GithubError('GITHUB_UNAVAILABLE') from None
                wait = 1
            if time.monotonic() + wait >= self.deadline:
                raise GithubError('READ_LIMIT')
            time.sleep(wait)

    def identity(self):
        user = self.get('/user')
        return int(user['id']), user['login']

    def repositories(self):
        repos = []
        # Deliberately bounded: expose incompleteness instead of silently claiming all.
        installations = self.get('/user/installations', {'per_page': 100})
        partial = installations['total_count'] > 100
        for installation in installations['installations']:
            if int(installation['app_id']) != self.app_id:
                continue
            for page in range(1, 4):
                data = self.get(f"/user/installations/{int(installation['id'])}/repositories", {'per_page': 100, 'page': page})
                for r in data['repositories']:
                    repos.append({'repositoryId': int(r['id']), 'name': r['full_name'], 'private': bool(r['private']),
                                  'fork': bool(r['fork']), 'state': 'QUEUED'})
                if len(data['repositories']) < 100:
                    break
                if page == 3:
                    partial = True
        return {r['repositoryId']: r for r in repos}, partial

    def verify(self, github_id, selected):
        if self.identity()[0] != int(github_id):
            raise GithubError('RELINK_REQUIRED')
        repos, _ = self.repositories()
        if any(int(r['repositoryId']) not in repos for r in selected):
            raise GithubError('PERMISSION_REQUIRED')
        return repos


def token_client(config, credentials, **kwargs):
    try:
        token = config.cipher().decrypt(credentials['credential'].encode()).decode()
        if datetime.fromisoformat(credentials['expires_at'].replace('Z', '+00:00')) <= datetime.now(timezone.utc):
            raise ValueError()
    except Exception:
        raise GithubError('RELINK_REQUIRED') from None
    return GithubClient(token, config.app_id, **kwargs)
