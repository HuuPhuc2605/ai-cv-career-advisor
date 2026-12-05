"""Authenticated GitHub feature endpoints; no credentials returned to browser."""
import hashlib
import logging
import re
import secrets
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from typing import Literal
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel, ConfigDict, Field
from cvision_runtime.backend import PersistenceError, api_failure
from app.github_client import GithubConfig, GithubError, GithubClient, token_client
from app.github_evidence import canonical, cv_segments, digest, model_context, preview, validate_suggestions

logger = logging.getLogger('advisor.github')


def log_flow(workflow_id, stage, started, started_ms, **fields):
    """Log one bounded workflow stage without including repository content."""
    ended_ms = int(time.time() * 1000)
    suffix = ''.join(f' {key}={value}' for key, value in fields.items())
    logger.info('flow_timing workflow_id=%s stage=%s start_ms=%s end_ms=%s duration_ms=%.2f%s',
                workflow_id, stage, started_ms, ended_ms,
                (time.perf_counter() - started) * 1000, suffix)


class Strict(BaseModel):
    model_config = ConfigDict(extra='forbid')


class Callback(Strict):
    code: str = Field(min_length=1, max_length=300)
    state: str = Field(min_length=20, max_length=200)


class JobInput(Strict):
    id: UUID
    verifyFresh: bool = False
    cvRevisionId: str | None = Field(None, min_length=1, max_length=200, pattern=r'^[A-Za-z0-9_-]+$')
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

    def access(user, repos=None, include_repositories=False):
        config = configured()
        credentials = op(user, 'credentials')
        client = token_client(config, credentials)
        try:
            verified_repos = client.verify(credentials['github_id'], repos or [], installation_scope=include_repositories)
        except Exception:
            client.http.close()
            raise
        return (client, credentials, verified_repos) if include_repositories else (client, credentials)

    @app.exception_handler(GithubError)
    async def github_error(_request, error):
        from fastapi.responses import JSONResponse
        status = 400 if error.code == 'INVALID_CURSOR' else 409 if error.code in ('PERMISSION_REQUIRED', 'RELINK_REQUIRED', 'QUOTA') else 503
        return JSONResponse(status_code=status,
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
    def repositories(cursor: str | None = Query(None, max_length=256), user: str = Depends(identity)):
        # The credential is already bound to this authenticated owner. Listing the
        # token's installations is sufficient; identity+full-repository verification
        # here used to scan every repo twice before returning the first result.
        credentials = op(user, 'credentials')
        client = token_client(configured(), credentials)
        try:
            return client.repositories_page(cursor)
        finally:
            client.http.close()

    @router.get('/jobs')
    def jobs(user: str = Depends(identity)):
        return op(user, 'list')

    @router.get('/jobs/{job_id}/status')
    def job_status(job_id: UUID, user: str = Depends(identity)):
        try:
            return app.state.github_store.rpc('advisor_github_job_status', p_user_id=user, p_job_id=str(job_id))
        except PersistenceError as error:
            # Older deployments may not have the compact status RPC migration yet.
            # The existing owner-scoped read action has the same authorization and
            # provides a safe compatibility path until PostgREST sees the migration.
            if error.code in ('PGRST202', '42883'):
                logger.warning('GitHub status RPC unavailable; using owner-scoped read fallback code=%s', error.code)
                job = op(user, 'read', id=str(job_id))
                return {
                    'id': job['id'],
                    'state': job['state'],
                    'usable': job.get('usable') is True,
                    'repos': [{key: repo[key] for key in ('repositoryId', 'name', 'state', 'sha', 'error', 'scope') if key in repo}
                              for repo in job.get('repos', [])],
                }
            api_failure(error)

    @router.post('/jobs', status_code=201)
    def create(body: JobInput, request: Request, user: str = Depends(identity)):
        request.state.workflow_id = str(body.id)
        if len(set(body.repositoryIds)) != len(body.repositoryIds) or any(i<=0 for i in body.repositoryIds):
            raise HTTPException(422, 'Invalid repositories')
        try:
            existing = op(user, 'read', id=str(body.id))
        except HTTPException as error:
            if error.status_code != 404 or body.verifyFresh:
                raise
        else:
            if existing['cv_revision_id'] != body.cvRevisionId or {r['repositoryId'] for r in existing['repos']} != set(body.repositoryIds):
                raise HTTPException(409, 'Request conflict')
            if body.verifyFresh:
                if not existing.get('usable'):
                    raise HTTPException(409, 'RELINK_REQUIRED')
                # A REVIEW job may still contain only failed repositories. Do
                # not treat that terminal state as reusable evidence: the UI
                # must receive stale=True and create a fresh read job instead
                # of reaching Builder and failing later with a source 409.
                if any(repo.get('state') != 'COMPLETED' for repo in existing.get('repos', [])):
                    current = op(user, 'read', id=str(body.id))
                    if not current.get('usable') or current['generation'] != existing['generation']:
                        raise HTTPException(409, 'RELINK_REQUIRED')
                    return {'id': existing['id'], 'state': current['state'], 'stale': True}
                client, credentials = access(user, existing['repos'])
                try:
                    if credentials['generation'] != existing['connection_generation']:
                        raise HTTPException(409, 'RELINK_REQUIRED')
                    def unchanged(repo):
                        commits = client.get(f"/repositories/{repo['repositoryId']}/commits", {'per_page': 1})
                        return bool(commits) and commits[0]['sha'] == repo['sha']
                    with ThreadPoolExecutor(max_workers=len(existing['repos'])) as pool:
                        fresh = all(pool.map(unchanged, existing['repos']))
                finally:
                    client.http.close()
                # Recheck deletion/unlink after external IO; never resurrect a job.
                # Use the existing owner-bound read RPC; compact status is an
                # optional rollout migration and must not gate activating a job.
                current = op(user, 'read', id=str(body.id))
                if not current.get('usable') or current['generation'] != existing['generation']:
                    raise HTTPException(409, 'RELINK_REQUIRED')
                return {'id': existing['id'], 'state': current['state'], 'stale': not fresh}
            return {'id': existing['id']}
        started, started_ms = time.perf_counter(), int(time.time() * 1000)
        client, credentials, repos = access(user, [{'repositoryId': i} for i in body.repositoryIds], include_repositories=True)
        log_flow(str(body.id), 'github_permission_precheck', started, started_ms, repos=len(body.repositoryIds))
        try:
            selected = [repos[i] for i in body.repositoryIds]
            started, started_ms = time.perf_counter(), int(time.time() * 1000)
            def pin_commit(repo):
                try:
                    commits = client.get(f"/repositories/{repo['repositoryId']}/commits", {'per_page': 1})
                except GithubError as error:
                    if error.code == 'EMPTY_REPOSITORY':
                        raise HTTPException(409, f'Repo “{repo["name"]}” chưa có commit. Bỏ chọn repo này hoặc tạo commit đầu tiên rồi thử lại.') from None
                    raise
                if not commits:
                    raise GithubError('EMPTY_REPOSITORY')
                repo['sha'] = commits[0]['sha']
                return repo
            with ThreadPoolExecutor(max_workers=min(3, len(selected))) as pool:
                selected = list(pool.map(pin_commit, selected))
            log_flow(str(body.id), 'github_pin_commits', started, started_ms, repos=len(selected))
        finally:
            client.http.close()
        started, started_ms = time.perf_counter(), int(time.time() * 1000)
        result = op(user, 'create', id=str(body.id), cvRevisionId=body.cvRevisionId, repos=selected,
                    connectionGeneration=credentials['generation'], generation=str(uuid4()))
        log_flow(str(body.id), 'github_job_enqueue', started, started_ms, repos=len(selected))
        return result

    @router.get('/jobs/{job_id}')
    def read(job_id: UUID, user: str = Depends(identity)):
        job = op(user, 'read', id=str(job_id))
        cv = job.get('cv') or {'data': {}}
        segments = cv_segments(cv)
        job['segments'] = segments
        job['omittedSegments'] = max(0, len(cv['data'].get('sourceSegments', []))-len(segments))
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
        if job.get('cv') is None:
            raise HTTPException(409, 'Lượt chỉ đọc repo được sử dụng tại Tạo CV & PDF.')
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
            started = time.perf_counter()
            try:
                value = app.state.llm.generate(payload)
            finally:
                logging.getLogger('advisor.github').info('stage_timing stage=gemini_generation duration_ms=%.2f',
                                                         (time.perf_counter()-started)*1000)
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
    from app.builder_evidence_api import attach_builder_evidence
    attach_builder_evidence(app, access)
    # Used by chat before sending provider requests. SQL separately checks generations.
    def verify_chat(user, raw):
        if raw['binding']['kind'] == 'github':
            job = op(user, 'read', id=raw['binding']['githubJobId'])
            client, _ = access(user, job['repos'])
            client.http.close()
    return verify_chat
