"""Authenticated GitHub feature endpoints; no credentials returned to browser."""
import hashlib
import logging
import re
import secrets
from datetime import datetime, timedelta, timezone
from typing import Literal
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field
from cvision_runtime.backend import PersistenceError, api_failure
from app.github_client import GithubConfig, GithubError, GithubClient, token_client
from app.github_evidence import canonical, cv_segments, digest, model_context, preview, validate_suggestions


class Strict(BaseModel):
    model_config = ConfigDict(extra='forbid')


class Callback(Strict):
    code: str = Field(min_length=1, max_length=300)
    state: str = Field(min_length=20, max_length=200)


class JobInput(Strict):
    id: UUID
    cvRevisionId: str = Field(min_length=1, max_length=200, pattern=r'^[A-Za-z0-9_-]+$')
    repositoryIds: list[int] = Field(min_length=1, max_length=3)


class Selection(Strict):
    id: UUID
    role: Literal['mine', 'partial', 'unsure', 'notmine']


class PreviewInput(Strict):
    selections: list[Selection] = Field(min_length=1, max_length=30)
    segmentIds: list[str] = Field(max_length=20)


class Consent(Strict):
    hash: str = Field(pattern=r'^[0-9a-f]{64}$')


def attach_github(app, identity):
    router = APIRouter(prefix='/github')

    def op(user, action, **args):
        try:
            return app.state.github_store.rpc('advisor_github', p_user_id=user, p_action=action, p_args=args)
        except PersistenceError as error:
            code = error.code if re.fullmatch(r'[A-Z0-9]{4,12}', error.code or '') else 'NETWORK'
            logging.getLogger('advisor.github').warning('GitHub persistence action=%s status=%s code=%s',action,error.status,code)
            if error.code not in ('P0002', '42501', '23505', '22023', 'P0001'):
                if code in ('PGRST202','PGRST205','42P01','42883'):
                    raise HTTPException(503, f'Cơ sở dữ liệu GitHub thiếu bảng hoặc RPC ({code}); kiểm tra migration SQL002.') from None
                if code == 'NETWORK':
                    raise HTTPException(503, 'Kết nối cơ sở dữ liệu bị gián đoạn hoặc hết thời gian. Hãy thử lại cùng lượt.') from None
                raise HTTPException(503, f'Chưa lưu được lượt GitHub (mã {code}, bước {action}).') from None
            api_failure(error)

    def configured():
        config = GithubConfig()
        try:
            config.cipher()
        except GithubError as error:
            raise HTTPException(503, error.code) from None
        return config

    def access(user, repos=None):
        config = configured()
        credentials = op(user, 'credentials')
        client = token_client(config, credentials)
        try:
            client.verify(credentials['github_id'], repos or [])
        except Exception:
            client.http.close()
            raise
        return client, credentials

    @app.exception_handler(GithubError)
    async def github_error(_request, error):
        from fastapi.responses import JSONResponse
        return JSONResponse(status_code=409 if error.code in ('PERMISSION_REQUIRED', 'RELINK_REQUIRED', 'QUOTA') else 503,
                            content={'detail': error.code})

    @router.get('/status')
    def status(user: str = Depends(identity)):
        config = GithubConfig()
        if not config.enabled:
            return {'configured': False, 'connected': False}
        config.cipher()
        return {**op(user, 'status'), 'configured': True,
                'installationUrl': f'https://github.com/apps/{config.slug}/installations/new'}

    @router.post('/link')
    def link(user: str = Depends(identity)):
        config = configured()
        state, verifier = secrets.token_urlsafe(32), secrets.token_urlsafe(64)
        op(user, 'oauth_start', hash=hashlib.sha256(state.encode()).hexdigest(),
           verifier=config.cipher().encrypt(verifier.encode()).decode())
        return {'url': config.authorize_url(state, verifier)}

    @router.post('/callback')
    def callback(body: Callback, user: str = Depends(identity)):
        config = configured()
        saved = op(user, 'oauth_consume', hash=hashlib.sha256(body.state.encode()).hexdigest())
        verifier = config.cipher().decrypt(saved['verifier'].encode()).decode()
        token, ttl = config.exchange(body.code, verifier)
        client = GithubClient(token, config.app_id)
        try:
            github_id, login = client.identity()
        finally:
            client.http.close()
        op(user, 'connect', githubId=github_id, login=login, generation=str(uuid4()),
           credential=config.cipher().encrypt(token.encode()).decode(),
           expiresAt=(datetime.now(timezone.utc)+timedelta(seconds=ttl)).isoformat())
        return {'connected': True}

    @router.delete('/connection')
    def disconnect(purge: bool = False, user: str = Depends(identity)):
        return op(user, 'disconnect', purge=purge, generation=str(uuid4()))

    @router.get('/repositories')
    def repositories(user: str = Depends(identity)):
        client, _ = access(user)
        try:
            repos, limited = client.repositories()
            return {'items': list(repos.values())[:500], 'limited': limited or len(repos)>500}
        finally:
            client.http.close()

    @router.get('/jobs')
    def jobs(user: str = Depends(identity)):
        return op(user, 'list')

    @router.post('/jobs', status_code=201)
    def create(body: JobInput, user: str = Depends(identity)):
        if len(set(body.repositoryIds)) != len(body.repositoryIds) or any(i<=0 for i in body.repositoryIds):
            raise HTTPException(422, 'Invalid repositories')
        try:
            existing = op(user, 'read', id=str(body.id))
        except HTTPException as error:
            if error.status_code != 404:
                raise
        else:
            if existing['cv_revision_id'] != body.cvRevisionId or {r['repositoryId'] for r in existing['repos']} != set(body.repositoryIds):
                raise HTTPException(409, 'Request conflict')
            return {'id': existing['id']}
        client, credentials = access(user, [{'repositoryId': i} for i in body.repositoryIds])
        try:
            repos, _ = client.repositories()
            selected = [repos[i] for i in body.repositoryIds]
            for repo in selected:
                try:
                    commits = client.get(f"/repositories/{repo['repositoryId']}/commits", {'per_page': 1})
                except GithubError as error:
                    if error.code == 'EMPTY_REPOSITORY':
                        raise HTTPException(409, f'Repo “{repo["name"]}” chưa có commit. Bỏ chọn repo này hoặc tạo commit đầu tiên rồi thử lại.') from None
                    raise
                if not commits:
                    raise GithubError('EMPTY_REPOSITORY')
                repo['sha'] = commits[0]['sha']
        finally:
            client.http.close()
        return op(user, 'create', id=str(body.id), cvRevisionId=body.cvRevisionId, repos=selected,
                  connectionGeneration=credentials['generation'], generation=str(uuid4()))

    @router.get('/jobs/{job_id}')
    def read(job_id: UUID, user: str = Depends(identity)):
        job = op(user, 'read', id=str(job_id))
        segments = cv_segments(job['cv'])
        job['segments'] = segments
        job['omittedSegments'] = max(0, len(job['cv']['data'].get('sourceSegments', []))-len(segments))
        # Full CV snapshot stays internal; previewable CV segments only.
        del job['cv']
        return job

    @router.delete('/jobs/{job_id}')
    def delete(job_id: UUID, user: str = Depends(identity)):
        return op(user, 'delete', id=str(job_id))

    @router.post('/jobs/{job_id}/retry')
    def retry(job_id: UUID, repository_id: int = Query(alias='repositoryId', gt=0), user: str = Depends(identity)):
        job = op(user, 'read', id=str(job_id))
        if not any(r['repositoryId']==repository_id and r['state']=='FAILED' for r in job['repos']):
            raise HTTPException(409, 'Only failed repositories can retry')
        client, _ = access(user, job['repos'])
        client.http.close()
        return op(user, 'retry', id=str(job_id), repositoryId=repository_id, generation=str(uuid4()))

    @router.post('/jobs/{job_id}/preview')
    def prepare(job_id: UUID, body: PreviewInput, user: str = Depends(identity)):
        job = op(user, 'read', id=str(job_id))
        try:
            payload = preview(job, [s.model_dump(mode='json') for s in body.selections], body.segmentIds)
        except (KeyError, ValueError):
            raise HTTPException(422, 'Selection unavailable') from None
        hash_value = digest(payload)
        op(user, 'preview', id=str(job_id), generation=job['generation'], payload=payload, hash=hash_value)
        return {'payload': payload, 'hash': hash_value, 'json': canonical(payload)}

    @router.post('/jobs/{job_id}/generate')
    def generate(job_id: UUID, body: Consent, user: str = Depends(identity)):
        job = op(user, 'read', id=str(job_id))
        client, _ = access(user, job['repos'])
        client.http.close()
        token = str(uuid4())
        args = dict(id=str(job_id), token=token, hash=body.hash)
        saved = op(user, 'begin_send', **args)
        payload = saved['payload']
        if digest(payload) != body.hash:
            raise HTTPException(409, 'Consent changed')
        try:
            value = app.state.llm.generate(payload)
            result = validate_suggestions(value, payload)
            client, _ = access(user, job['repos'])
            client.http.close()
            op(user, 'finish', **args, result=result)
            return result
        except Exception:
            try:
                op(user, 'fail', **args)
            except Exception:
                pass
            raise HTTPException(503, 'Chưa tạo được gợi ý; dữ liệu đã duyệt vẫn được giữ.') from None

    app.include_router(router)
    # Used by chat before sending provider requests. SQL separately checks generations.
    def verify_chat(user, raw):
        if raw['binding']['kind'] == 'github':
            job = op(user, 'read', id=raw['binding']['githubJobId'])
            client, _ = access(user, job['repos'])
            client.http.close()
    return verify_chat
