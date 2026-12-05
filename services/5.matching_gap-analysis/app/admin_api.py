"""Matcher-owned administration: validated drafts and immutable published snapshots."""
from datetime import datetime, timezone
from typing import Literal
from uuid import UUID
from fastapi import Depends, HTTPException, Query, Request
from pydantic import BaseModel, ConfigDict, Field, HttpUrl, model_validator
from cvision_runtime.backend import PersistenceError
from app.schemas.jd_matching import Document


class Requirement(BaseModel):
    model_config = ConfigDict(extra='forbid', str_strip_whitespace=True)
    description: str = Field(min_length=1, max_length=3000)
    skillId: str | None = Field(None, min_length=1, max_length=100, pattern=r'^[A-Za-z0-9_-]+$')
    relationType: Literal['ESSENTIAL', 'OPTIONAL'] = 'OPTIONAL'


class CatalogPayload(BaseModel):
    model_config = ConfigDict(extra='forbid', str_strip_whitespace=True)
    careerId: str = Field(min_length=1, max_length=100, pattern=r'^[A-Za-z0-9_-]+$')
    title: str = Field(min_length=1, max_length=255)
    sourceKind: Literal['catalog', 'sample_jd']
    language: Literal['vi', 'en']
    sourceUri: HttpUrl
    collectedAt: datetime
    level: Literal['intern', 'fresher', 'reference']
    requirements: list[Requirement] = Field(min_length=1, max_length=300)

    @model_validator(mode='after')
    def source_metadata(self):
        if self.sourceUri.scheme != 'https' or self.sourceUri.username or self.sourceUri.password:
            raise ValueError('HTTPS source without credentials required')
        if self.collectedAt.tzinfo is None or self.collectedAt > datetime.now(timezone.utc):
            raise ValueError('Collection time must be timezone-aware and not in the future')
        return self


class CatalogChange(BaseModel):
    model_config = ConfigDict(extra='forbid')
    payload: CatalogPayload
    reason: str = Field(min_length=1, max_length=300)
    expectedVersion: int | None = Field(None, ge=0)


class Transition(BaseModel):
    model_config = ConfigDict(extra='forbid', str_strip_whitespace=True)
    expectedVersion: int = Field(ge=0)
    reason: str = Field(min_length=1, max_length=300)


class SkillPayload(BaseModel):
    model_config = ConfigDict(extra='forbid', str_strip_whitespace=True)
    name: str = Field(min_length=1, max_length=200)
    category: str = Field(default='', max_length=100)
    description: str = Field(default='', max_length=3000)
    disabled: bool = False


class SkillChange(BaseModel):
    model_config = ConfigDict(extra='forbid')
    payload: SkillPayload
    reason: str = Field(min_length=1, max_length=300)
    expectedVersion: int | None = Field(None, ge=0)


def admin_failure(error: PersistenceError):
    if error.code == '42501':
        raise HTTPException(403, 'Bạn không có quyền quản trị') from None
    if error.code == 'P0002':
        raise HTTPException(404, 'Không tìm thấy dữ liệu') from None
    if error.code in ('23505', '22023', '23514', 'P0001'):
        raise HTTPException(409, 'Trạng thái đã thay đổi hoặc dữ liệu không hợp lệ. Hãy tải lại.') from None
    raise HTTPException(503, 'Dữ liệu quản trị chưa sẵn sàng; kiểm tra migration') from None


def attach_admin(app, identity):
    def store():
        return app.state.runtime.store

    def operation(user, action, args):
        try:
            return store().rpc('matcher_admin', p_actor=user, p_operation=action, p_args=args)
        except PersistenceError as error:
            admin_failure(error)

    def prepare(user, body):
        # Authorize before reading catalog metadata, then recheck inside the mutation transaction.
        try:
            store().rpc('user_require_admin', p_actor=user)
            payload = body.payload.model_dump(mode='json')
            segments, requirements, names = [], [], []
            ids = sorted({item.skillId for item in body.payload.requirements if item.skillId})
            skill_rows = store().rows('skills', id='in.(' + ','.join(ids) + ')', select='id,name,admin_disabled') if ids else []
            selected_skills = {row['id']: row for row in skill_rows}
            for index, item in enumerate(body.payload.requirements):
                description = item.description
                if item.skillId:
                    skill = selected_skills.get(item.skillId)
                    if not skill or skill['admin_disabled']:
                        raise HTTPException(409, 'Kỹ năng đã ngừng hoặc không tồn tại')
                    name = skill['name']
                    if len(name) > 200:
                        raise HTTPException(409, 'Tên kỹ năng vượt giới hạn nguồn; hãy hiệu chỉnh kỹ năng trước')
                    names.append(name)
                    if body.payload.sourceKind == 'catalog':
                        description = name + (' required' if item.relationType == 'ESSENTIAL' else '')
                source = f'admin-criterion-{index}'
                segments.append({'sourceId': source, 'text': description})
                requirements.append({'description': description, 'evidence': [{'sourceId': source, 'quote': description}]})
            # 300 criteria fit the existing 100 segment limit by grouping three per source.
            grouped = []
            for index in range(0, len(segments), 3):
                sid = f'admin-source-{index // 3}'
                grouped.append({'sourceId': sid, 'text': '\n'.join(s['text'] for s in segments[index:index+3])})
                for requirement in requirements[index:index+3]:
                    requirement['evidence'][0]['sourceId'] = sid
            data = {'documentType': 'jd', 'skills': names, 'sourceSegments': grouped, 'requirements': requirements,
                    'language': body.payload.language, 'schemaVersion': '2.0'}
            Document.model_validate(data)
            return {'payload': payload, 'data': data, 'reason': body.reason, 'expectedVersion': body.expectedVersion}
        except PersistenceError as error:
            admin_failure(error)

    @app.get('/admin/matcher/stats')
    def stats(user: str = Depends(identity)):
        return operation(user, 'stats', {})

    @app.get('/admin/matcher/audit')
    def audit(user: str = Depends(identity), before: str | None = Query(None, pattern=r'^[0-9]{1,19}$'),
              limit: int = Query(20, ge=1, le=50)):
        if before is not None and not 0 < int(before) <= 9223372036854775807:
            raise HTTPException(422, 'Invalid audit cursor')
        return operation(user, 'audit', {'before': before, 'limit': limit})

    @app.get('/admin/catalog')
    def catalog(user: str = Depends(identity), kind: Literal['catalog', 'sample_jd'] | None = None,
                q: str = Query('', max_length=120), page: int = Query(1, ge=1, le=10000), limit: int = Query(20, ge=1, le=50)):
        return operation(user, 'catalog', {'kind': kind, 'q': q, 'page': page, 'limit': limit})

    @app.post('/admin/catalog', status_code=201)
    def create(body: CatalogChange, user: str = Depends(identity)):
        return operation(user, 'create', prepare(user, body))

    @app.put('/admin/catalog/{item_id}')
    def save(item_id: str, body: CatalogChange, user: str = Depends(identity)):
        return operation(user, 'save', {**prepare(user, body), 'id': item_id})

    @app.post('/admin/catalog/{item_id}/{action}')
    def transition(item_id: str, action: Literal['approve', 'publish', 'withdraw'], body: Transition,
                   user: str = Depends(identity)):
        return operation(user, action, {**body.model_dump(), 'id': item_id})

    @app.get('/admin/skills')
    def skills(user: str = Depends(identity), q: str = Query('', max_length=120),
               page: int = Query(1, ge=1, le=10000), limit: int = Query(20, ge=1, le=50)):
        return operation(user, 'skills', {'q': q, 'page': page, 'limit': limit})

    @app.post('/admin/skills', status_code=201)
    def create_skill(body: SkillChange, user: str = Depends(identity)):
        return operation(user, 'skill.create', body.model_dump(mode='json'))

    @app.put('/admin/skills/{skill_id}')
    def update_skill(skill_id: str, body: SkillChange, user: str = Depends(identity)):
        return operation(user, 'skill.update', {**body.model_dump(mode='json'), 'id': skill_id})

    @app.middleware('http')
    async def admin_csrf(request: Request, call_next):
        if request.url.path.startswith('/admin/'):
            if request.method not in ('GET', 'HEAD', 'OPTIONS') and request.headers.get('x-csrf-protection') != '1':
                from starlette.responses import JSONResponse
                return JSONResponse({'detail': 'Thiếu header chống CSRF'}, status_code=403)
        response = await call_next(request)
        if request.url.path.startswith('/admin/'):
            response.headers['Cache-Control'] = 'no-store'
        return response
