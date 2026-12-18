"""Authenticated Service 5 entrypoint for both matching modes."""
import os
import logging
import time
from contextlib import asynccontextmanager
from fastapi import Depends, FastAPI, HTTPException, Query
from typing import Literal
from cvision_runtime.history import history_args, history_page
from cvision_runtime.backend import Backend, current_user, PersistenceError, api_failure
from app.core.runtime_config import get_runtime_settings
from app.services.e5_encoder import E5Encoder
from app.services.jd_matcher import JdMatcher
from app.services.job_processor import JobProcessor
from app.runtime import MatcherRuntime
from app.core.correlation import correlation_middleware


def create_app(runtime_factory=None, identity=current_user) -> FastAPI:
    @asynccontextmanager
    async def lifespan(app):
        if runtime_factory:
            runtime = runtime_factory()
        else:
            settings = get_runtime_settings()
            os.environ['SUPABASE_URL'] = settings.supabase_url
            os.environ['SUPABASE_SECRET_KEY'] = settings.supabase_secret_key
            os.environ['JWT_AUDIENCE'] = settings.jwt_audience
            store = Backend(settings.supabase_url, settings.supabase_secret_key)
            encoder = E5Encoder(settings.model_path, settings.model_cpu_threads)
            runtime = MatcherRuntime(settings, store,
                JobProcessor(store, JdMatcher(encoder, settings.jd_related_threshold),
                             settings.matcher_inference_concurrency, use_v31=settings.jd_use_v31), encoder)
        app.state.runtime = runtime
        try:
            await runtime.start()
            yield
        finally:
            await runtime.stop()
            if hasattr(runtime.store, 'http'):
                runtime.store.http.close()

    app = FastAPI(title='CVision AI Matcher', lifespan=lifespan)
    app.middleware('http')(correlation_middleware)
    logger = logging.getLogger('matcher.http')

    @app.middleware('http')
    async def request_timing(request, call_next):
        started = time.perf_counter()
        status = 500
        try:
            response = await call_next(request)
            status = response.status_code
            return response
        finally:
            route = request.scope.get('route')
            route_name = route.path if route else 'unmatched'
            workflow_id = request.headers.get('x-cv-workflow-id', '')
            if not workflow_id:
                workflow_id = request.path_params.get('task_id', '')
            logger.info('request_timing service=matcher route=%s method=%s status=%s workflow_id=%s duration_ms=%.2f',
                        route_name, request.method, status, workflow_id,
                        (time.perf_counter() - started) * 1000)
    from app.admin_api import attach_admin
    attach_admin(app, identity)

    @app.get('/health')
    def health():
        return {'status': 'ok', 'service': 'matching-gap-analysis'}

    @app.get('/ready')
    def readiness():
        if not app.state.runtime.is_ready():
            raise HTTPException(503, 'Matcher dependencies unavailable')
        return {'status': 'ready', 'contractVersion': 2}

    @app.get('/matches')
    def history(user: str = Depends(identity), cursor: str | None = Query(None, max_length=1000),
                limit: int = Query(20, ge=1, le=50),
                mode: Literal['specific_jd', 'career_reference'] | None = None,
                status: Literal['PENDING', 'RUNNING', 'COMPLETED', 'FAILED', 'CANCELLED'] | None = None):
        try:
            return history_page(app.state.runtime.store.rpc('matcher_history', p_user_id=user,
                p_args=history_args(cursor, limit, mode=mode, status=status)))
        except PersistenceError as error:
            api_failure(error)

    @app.get('/matches/{task_id}/history')
    def history_detail(task_id: str, user: str = Depends(identity)):
        try:
            return app.state.runtime.store.rpc('matcher_history', p_user_id=user, p_args={'taskId': task_id})
        except PersistenceError as error:
            api_failure(error)

    @app.get('/matches/{task_id}')
    def result(task_id: str, user: str = Depends(identity)):
        try:
            return app.state.runtime.store.rpc('matcher_jd_read', p_task_id=task_id, p_user_id=user)
        except PersistenceError as error:
            api_failure(error)

    @app.get('/comparisons/{comparison_id}')
    def comparison(comparison_id: str, user: str = Depends(identity)):
        try:
            return app.state.runtime.store.rpc('workflow_comparison_read',
                p_comparison_id=comparison_id, p_user_id=user)
        except PersistenceError as error:
            api_failure(error)

    @app.get('/careers')
    def careers(user: str = Depends(identity)):
        try:
            return app.state.runtime.store.rpc('matcher_catalog_list')
        except PersistenceError as error:
            api_failure(error)

    return app


app = create_app()
