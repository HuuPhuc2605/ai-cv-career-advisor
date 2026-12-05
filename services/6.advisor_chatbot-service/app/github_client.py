"""GitHub App user-token adapter. Fixed hosts, bounded bodies, no source persistence."""
import base64
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
import re
import threading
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
    def __init__(self, token, app_id, transport=None, budget=360, deadline=None):
        self.app_id = int(app_id)
        self.remaining = budget
        self._budget_lock = threading.Lock()
        self.deadline = deadline or time.monotonic() + 22
        self.http = httpx.Client(base_url='https://api.github.com', timeout=4, follow_redirects=False,
            headers={'Authorization': f'Bearer {token}', 'Accept': 'application/vnd.github+json',
                     'X-GitHub-Api-Version': '2026-03-10'}, transport=transport)

    def get(self, path, params=None):
        if not path.startswith('/') or '://' in path or path.startswith('//'):
            raise GithubError('INVALID_ENDPOINT')
        for attempt in range(3):
            with self._budget_lock:
                if self.remaining <= 0 or time.monotonic() >= self.deadline:
                    raise GithubError('READ_LIMIT')
                self.remaining -= 1
            try:
                with self.http.stream('GET', path, params=params, timeout=max(.1, min(4, self.deadline-time.monotonic()))) as response:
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

    def repositories_page(self, cursor=None, page_size=5):
        """Read one small user-visible page without scanning every installation repo."""
        installations = self.get('/user/installations', {'per_page': 100})
        matching = [i for i in installations['installations'] if int(i['app_id']) == self.app_id]
        partial = installations['total_count'] > 100
        install_index, repo_page, offset = 0, 1, 0
        if cursor:
            try:
                decoded = json.loads(base64.urlsafe_b64decode(cursor + '=' * (-len(cursor) % 4)))
                install_index, repo_page, offset = decoded['i'], decoded['p'], decoded.get('o', 0)
                if (not isinstance(install_index, int) or isinstance(install_index, bool)
                        or not isinstance(repo_page, int) or isinstance(repo_page, bool)
                        or not isinstance(offset, int) or isinstance(offset, bool)
                        or install_index < 0 or install_index >= len(matching) or not 1 <= repo_page <= 60
                        or not 0 <= offset < page_size):
                    raise ValueError()
            except (ValueError, KeyError, TypeError, json.JSONDecodeError):
                raise GithubError('INVALID_CURSOR') from None

        items = []
        while install_index < len(matching) and len(items) < page_size:
            installation = matching[install_index]
            data = self.get(f"/user/installations/{int(installation['id'])}/repositories",
                            {'per_page': page_size, 'page': repo_page})
            repos = data.get('repositories', [])
            start = offset
            selected = repos[start:start + page_size-len(items)]
            for repo in selected:
                items.append({'repositoryId': int(repo['id']), 'name': repo['full_name'],
                              'private': bool(repo['private']), 'fork': bool(repo['fork']), 'state': 'QUEUED'})
            consumed = start + len(selected)
            exceeds_page_limit = repo_page >= 60 and repo_page * page_size < int(data.get('total_count', 0))
            has_next_page = repo_page * page_size < int(data.get('total_count', 0)) and not exceeds_page_limit
            partial = partial or exceeds_page_limit
            if len(items) == page_size and consumed < len(repos):
                next_position = {'i': install_index, 'p': repo_page, 'o': consumed}
                token = base64.urlsafe_b64encode(json.dumps(next_position, separators=(',', ':')).encode()).decode().rstrip('=')
                return {'items': items, 'nextCursor': token, 'limited': partial}
            if len(items) == page_size:
                if exceeds_page_limit:
                    install_index += 1
                    if install_index < len(matching):
                        next_position = {'i': install_index, 'p': 1, 'o': 0}
                        token = base64.urlsafe_b64encode(json.dumps(next_position, separators=(',', ':')).encode()).decode().rstrip('=')
                        return {'items': items, 'nextCursor': token, 'limited': True}
                    return {'items': items, 'nextCursor': None, 'limited': True}
                if has_next_page:
                    next_position = {'i': install_index, 'p': repo_page + 1, 'o': 0}
                    token = base64.urlsafe_b64encode(json.dumps(next_position, separators=(',', ':')).encode()).decode().rstrip('=')
                    return {'items': items, 'nextCursor': token, 'limited': partial}
                install_index += 1
                if install_index < len(matching):
                    next_position = {'i': install_index, 'p': 1, 'o': 0}
                    token = base64.urlsafe_b64encode(json.dumps(next_position, separators=(',', ':')).encode()).decode().rstrip('=')
                    return {'items': items, 'nextCursor': token, 'limited': partial}
                return {'items': items, 'nextCursor': None, 'limited': partial}
            if has_next_page:
                repo_page += 1
                offset = 0
                continue
            install_index += 1
            repo_page, offset = 1, 0

        if install_index < len(matching):
            next_position = {'i': install_index, 'p': repo_page}
            token = base64.urlsafe_b64encode(json.dumps(next_position, separators=(',', ':')).encode()).decode().rstrip('=')
            return {'items': items, 'nextCursor': token, 'limited': partial}
        return {'items': items, 'nextCursor': None, 'limited': partial}

    def verify(self, github_id, selected, installation_scope=False):
        if self.identity()[0] != int(github_id):
            raise GithubError('RELINK_REQUIRED')
        if installation_scope:
            # Only untrusted selections at job creation need membership in the
            # installation list. Later checks use the immutable, owner-bound job IDs.
            repos, _ = self.repositories()
            if any(int(r['repositoryId']) not in repos for r in selected):
                raise GithubError('PERMISSION_REQUIRED')
            return repos

        def read_selected(repo):
            repository_id = int(repo['repositoryId'])
            current = self.get(f'/repositories/{repository_id}')
            if int(current.get('id', repository_id)) != repository_id:
                raise GithubError('PERMISSION_REQUIRED')
            return repository_id, {
                **repo,
                'name': current.get('full_name', repo.get('name', '')),
                'private': bool(current.get('private', repo.get('private', False))),
                'fork': bool(current.get('fork', repo.get('fork', False))),
            }

        if not selected:
            return {}
        with ThreadPoolExecutor(max_workers=min(3, len(selected))) as pool:
            verified = dict(pool.map(read_selected, selected))
        return verified


def token_client(config, credentials, **kwargs):
    try:
        token = config.cipher().decrypt(credentials['credential'].encode()).decode()
        if datetime.fromisoformat(credentials['expires_at'].replace('Z', '+00:00')) <= datetime.now(timezone.utc):
            raise ValueError()
    except Exception:
        raise GithubError('RELINK_REQUIRED') from None
    return GithubClient(token, config.app_id, **kwargs)
