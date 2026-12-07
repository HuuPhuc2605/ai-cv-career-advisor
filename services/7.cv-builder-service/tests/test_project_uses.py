import json

from app import worker
from app.domain import prepare, repo_use_sections

FINDINGS = {
    8: [{'id': 'f-api', 'skill': 'fastapi', 'level': 'contribution'},
        {'id': 'f-redis', 'skill': 'redis', 'level': 'technology'}],
    3: [{'id': 'f-react', 'skill': 'react', 'level': 'implementation'}],
}
PROJECT = {'jobId': 'job', 'repos': [
    {'repositoryId': 3, 'name': 'org/web-ui', 'findings': [
        {'id': 'f-react', 'skill': 'react', 'level': 'implementation', 'purposes': ['ui'],
         'locations': [{'path': 'src/App.tsx'}, {'path': 'src/pages/Cart.tsx'}, {'path': 'src/a.tsx'}, {'path': 'src/b.tsx'}]}]},
    {'repositoryId': 8, 'name': 'org/shop-api', 'findings': [
        {'id': 'f-api', 'skill': 'fastapi', 'level': 'contribution', 'purposes': ['api', 'database'],
         'locations': [{'path': 'app/routes/orders.py'}]},
        {'id': 'f-redis', 'skill': 'redis', 'level': 'technology', 'purposes': ['dependency_declared'],
         'locations': [{'path': 'requirements.txt'}]}]}]}


def draft(language='vi'):
    return {'id': 'draft', 'github_job_id': 'github', 'version': 1, 'cv': None,
            'source': {'repos': [{'repositoryId': rid, 'sha': 'a' * 40, 'state': 'COMPLETED', 'findings': f}
                                 for rid, f in FINDINGS.items()]},
            'profile': {'name': 'Synthetic', 'targetRole': 'Backend Intern', 'language': language},
            'selections': [{'id': 'f-api', 'role': 'mine'}, {'id': 'f-redis', 'role': 'mine'},
                           {'id': 'f-react', 'role': 'partial'}],
            'sections': []}


def test_model_payload_has_labels_only_grouped_under_opaque_repo_keys():
    payload = prepare(draft(), 'm', PROJECT)
    assert payload['promptVersion'] == 3
    assert [u['key'] for u in payload['projectUses']] == ['repo-1', 'repo-2']  # ordered by repository id 3, 8
    [react], [api, redis] = (u['facts'] for u in payload['projectUses'])
    assert react == {'factId': 'github:f-react', 'skill': 'react', 'level': 'implementation', 'role': 'partial',
                     'verification': 'repository_evidence', 'purposes': ['ui']}
    assert api['purposes'] == ['api', 'database'] and redis['purposes'] == ['dependency_declared']
    sent = json.dumps(payload)
    for private in ('org/', 'src/App.tsx', 'app/routes', 'requirements.txt', '"repositoryId"'):
        assert private not in sent


def test_without_project_evidence_purposes_fall_back_to_evidence_level():
    payload = prepare(draft(), 'm')
    facts = {f['skill']: f for u in payload['projectUses'] for f in u['facts']}
    assert facts['redis']['purposes'] == ['dependency_declared']
    assert facts['fastapi']['purposes'] == ['application_logic']


def test_valid_model_bullets_are_kept_and_local_paths_attached():
    payload = prepare(draft(), 'm', PROJECT)
    generated = [
        {'id': 'repo-uses-1', 'title': 'x', 'citations': ['github:f-react'],
         'content': '- Tham gia xây dựng giao diện người dùng với React'},
        {'id': 'repo-uses-2', 'title': 'x', 'citations': ['github:f-api', 'github:f-redis'],
         'content': 'Phát triển các API và thao tác cơ sở dữ liệu bằng FastAPI\nDự án sử dụng Redis'}]
    sections = {s['id']: s for s in repo_use_sections(generated, payload, PROJECT)}
    assert set(sections) == {'repo-uses-3', 'repo-uses-8'}
    assert sections['repo-uses-3']['content'] == (
        '• Tham gia xây dựng giao diện người dùng với React — src/App.tsx, src/pages/Cart.tsx, src/a.tsx')
    assert sections['repo-uses-8']['content'].splitlines() == [
        '• Phát triển các API và thao tác cơ sở dữ liệu bằng FastAPI — app/routes/orders.py',
        '• Dự án sử dụng Redis — requirements.txt']
    assert sections['repo-uses-8']['citations'] == ['github:f-api', 'github:f-redis']
    assert sections['repo-uses-8']['title'] == 'Kinh nghiệm công nghệ'


def test_unsupported_bullets_are_replaced_by_templates():
    payload = prepare(draft('en'), 'm', PROJECT)
    generated = [
        # Cites the other repository's fact: rejected.
        {'id': 'repo-uses-1', 'title': 'x', 'citations': ['github:f-api'], 'content': 'Built APIs with FastAPI'},
        # A number, and a declared dependency turned into implementation work: both rejected.
        {'id': 'repo-uses-2', 'title': 'x', 'citations': ['github:f-api', 'github:f-redis'],
         'content': 'Served 10 endpoints with FastAPI\nImplemented caching with Redis'}]
    sections = {s['id']: s for s in repo_use_sections(generated, payload, PROJECT)}
    assert sections['repo-uses-3']['content'] == ('• React: contributed to the user interface — '
                                                  'src/App.tsx, src/pages/Cart.tsx, src/a.tsx')
    assert sections['repo-uses-8']['content'].splitlines() == [
        '• FastAPI: used for API endpoints, database operations — app/routes/orders.py',
        '• Redis: used in the project (declared as a dependency) — requirements.txt']
    assert sections['repo-uses-8']['title'] == 'Technology experience'


def test_missing_model_output_still_yields_one_bullet_per_confirmed_fact():
    payload = prepare(draft(), 'm', PROJECT)
    sections = repo_use_sections([], payload, PROJECT)
    assert [len(s['content'].splitlines()) for s in sections] == [1, 2]
    assert sections[0]['content'].startswith('• React: tham gia phần giao diện người dùng')


def test_generate_job_saves_technology_bullets_without_failing_on_a_bad_bullet():
    value = draft()
    input_value = prepare(value, 'm', PROJECT)
    saved = {}

    class Store:
        def rpc(self, name, **args):
            if name in ('cv_builder_queue_age',):
                return 0
            if name == 'cv_builder_check_source':
                return {}
            action = args['p_action']
            if action == 'cleanup_next':
                return None
            if action == 'next':
                return {'user': 'owner', 'id': 'job'}
            if action == 'job':
                return {'kind': 'generate'}
            if action == 'claim':
                return {'id': 'job', 'kind': 'generate', 'draft_id': 'draft', 'input': input_value}
            if action == 'read':
                return value
            if action == 'finish':
                saved['sections'] = args['p_args']['sections']
                return {}
            raise AssertionError(action)

    class Sources:
        def evidence(self, user, job_id):
            return value['source']

        def project_evidence(self, user, job_id):
            assert job_id == 'github'
            return PROJECT

    class Generator:
        def generate(self, payload):
            return [{'id': 'summary', 'title': 'Giới thiệu', 'content': 'Ứng viên backend.', 'citations': ['user:targetRole']},
                    {'id': 'repo-uses-2', 'title': 'x', 'citations': ['github:f-api'], 'content': 'Viết 99 API bằng FastAPI'}]

    assert worker.work(Store(), Sources(), Generator(), None)
    uses = {s['id']: s for s in saved['sections'] if s['id'].startswith('repo-uses-')}
    assert set(uses) == {'repo-uses-3', 'repo-uses-8'}
    assert uses['repo-uses-8']['content'].startswith('• FastAPI: dùng cho các API, thao tác cơ sở dữ liệu — app/routes/orders.py')
