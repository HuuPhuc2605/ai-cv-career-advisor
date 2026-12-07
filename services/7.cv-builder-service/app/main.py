"""Owner-bound CV authoring. Slow work uses durable jobs, never request tasks."""
import os
import logging
import re
import time
from contextlib import asynccontextmanager
from uuid import UUID, uuid4
import uuid
from concurrent.futures import ThreadPoolExecutor

import httpx
from dotenv import load_dotenv
from fastapi import Depends, FastAPI, HTTPException, Request, Response
from pydantic import Field
from cvision_runtime.backend import Backend, PersistenceError, api_failure, current_user
from app.clients import Sources, Storage
from app.cache import BootstrapCache
from app.config import configure_runtime
from app.domain import (Strict, Profile, Selection, Section, _structured_profile,
                        canonical, compare, hydrate_legacy_draft, initial_sections,
                        prepare, validate_sections, digest)
from app.correlation import correlation_middleware


class Create(Strict):
    id: UUID
    githubJobId: UUID
    cvRevisionId: str | None = Field(None, min_length=1, max_length=200, pattern=r'^[A-Za-z0-9_-]+$')


class Version(Strict):
    expectedVersion: int = Field(ge=1)


class LayoutPreview(Version):
    profile: Profile
    selections: list[Selection] = Field(max_length=90)
    sections: list[Section] = Field(max_length=30)


class Save(LayoutPreview):
    requestId: UUID


class Generate(Version):
    requestId: UUID
    hash: str = Field(pattern=r'^[0-9a-f]{64}$')
    acceptPartial: bool = False


class Export(Version):
    requestId: UUID


class GithubJobDelete(Strict):
    ids: list[UUID] | None = Field(None, min_length=1, max_length=500)


def create_app(store=None, sources=None, storage=None, identity=current_user):
    @asynccontextmanager
    async def lifespan(app):
        load_dotenv(override=False)
        if store is None:
            configure_runtime()
        app.state.store = store or Backend(os.environ['SUPABASE_URL'], os.environ['SUPABASE_SECRET_KEY'])
        if not store:
            import httpx
            app.state.store.http.timeout = httpx.Timeout(5)
        app.state.sources = sources or Sources()
        app.state.storage = storage or Storage()
        app.state.cache = BootstrapCache()
        try:
            yield
        finally:
            app.state.cache.close()
            for obj in (app.state.store, app.state.sources, app.state.storage):
                if hasattr(obj, 'http'):
                    obj.http.close()
    app = FastAPI(title='CVision AI CV Builder', lifespan=lifespan)
    app.middleware('http')(correlation_middleware)
    logger = logging.getLogger('cv_builder.http')

    @app.middleware('http')
    async def request_timing(request: Request, call_next):
        started = time.perf_counter()
        started_ms = int(time.time() * 1000)
        status = 500
        try:
            response = await call_next(request)
            status = response.status_code
            return response
        finally:
            route = request.scope.get('route')
            path = route.path if route else 'unmatched'
            workflow_id = request.headers.get('x-cv-workflow-id', '')
            try:
                workflow_id = str(uuid.UUID(workflow_id))
            except (ValueError, AttributeError):
                workflow_id = path.rsplit('/', 1)[-1] if path.startswith('/cv-builder/jobs/') else ''
            end_ms = int(time.time() * 1000)
            logger.info('request_timing route=%s method=%s status=%s workflow_id=%s start_ms=%s end_ms=%s duration_ms=%.2f',
                        path, request.method, status, workflow_id, started_ms, end_ms, (time.perf_counter()-started)*1000)

    def op(user, action, **args):
        try:
            if action in ('create','save','delete'):
                app.state.cache.invalidate(user)
            result = app.state.store.rpc('cv_builder_operation', p_user_id=user, p_action=action, p_args=args)
            if action in ('create','save','delete'):
                app.state.cache.invalidate(user)
            return result
        except PersistenceError as error:
            code = error.code if re.fullmatch(r'[A-Z0-9]{4,12}', error.code or '') else 'NETWORK'
            logger.warning('CV Builder persistence failure action=%s status=%s code=%s', action, error.status, code)
            if code in ('PGRST202', 'PGRST205', '42P01', '42883'):
                raise HTTPException(503, f'CV Builder database function/table missing ({code}); apply the Builder migrations.') from None
            if code == 'NETWORK':
                raise HTTPException(503, 'CV Builder database unavailable; check the Supabase connection and retry.') from None
            if code in ('P0002', '42501', '23505', '22023', 'P0001'):
                if code == '22023' and action == 'approve':
                    raise HTTPException(409, 'CV or source changed before approval. Reload the draft and review it again.') from None
                api_failure(error)
            raise HTTPException(503, f'CV Builder database operation failed (action={action}, code={code}).') from None

    def verify(user, draft, live=False, allow_unavailable_snapshot=False):
        try:
            if live:
                source = app.state.sources.evidence(user, draft['github_job_id'])
            else:
                app.state.store.rpc('cv_builder_check_source', p_user=user, p_draft=draft['id'])
                return draft['source']
        except PersistenceError as error:
            code = error.code if re.fullmatch(r'[A-Z0-9]{4,12}', error.code or '') else 'NETWORK'
            logger.warning('CV Builder source verification failed live=%s status=%s code=%s', live, error.status, code)
            if code in ('PGRST202', 'PGRST205', '42883'):
                raise HTTPException(503, 'CV Builder chưa đủ migration để kiểm tra nguồn; chạy preflight và áp migration Builder.') from None
            if code == '22023':
                raise HTTPException(409, 'Bằng chứng GitHub hoặc CV nguồn đã thay đổi; tạo hồ sơ từ lượt thu thập mới.') from None
            if code == 'P0002' and allow_unavailable_snapshot:
                logger.info('CV Builder preview using owner-scoped draft snapshot while source is unavailable')
                return draft['source']
            raise HTTPException(409, 'Nguồn GitHub chưa khả dụng; kiểm tra liên kết/quyền và thử lại.') from None
        except Exception:
            raise HTTPException(409, 'Nguồn GitHub chưa khả dụng; kiểm tra liên kết/quyền và thử lại.') from None
        if source != draft['source']:
            raise HTTPException(409, 'Bằng chứng đã thay đổi; tạo hồ sơ từ lượt thu thập mới.')
        return source

    def pdf_metadata(user, job_id):
        try:
            return app.state.store.rpc('cv_builder_pdf_metadata', p_user=user, p_job=job_id,
                p_version=None, p_revision=None)
        except PersistenceError as error:
            # Keep PDF preview/download available on databases that have not
            # received the compact metadata migration yet. Every lookup stays
            # owner scoped, and the same source fence is applied before/after IO.
            if error.code not in ('PGRST202', '42883', 'P0002'):
                api_failure(error)
            logger.warning('CV Builder PDF metadata RPC unavailable; using owner-scoped fallback code=%s', error.code)
            job = op(user, 'job', id=job_id)
            if (job.get('kind') != 'export' or job.get('state') != 'COMPLETED'
                    or not job.get('object_key')):
                raise HTTPException(409, 'PDF chưa sẵn sàng hoặc đã cũ; hãy xuất lại PDF.') from None
            draft = op(user, 'read', draftId=job['draft_id'])
            if (draft.get('deleted_at') is not None or draft.get('approved_revision') is None
                    or job.get('input_version') != draft.get('version')):
                raise HTTPException(409, 'PDF chưa sẵn sàng hoặc đã cũ; hãy xuất lại PDF.') from None
            source = verify(user, draft, allow_unavailable_snapshot=True)
            return {'draft_id': draft['id'], 'github_job_id': draft['github_job_id'],
                'version': draft['version'], 'approved_revision': draft['approved_revision'],
                'source': source, 'object_key': job['object_key']}

    def list_drafts(user):
        try:
            return app.state.store.rpc('cv_builder_draft_list', p_user=user)
        except PersistenceError as error:
            if error.code in ('PGRST202','42883'):
                # Compatibility with deployments before the labeled draft-list RPC.
                return op(user,'list')
            api_failure(error)

    def project_of(user, draft):
        # Purposes for technology bullets; unavailable evidence falls back to level-based labels.
        try:
            return app.state.sources.project_evidence(user, draft['github_job_id'])
        except Exception as error:
            logger.warning('CV Builder project evidence unavailable type=%s status=%s', type(error).__name__,
                           getattr(getattr(error, 'response', None), 'status_code', None))
            return None

    def payload(draft, user=None):
        try:
            return prepare(draft, os.environ['CV_BUILDER_MODEL'], project_of(user, draft) if user else None)
        except (ValueError, KeyError):
            raise HTTPException(422, 'Kiểm tra thông tin bắt buộc, lựa chọn bằng chứng và giới hạn nội dung.') from None

    def appearance_only_save(draft, body):
        """Allow old drafts to change presentation without rereading stale sources."""
        stored = Profile.model_validate(draft.get('profile') or {}).model_dump(mode='json')
        incoming = body.profile.model_dump(mode='json')
        for key in ('accentColor', 'photoData', 'headlineDetails'):
            stored.pop(key, None)
            incoming.pop(key, None)
        return (canonical(stored) == canonical(incoming)
                and canonical(draft.get('selections') or []) == canonical([item.model_dump(mode='json') for item in body.selections])
                and canonical(draft.get('sections') or []) == canonical([item.model_dump(mode='json') for item in body.sections]))

    @app.get('/health')
    def health():
        return {'status': 'ok', 'service': 'cv-builder'}

    @app.get('/ready')
    def ready():
        result = op('', 'health')
        try:
            app.state.storage.ready()
        except Exception:
            raise HTTPException(503, 'Private export storage unavailable') from None
        return result

    @app.get('/cv-builder/drafts')
    def drafts(user: str = Depends(identity)):
        return list_drafts(user)

    @app.delete('/cv-builder/github-jobs')
    def delete_github_jobs(body: GithubJobDelete | None = None, user: str = Depends(identity)):
        try:
            result = app.state.store.rpc('advisor_github_delete_jobs', p_user_id=user,
                p_job_ids=[str(job_id) for job_id in body.ids] if body and body.ids else None)
        except PersistenceError as error:
            api_failure(error)
        app.state.cache.invalidate(user)
        return result

    @app.get('/cv-builder/bootstrap')
    def bootstrap(user: str = Depends(identity)):
        cached = app.state.cache.get(user)
        if cached is not None:
            return cached
        def rpc(name, **args):
            return app.state.store.rpc(name, **args)
        try:
            with ThreadPoolExecutor(max_workers=4) as pool:
                drafts = pool.submit(list_drafts, user)
                cvs = pool.submit(rpc, 'parser_advisor_revisions', p_user_id=user, p_before=None)
                jobs = pool.submit(rpc, 'advisor_github', p_user_id=user, p_action='list', p_args={})
                status = pool.submit(rpc, 'advisor_github', p_user_id=user, p_action='status', p_args={})
                value = {'drafts':drafts.result(), 'cvs':cvs.result(), 'jobs':jobs.result(), 'status':status.result()}
            app.state.cache.put(user, value)
            return value
        except PersistenceError as error:
            api_failure(error)

    @app.get('/cv-builder/deletions/{draft_id}')
    def deletion(draft_id: UUID, user: str = Depends(identity)):
        return op(user, 'deletion_status', draftId=str(draft_id))

    @app.post('/cv-builder/drafts', status_code=201)
    def create(body: Create, user: str = Depends(identity)):
        try:
            evidence = app.state.sources.evidence(user, str(body.githubJobId))
            repos = evidence.get('repos') if isinstance(evidence, dict) else None
            if not isinstance(repos, list) or not any(
                isinstance(repo, dict) and repo.get('state') == 'COMPLETED'
                for repo in repos
            ):
                raise HTTPException(409, 'Repository evidence is not ready; read at least one repository successfully.')
        except HTTPException:
            raise
        except httpx.HTTPStatusError as error:
            status = error.response.status_code
            # Advisor maps a missing/expired GitHub source (P0002) to 404.
            # That is a client-side source conflict, not an unavailable Builder
            # service. Returning 503 here made an expired GitHub connection look
            # like a Docker outage and caused the UI to retry the same request.
            if status == 404:
                raise HTTPException(
                    409,
                    'GitHub connection expired or repository evidence is unavailable; '
                    'reconnect GitHub and read the repository again.',
                ) from None
            if status in (401, 403, 409):
                detail = ''
                try:
                    payload = error.response.json()
                    if isinstance(payload, dict) and isinstance(payload.get('detail'), str):
                        detail = payload['detail']
                except (ValueError, TypeError):
                    pass
                if detail:
                    raise HTTPException(409, detail) from None
                raise HTTPException(409, 'Repo evidence is not ready or access changed.') from None
            raise HTTPException(503, 'Repository evidence service is unavailable.') from None
        except (httpx.RequestError, TimeoutError):
            raise HTTPException(503, 'Repository evidence service is unavailable.') from None
        except Exception:
            raise HTTPException(503, 'Repository evidence service is unavailable.') from None
        args = body.model_dump(mode='json', exclude_none=True)
        args['draftId'] = args.pop('id')
        # Seed exact CV source text to retain awards/languages/other sections.
        sections = []
        if body.cvRevisionId:
            try:
                cv = app.state.store.rpc('advisor_context', p_user_id=user, p_context={'kind': 'cv', 'cvRevisionId': body.cvRevisionId})['cv']
                sections = initial_sections(cv)
                if not sections:
                    from app.domain import segments
                    sections = [{'id': 'original-' + str(i), 'title': 'CV gốc · ' + str(i+1),
                                 'content': s['text'], 'citations': [s['id']]} for i, s in enumerate(segments(cv))]
                if len(sections) > 30 or sum(len(s['content']) for s in sections) > 40000:
                    raise HTTPException(422, 'CV quá dài cho bản đầu; giữ nguyên bản gốc và rút gọn đầu vào.')
                args['profile'] = Profile.model_validate(_structured_profile(cv)).model_dump(mode='json')
            except PersistenceError as error:
                api_failure(error)
        created = op(user, 'create', **args, sections=sections)
        # Older Builder SQL versions ignored profile in the create payload and
        # returned a draft with an empty profile. Seed it through the existing
        # save contract so deployed databases do not lose CV header/content.
        if body.cvRevisionId and args.get('profile'):
            stored = created.get('profile') if isinstance(created, dict) else None
            stored = stored if isinstance(stored, dict) else {}
            stored_profile = Profile.model_validate(stored).model_dump(mode='json')
            desired_profile = args['profile']
            merged_profile = dict(stored_profile)
            needs_seed = False
            for key in ('name', 'targetRole', 'summary', 'experience', 'education', 'projects',
                        'achievements', 'languages', 'skills', 'language'):
                if not merged_profile.get(key) and desired_profile.get(key):
                    merged_profile[key] = desired_profile[key]
                    needs_seed = True
            for key in merged_profile['contact']:
                if not merged_profile['contact'].get(key) and desired_profile.get('contact', {}).get(key):
                    merged_profile['contact'][key] = desired_profile['contact'][key]
                    needs_seed = True
            if needs_seed:
                created = op(user, 'save', draftId=args['draftId'],
                             expectedVersion=created['version'], requestId=str(uuid4()),
                             profile=merged_profile, selections=[], sections=sections)
        return created

    @app.get('/cv-builder/drafts/{draft_id}')
    def read(draft_id: UUID, user: str = Depends(identity)):
        draft = op(user, 'read', draftId=str(draft_id))
        draft, _ = hydrate_legacy_draft(draft)
        draft['comparison'] = compare(draft['source'], draft.get('cv'))
        return draft

    @app.put('/cv-builder/drafts/{draft_id}')
    def save(draft_id: UUID, body: Save, user: str = Depends(identity)):
        draft = op(user, 'read', draftId=str(draft_id))
        if appearance_only_save(draft, body):
            try:
                return app.state.store.rpc('cv_builder_save_appearance', p_user_id=user, p_draft=str(draft_id),
                    p_expected_version=body.expectedVersion, p_request_id=str(body.requestId),
                    p_profile=body.profile.model_dump(mode='json'))
            except PersistenceError as error:
                # Keep older deployments usable while the appearance-only RPC
                # migration is rolling out. The normal save path below still
                # performs the live source/version checks before writing.
                if error.code not in ('PGRST202', 'PGRST205', '42P01', '42883'):
                    api_failure(error)
                logger.warning('CV Builder appearance-save RPC unavailable; using full-save fallback code=%s', error.code)
        verify(user, draft)
        update = body.model_dump(mode='json')
        try:
            # Allow partial profile during editing; validate source refs only when complete.
            available = {f['id'] for f in compare(draft['source'], draft.get('cv'))}
            if len({s.id for s in body.selections}) != len(body.selections) or any(s.id not in available for s in body.selections):
                raise ValueError()
            # Saving is an editable-draft operation. During a CV merge the
            # user may temporarily have a section whose provenance is not yet
            # aligned with the current evidence selections. Enforce the
            # strict provenance/numeric-claim fence at preview, generate and
            # approve instead of turning an ordinary save into an opaque 422.
            # Pydantic has already enforced the section shape and the checks
            # above still enforce selection IDs and ownership/version fences.
        except ValueError:
            raise HTTPException(422, 'Nội dung hoặc dẫn chứng không hợp lệ.') from None
        return op(user, 'save', draftId=str(draft_id), **update)

    @app.post('/cv-builder/drafts/{draft_id}/preview')
    def preview(draft_id: UUID, body: Version, user: str = Depends(identity)):
        draft = op(user, 'read', draftId=str(draft_id))
        verify(user, draft)
        value = payload(draft, user)
        return op(user, 'preview', draftId=str(draft_id), expectedVersion=body.expectedVersion, payload=value, hash=digest(value))

    @app.post('/cv-builder/drafts/{draft_id}/generate', status_code=202)
    def generate(draft_id: UUID, body: Generate, user: str = Depends(identity)):
        draft = op(user, 'read', draftId=str(draft_id))
        verify(user, draft, live=True)
        if draft['version'] == body.expectedVersion and digest(payload(draft, user)) != body.hash:
            raise HTTPException(409, 'Dữ liệu hoặc cấu hình đã thay đổi; xem và đồng ý lại.')
        hydrated, hydrated_changed = hydrate_legacy_draft(draft)
        generate_args = body.model_dump(mode='json')
        if hydrated_changed and not draft.get('approved_revision'):
            draft = op(user, 'save', draftId=str(draft_id), expectedVersion=draft['version'],
                       requestId=str(uuid4()), profile=hydrated['profile'],
                       selections=draft.get('selections', []), sections=hydrated['sections'])
            generate_args['expectedVersion'] = draft['version']
            generate_args['hash'] = digest(payload(draft, user))
        return op(user, 'generate', draftId=str(draft_id), **generate_args)

    @app.post('/cv-builder/drafts/{draft_id}/pdf-preview')
    def preview_pdf(draft_id: UUID, body: LayoutPreview, user: str = Depends(identity)):
        from app.pdf import render
        draft = op(user, 'read', draftId=str(draft_id))
        verify(user, draft, allow_unavailable_snapshot=True)
        if draft['version'] != body.expectedVersion:
            raise HTTPException(409, 'CV đã thay đổi; đọc lại bản đã lưu trước khi xem trước.')
        candidate = {**draft, **body.model_dump(mode='json')}
        prepared = payload(candidate)
        try:
            if body.sections:
                validate_sections(candidate['sections'], prepared, allow_owner_project_text=True)
        except ValueError:
            raise HTTPException(422, 'Nội dung hoặc dẫn chứng không hợp lệ.') from None
        data = render(candidate)
        current = op(user, 'read', draftId=str(draft_id))
        verify(user, current, allow_unavailable_snapshot=True)
        if current['version'] != draft['version']:
            raise HTTPException(409, 'CV đã thay đổi trong khi dựng bản xem trước; hãy thử lại.')
        return Response(data, media_type='application/pdf', headers={'Cache-Control': 'no-store',
            'Content-Disposition': 'inline; filename="CV-preview.pdf"'})

    @app.post('/cv-builder/drafts/{draft_id}/approve')
    def approve(draft_id: UUID, body: Version, user: str = Depends(identity)):
        draft = op(user, 'read', draftId=str(draft_id))
        try:
            validate_sections(draft['sections'], payload(draft), allow_owner_project_text=True)
        except ValueError:
            raise HTTPException(422, 'Kiểm tra nội dung và dẫn chứng trước khi duyệt.') from None
        revision_id, content_hash = str(uuid4()), digest({'profile': draft['profile'], 'sections': draft['sections']})
        try:
            verify(user, draft)
        except HTTPException as error:
            if error.status_code != 409:
                raise
            # A legacy draft can have a stale source after an appearance-only
            # save. The snapshot RPC checks that content/sections still match
            # the last approved revision before allowing this fallback.
            try:
                return app.state.store.rpc('cv_builder_approve_snapshot', p_user_id=user, p_draft=str(draft_id),
                    p_expected_version=body.expectedVersion, p_revision_id=revision_id,
                    p_content_hash=content_hash)
            except PersistenceError as snapshot_error:
                if snapshot_error.code in ('PGRST202', 'PGRST205', '42883'):
                    raise HTTPException(503, 'CV Builder thiếu migration duyệt snapshot cũ; chạy migration 202610280002 rồi thử lại.') from None
                api_failure(snapshot_error)
        return op(user, 'approve', draftId=str(draft_id), expectedVersion=body.expectedVersion,
                  revisionId=revision_id, contentHash=content_hash)

    @app.post('/cv-builder/drafts/{draft_id}/export', status_code=202)
    def export(draft_id: UUID, body: Export, user: str = Depends(identity)):
        draft = op(user, 'read', draftId=str(draft_id))
        if not draft.get('approved_revision'):
            raise HTTPException(409, 'Cần duyệt CV trước khi xuất PDF.')
        try:
            return app.state.store.rpc('cv_builder_create_export_snapshot', p_user_id=user,
                p_draft=str(draft_id), p_expected_version=body.expectedVersion,
                p_request_id=str(body.requestId))
        except PersistenceError as error:
            if error.code in ('PGRST202', 'PGRST205', '42883'):
                raise HTTPException(503, 'CV Builder thiếu migration xuất PDF snapshot; chạy migration 202610280004 rồi thử lại.') from None
            api_failure(error)

    @app.get('/cv-builder/jobs/{job_id}')
    def job(job_id: UUID, user: str = Depends(identity)):
        return op(user, 'job', id=str(job_id))

    @app.get('/cv-builder/jobs/{job_id}/status')
    def job_status(job_id: UUID, user: str = Depends(identity)):
        try:
            return app.state.store.rpc('cv_builder_job_status', p_user=user, p_job=str(job_id))
        except PersistenceError as error:
            # Older deployments may not have the compact status RPC migration.
            # Fall back to the existing owner-scoped operation and return only
            # fields required by the polling UI.
            if error.code in ('PGRST202', '42883'):
                logger.warning('CV Builder compact status RPC unavailable; using owner-scoped job fallback code=%s',
                               error.code)
                try:
                    job = op(user, 'job', id=str(job_id))
                except HTTPException as fallback_error:
                    # A missing job must not leave clients polling forever.
                    if fallback_error.status_code == 404 or 'P0002' in str(fallback_error.detail):
                        raise HTTPException(404, 'Job xuất PDF không còn tồn tại; hãy tạo lại PDF.') from None
                    raise
                return {
                    'id': job['id'],
                    'state': job['state'],
                    'kind': job['kind'],
                    'input_version': job['input_version'],
                    'error_code': job.get('error_code'),
                }
            api_failure(error)

    @app.get('/cv-builder/jobs/{job_id}/pdf')
    def pdf(job_id: UUID, user: str = Depends(identity)):
        started = time.perf_counter()
        workflow_id = ''
        metadata = pdf_metadata(user, str(job_id))
        draft = op(user, 'read', draftId=metadata['draft_id'])
        verify(user, draft, allow_unavailable_snapshot=True)
        workflow_id = str(metadata['github_job_id'])
        try:
            data = app.state.storage.download(metadata['object_key'])
        except Exception as error:
            logger.warning('PDF storage read failed workflow_id=%s error_type=%s', job_id, type(error).__name__)
            raise HTTPException(503, 'PDF download failed; please retry.') from None
        current = pdf_metadata(user, str(job_id))
        if any(current.get(field) != metadata.get(field) for field in
               ('draft_id', 'github_job_id', 'version', 'approved_revision', 'source', 'object_key')):
            raise HTTPException(409, 'PDF hoặc bằng chứng đã thay đổi; hãy tải lại trạng thái mới.')
        response = Response(data, media_type='application/pdf', headers={'Cache-Control': 'no-store',
            'Content-Disposition': 'attachment; filename="CV.pdf"'})
        logger.info('workflow_result workflow_id=%s outcome=success', workflow_id)
        logger.info('pdf_download workflow_id=%s duration_ms=%.2f bytes=%s', workflow_id, (time.perf_counter()-started)*1000, len(data))
        return response

    @app.delete('/cv-builder/drafts/{draft_id}', status_code=202)
    def delete(draft_id: UUID, user: str = Depends(identity)):
        op(user, 'delete', draftId=str(draft_id))
        try:
            return app.state.store.rpc('cv_builder_operation', p_user_id=user,
                p_action='deletion_status', p_args={'draftId':str(draft_id)})
        except PersistenceError as error:
            if error.code == 'P0002':
                return {'deleted':True,'deletionPending':False}
            api_failure(error)

    return app


app = create_app()
