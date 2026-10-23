"""Owner-scoped metadata counters; no document/chat content is selected."""
from fastapi import Depends, HTTPException, Response
from cvision_runtime.backend import PersistenceError


def attach_stats(app, identity, owner, get_store):
    @app.get('/admin/' + owner + '/stats')
    def stats(response: Response, user: str = Depends(identity)):
        response.headers['Cache-Control'] = 'no-store'
        try:
            return get_store().rpc(owner + '_admin_stats', p_actor=user)
        except PersistenceError as error:
            if error.code == '42501':
                raise HTTPException(403, 'Admin access required') from None
            raise HTTPException(503, 'Statistics unavailable') from None
