"""Pure evidence comparison, provider payload and output validation."""
import hashlib
import json
import re
import unicodedata
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field, model_validator


def canonical(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(',', ':'))


def digest(value):
    return hashlib.sha256(canonical(value).encode()).hexdigest()


class Strict(BaseModel):
    model_config = ConfigDict(extra='forbid', str_strip_whitespace=True)


class ContactDetails(Strict):
    phone: str = Field(default='', max_length=80)
    email: str = Field(default='', max_length=200)
    address: str = Field(default='', max_length=300)
    github: str = Field(default='', max_length=300)
    linkedin: str = Field(default='', max_length=300)
    website: str = Field(default='', max_length=300)
    other: str = Field(default='', max_length=500)


class SkillEntry(Strict):
    name: str = Field(min_length=1, max_length=100)
    category: Literal['programming_language', 'framework_technology', 'tool_other']
    source: Literal['github', 'user']
    evidenceId: str | None = Field(default=None, max_length=100)
    evidenceLevel: Literal['technology', 'implementation', 'contribution'] | None = None
    activityMonths: int | None = Field(default=None, ge=1, le=240)

    @model_validator(mode='after')
    def evidence_binding(self):
        if (self.source == 'github') != (self.evidenceId is not None):
            raise ValueError('Invalid skill source')
        return self


class Profile(Strict):
    accentColor: str = Field(default='#094CB2', pattern=r'^#[0-9a-fA-F]{6}$')
    photoData: str = Field(default='', max_length=33000)
    headlineDetails: str = Field(default='', max_length=200)
    name: str = Field(default='', max_length=150)
    contact: ContactDetails = Field(default_factory=ContactDetails)
    targetRole: str = Field(default='', max_length=150)
    summary: str = Field(default='', max_length=3000)
    experience: str = Field(default='', max_length=6000)
    education: str = Field(default='', max_length=5000)
    projects: str = Field(default='', max_length=10000)
    achievements: str = Field(default='', max_length=5000)
    languages: str = Field(default='', max_length=2000)
    skills: list[SkillEntry] = Field(default_factory=list, max_length=120)
    language: Literal['vi', 'en'] = 'vi'

    @model_validator(mode='after')
    def validate_photo(self):
        if self.photoData:
            import base64
            from io import BytesIO
            from PIL import Image
            try:
                prefix, encoded = self.photoData.split(',', 1)
                if prefix not in ('data:image/jpeg;base64', 'data:image/png;base64'):
                    raise ValueError()
                raw = base64.b64decode(encoded, validate=True)
                if len(raw) > 24000:
                    raise ValueError()
                with Image.open(BytesIO(raw)) as image:
                    if image.format not in ('JPEG', 'PNG') or max(image.size) > 512:
                        raise ValueError()
                    image.verify()
            except Exception:
                raise ValueError('Ảnh CV không hợp lệ; dùng ảnh PNG/JPEG tối đa 512px và 24KB.') from None
        return self

    @model_validator(mode='before')
    @classmethod
    def migrate_legacy_contact(cls, value):
        if isinstance(value, dict) and isinstance(value.get('contact'), str):
            value = {**value, 'contact': {'other': value['contact']}}
        return value


class Selection(Strict):
    id: str = Field(min_length=1, max_length=100)
    role: Literal['mine', 'partial', 'unsure', 'notmine']


class Section(Strict):
    id: str = Field(min_length=1, max_length=100)
    title: str = Field(min_length=1, max_length=150)
    content: str = Field(min_length=1, max_length=10000)
    citations: list[str] = Field(min_length=1, max_length=100)


class Document(Strict):
    sections: list[Section] = Field(min_length=1, max_length=30)


ALIASES = {'typescript': ['typescript', 'type script'], 'javascript': ['javascript', 'java script'],
           'postgresql': ['postgresql', 'postgres', 'postgre sql'], 'api': ['api', 'rest api'],
           'testing': ['testing', 'unit test', 'kiem thu'], 'authentication': ['authentication', 'xac thuc'],
           'caching': ['caching', 'bo nho dem']}


def normalize(text):
    return ''.join(c for c in unicodedata.normalize('NFD', text.lower()) if unicodedata.category(c) != 'Mn').replace('đ', 'd')


def segments(cv):
    if not cv:
        return []
    return [{'id': 'cv:' + str(s.get('sourceId', i)), 'text': s['text']}
            for i, s in enumerate(cv['data'].get('sourceSegments', [])) if isinstance(s.get('text'), str)]


def compare(source, cv):
    result = []
    for repo in source['repos']:
        for fact in repo.get('findings', []):
            aliases = ALIASES.get(fact['skill'], [fact['skill']])
            evidence = [s['id'] for s in segments(cv) if any(re.search(r'(?<!\w)' + re.escape(a) + r'(?!\w)', normalize(s['text'])) for a in aliases)]
            label = 'not_applicable' if cv is None else 'present' if evidence else 'not_found'
            if evidence and any(re.search(r'(?:\bno\b|\bnot\b|chua|khong).{0,35}(?<!\w)' + re.escape(a) + r'(?!\w)', normalize(s['text']))
                                for s in segments(cv) for a in aliases):
                label = 'needs_clarification'
            if cv is not None and not segments(cv):
                label = 'needs_clarification'
            result.append({**fact, 'repositoryId': repo['repositoryId'], 'sha': repo.get('sha'),
                'coverage': label, 'cvSources': evidence, 'reason': 'Đối chiếu tên/alias trong nội dung CV; cần người dùng xác nhận.'})
    return result


def prepare(draft, model):
    profile = Profile.model_validate(draft['profile']).model_dump()
    if any(not profile[k] for k in ('name', 'targetRole')):
        raise ValueError('Bổ sung họ tên và vị trí mục tiêu.')
    available = {f['id']: f for f in compare(draft['source'], draft.get('cv'))}
    choices = [Selection.model_validate(s) for s in draft['selections']]
    if len({s.id for s in choices}) != len(choices) or any(s.id not in available for s in choices):
        raise ValueError('Lựa chọn bằng chứng không hợp lệ.')
    confirmed = {s.id for s in choices if s.role in ('mine', 'partial')}
    for skill in profile['skills']:
        if skill['source'] == 'github':
            fact = available.get(skill['evidenceId'])
            if skill['evidenceId'] not in confirmed or not fact or fact['skill'] != skill['name']:
                raise ValueError('Kỹ năng GitHub không còn lựa chọn bằng chứng tương ứng.')
    facts = [{'id': 'github:' + s.id, 'skill': available[s.id]['skill'], 'level': available[s.id]['level'], 'role': s.role,
              'verification': 'user_confirmed' if available[s.id]['level'] == 'technology' else 'repository_evidence',
              'implementationVerified': available[s.id]['level'] in ('implementation', 'contribution')}
             for s in choices if s.role in ('mine', 'partial') and available[s.id]['level'] in ('technology', 'implementation', 'contribution')]
    payload = {'purpose': 'cv_builder', 'provider': 'gemini', 'model': model, 'promptVersion': 2,
        'profile': {k: v for k, v in profile.items() if k not in ('accentColor', 'photoData')}, 'facts': facts, 'cv': segments(draft.get('cv')),
        # Repository names and links are rendered into a local project section
        # after generation; keep them out of the provider payload.
        'currentSections': [section for section in draft['sections'] if not section['id'].startswith('repo-project-')],
        'inputVersion': draft['version']}
    if len(canonical(payload).encode()) > 60000:
        raise ValueError('Dữ liệu vượt giới hạn; giảm nội dung trước khi gửi.')
    return payload


def validate_sections(value, payload, allow_owner_project_text=False):
    result = Document(sections=value).model_dump()['sections']
    sources = {s['id']: s['text'] for s in payload['cv']}
    sources.update({f['id']: canonical(f) for f in payload['facts']})
    sources.update({'user:' + k: v if isinstance(v, str) else canonical(v)
                    for k, v in payload['profile'].items()})
    if len({s['id'] for s in result}) != len(result) or sum(len(s['content']) for s in result) > 40000:
        raise ValueError('Invalid sections')
    for section in result:
        if any(c not in sources for c in section['citations']):
            raise ValueError('Unknown citation')
        evidence = ' '.join(sources[c] for c in section['citations'])
        numbers = lambda s: set(re.findall(r'\d+(?:[.,]\d+)?', s))
        if not (allow_owner_project_text and section['id'].startswith('repo-project-')) and numbers(section['content']) - numbers(evidence):
            raise ValueError('Unsupported numeric claim')
    return result
