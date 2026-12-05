from fastapi import APIRouter, Depends, HTTPException, Response
from app.api.documents_router import current_user
from app.core.supabase import get_supabase, SupabaseError

router = APIRouter()


@router.get('/admin/parser/stats')
def stats(response: Response, user: str = Depends(current_user)) -> dict:
    response.headers['Cache-Control'] = 'no-store'
    try:
        return get_supabase().request('POST', 'rpc/parser_admin_stats', {'p_actor': user})
    except SupabaseError as error:
        raise HTTPException(403 if error.code == '42501' else 503, 'Statistics unavailable or access denied') from None
