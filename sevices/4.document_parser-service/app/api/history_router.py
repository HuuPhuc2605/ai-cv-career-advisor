"""Owner-bound history endpoints. Reads never dispatch extraction jobs."""
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Query
from app.api.documents_router import current_user
from app.core.supabase import get_supabase, SupabaseError
from cvision_runtime.history import history_args, history_page

router = APIRouter(prefix='/documents', tags=['history'])


def read_history(user: str, args: dict):
    try:
        return get_supabase().request('POST', 'rpc/parser_history', {'p_user_id': user, 'p_args': args})
    except SupabaseError as error:
        if error.code == 'P0002':
            raise HTTPException(404, 'History not found') from None
        raise HTTPException(503, 'Document history unavailable') from None


@router.get('')
def documents(user: str = Depends(current_user), cursor: str | None = Query(None, max_length=1000),
              limit: int = Query(20, ge=1, le=50), kind: Literal['cv', 'jd'] | None = Query(None, alias='type'),
              status: Literal['UPLOADED', 'PENDING', 'RUNNING', 'COMPLETED', 'FAILED', 'CANCELLED'] | None = None,
              q: str | None = Query(None, max_length=200)):
    return history_page(read_history(user, history_args(cursor, limit, type=kind, status=status, q=q)))


@router.get('/{cv_id}/extractions')
def extractions(cv_id: str, user: str = Depends(current_user), cursor: str | None = Query(None, max_length=1000),
                limit: int = Query(20, ge=1, le=50)):
    return history_page(read_history(user, history_args(cursor, limit, operation='extractions', cvId=cv_id)))


@router.get('/{cv_id}/extractions/{job_id}')
def extraction(cv_id: str, job_id: str, user: str = Depends(current_user)):
    return read_history(user, {'operation': 'extraction', 'cvId': cv_id, 'jobId': job_id})


@router.get('/revisions/{revision_id}')
def revision(revision_id: str, user: str = Depends(current_user)):
    return read_history(user, {'operation': 'revision', 'revisionId': revision_id})
