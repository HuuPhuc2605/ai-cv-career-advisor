import base64
from concurrent.futures import ThreadPoolExecutor
from io import BytesIO
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from PIL import Image
from pypdf import PdfReader
from cvision_runtime.backend import PersistenceError

from app.domain import Profile, prepare
from app.main import create_app
from app.pdf import render
from app.pdf_theme import palette


def image_data():
    image = Image.new('RGB', (32, 32), '#aabbcc')
    data = BytesIO()
    image.save(data, format='JPEG')
    return 'data:image/jpeg;base64,' + base64.b64encode(data.getvalue()).decode()


@pytest.mark.parametrize('color', ['red', '#123', '#1234567', 'url(https://example.invalid)'])
def test_color_accepts_only_hex(color):
    with pytest.raises(ValueError):
        Profile(accentColor=color)


@pytest.mark.parametrize('photo', ['https://example.invalid/photo.jpg', 'data:image/svg+xml;base64,PHN2Zy8+',
                                   'data:image/jpeg;base64,aW52YWxpZA=='])
def test_photo_is_local_bounded_raster_only(photo):
    with pytest.raises(ValueError):
        Profile(photoData=photo)


def test_photo_and_color_are_not_sent_to_provider():
    draft = {'version': 1, 'source': {'repos': []}, 'selections': [], 'sections': [], 'cv': None,
             'profile': {'name': 'Synthetic', 'targetRole': 'Intern', 'accentColor': '#13745B', 'photoData': image_data()}}
    payload = prepare(draft, 'fixture-model')
    assert 'accentColor' not in payload['profile'] and 'photoData' not in payload['profile']


def test_themes_and_photos_render_without_cross_request_color_state():
    document = {'profile': {'name': 'Synthetic', 'targetRole': 'Intern', 'photoData': image_data()},
                'sections': [{'id': 's', 'title': 'Học vấn', 'content': 'School\n2022 – 2026'}]}
    def draw(color):
        pdf = PdfReader(BytesIO(render({**document, 'profile': {**document['profile'], 'accentColor': color}})))
        fills = [tuple(round(float(n), 5) for n in args) for args, op in pdf.pages[0].get_contents().operations if op == b'rg']
        assert 'School' in pdf.pages[0].extract_text()
        assert len(pdf.pages[0].images) == 1
        return fills
    with ThreadPoolExecutor(2) as pool:
        blue, green = list(pool.map(draw, ['#094CB2', '#13745B']))
    assert tuple(round(n, 5) for n in palette('#13745B').accent.rgb()) in green
    assert tuple(round(n, 5) for n in palette('#13745B').accent.rgb()) not in blue


@pytest.mark.parametrize('lines', [1, 10, 25, 35, 45, 60, 80])
def test_headline_portrait_and_nested_project_entries_at_page_boundary(lines):
    document = {'profile': {'name': 'Synthetic', 'targetRole': 'Intern',
                            'headlineDetails': 'Software Engineering · Student', 'languages': 'English: B1'},
                'sections': [{'id': 'p', 'title': 'Dự án nổi bật',
                              'content': 'example/project\n' + 'Approved project text.\n' * lines},
                             {'id': 'a', 'title': 'Thành tích', 'content': 'Final approved achievement.'}]}
    text = '\n'.join(page.extract_text() for page in PdfReader(BytesIO(render(document))).pages)
    assert text.count('Approved project text.') == lines
    assert 'Final approved achievement.' in text


@pytest.mark.parametrize('mode,expected', [('ok', 200), ('stale', 409), ('race', 409), ('source', 409), ('source_race', 409), ('offline', 200), ('migration', 503), ('citation', 422)])
def test_preview_is_owner_bound_read_only_and_rechecks_version(monkeypatch, mode, expected):
    monkeypatch.setenv('CV_BUILDER_MODEL', 'fixture')
    did = str(uuid4())
    draft = {'id': did, 'version': 3, 'source': {'repos': []}, 'profile': {}, 'sections': [], 'selections': []}
    calls = []
    class Store:
        reads = 0
        def rpc(self, name, **args):
            calls.append(name)
            if name == 'cv_builder_check_source':
                assert args['p_user'] == 'owner' and args['p_draft'] == did
                if mode == 'migration':
                    raise PersistenceError(404, 'PGRST202')
                if mode == 'offline':
                    raise PersistenceError(500, 'P0002')
                if mode == 'source' or (mode == 'source_race' and self.reads > 1):
                    raise ValueError('Unavailable')
                return None
            assert args['p_user_id'] == 'owner' and args['p_action'] == 'read'
            self.reads += 1
            return {**draft, 'version': 4 if mode == 'race' and self.reads > 1 else 3}
    body = {'expectedVersion': 2 if mode == 'stale' else 3,
            'profile': {'name': 'Synthetic', 'targetRole': 'Intern', 'accentColor': '#13745B'},
            'selections': [], 'sections': [{'id': 's', 'title': 'Profile', 'content': 'Synthetic',
                'citations': ['unknown' if mode == 'citation' else 'user:name']}]}
    with TestClient(create_app(Store(), object(), object(), lambda: 'owner')) as client:
        response = client.post(f'/cv-builder/drafts/{did}/pdf-preview', json=body)
    assert response.status_code == expected
    if expected == 200:
        assert response.content.startswith(b'%PDF-')
        assert response.headers['cache-control'] == 'no-store'
        assert 'Synthetic' in PdfReader(BytesIO(response.content)).pages[0].extract_text()
    assert set(calls) <= {'cv_builder_operation', 'cv_builder_check_source'}
