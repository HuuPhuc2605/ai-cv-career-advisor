"""Validated, opaque pagination cursors shared by history HTTP adapters."""
import base64
from datetime import datetime
import json
import re
from fastapi import HTTPException


def history_args(cursor: str | None, limit: int, **filters) -> dict:
    args = {k: v for k, v in filters.items() if v is not None}
    args['limit'] = limit
    if cursor:
        try:
            value = json.loads(base64.urlsafe_b64decode(cursor + '=' * (-len(cursor) % 4)))
            if not isinstance(value, dict) or set(value) != {'time', 'id'}:
                raise ValueError()
            stamp = datetime.fromisoformat(value['time'].replace('Z', '+00:00'))
            if stamp.tzinfo is None or not re.fullmatch(r'[A-Za-z0-9_-]{1,200}', value['id']):
                raise ValueError()
            args.update(cursorTime=value['time'], cursorId=value['id'])
        except (ValueError, TypeError, KeyError, AttributeError):
            raise HTTPException(400, 'Invalid history cursor') from None
    return args


def history_page(reply: dict) -> dict:
    next_value = reply.get('next')
    return {'items': reply['items'], 'nextCursor': base64.urlsafe_b64encode(
        json.dumps(next_value, separators=(',', ':')).encode()).decode().rstrip('=') if next_value else None}
