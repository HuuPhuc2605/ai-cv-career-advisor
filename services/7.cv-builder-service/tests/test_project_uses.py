import json

from app import worker
from app.domain import prepare, repo_use_sections

FINDINGS = {
    8: [{'id': 'f-api', 'skill': 'spring', 'level': 'contribution'},
        {'id': 'f-redis', 'skill': 'redis', 'level': 'technology'}],
    3: [{'id': 'f-react', 'skill': 'react', 'level': 'implementation'}],
}
RESOURCES = {'httpRoutes': True, 'items': [
    {'name': n, 'evidence': [{'kind': 'route', 'path': f'src/{n}.java', 'route': f'/api/{n}s'}]}
    for n in ('tour', 'booking', 'flight', 'payment', 'refund', 'coupon', 'review', 'notification', 'admin')]}
PROJECT = {'jobId': 'job', 'repos': [
    {'repositoryId': 3, 'name': 'org/web-ui', 'resources': {'httpRoutes': False, 'items': [{'name': 'cart', 'evidence': []}]},
     'findings': [{'id': 'f-react', 'skill': 'react', 'level': 'implementation', 'purposes': ['ui'],
                   'locations': [{'path': 'src/App.tsx'}]}]},
    {'repositoryId': 8, 'name': 'org/tour-api', 'resources': RESOURCES, 'findings': [
        {'id': 'f-api', 'skill': 'spring', 'level': 'contribution', 'purposes': ['api', 'database'],
         'locations': [{'path': 'src/TourController.java'}]},
        {'id': 'f-redis', 'skill': 'redis', 'level': 'technology', 'purposes': ['dependency_declared'],
         'locations': [{'path': 'pom.xml'}]}]}]}


def draft(language='vi'):
    return {'id': 'draft', 'github_job_id': 'github', 'version': 1, 'cv': None,
            'source': {'repos': [{'repositoryId': rid, 'sha': 'a' * 40, 'state': 'COMPLETED', 'findings': f}
                                 for rid, f in FINDINGS.items()]},
            'profile': {'name': 'Synthetic', 'targetRole': 'Backend Intern', 'language': language},
            'selections': [{'id': 'f-api', 'role': 'mine'}, {'id': 'f-redis', 'role': 'mine'},
                           {'id': 'f-react', 'role': 'partial'}],
            'sections': []}


def test_model_payload_has_labels_and_resources_only_under_opaque_repo_keys():
    payload = prepare(draft(), 'm', PROJECT)
    assert payload['promptVersion'] == 5
    first, second = payload['projectUses']
    assert first['key'] == 'repo-1' and 'resources' not in first  # React UI fact shows no API implementation
    assert second['resources'][:3] == ['tour', 'booking', 'flight'] and second['restful'] is True
    assert first['facts'][0] == {'factId': 'github:f-react', 'skill': 'react', 'level': 'implementation',
                                 'role': 'partial', 'verification': 'repository_evidence', 'purposes': ['ui']}
    sent = json.dumps(payload)
    for private in ('org/', 'src/', 'TourController', '/api/', 'pom.xml', '"repositoryId"'):
        assert private not in sent


def test_without_project_evidence_purposes_fall_back_to_evidence_level():
    payload = prepare(draft(), 'm')
    facts = {f['skill']: f for u in payload['projectUses'] for f in u['facts']}
    assert facts['redis']['purposes'] == ['dependency_declared']
    assert facts['spring']['purposes'] == ['application_logic']
    assert all('resources' not in u for u in payload['projectUses'])


def test_resource_bullet_from_the_model_is_kept_without_paths():
    payload = prepare(draft(), 'm', PROJECT)
    generated = [{'id': 'repo-uses-2', 'title': 'x', 'citations': ['github:f-api', 'github:f-redis'], 'content':
                  '- Xây dựng RESTful API cho [[tour]], [[booking]], [[flight]], [[payment]], [[refund]], [[coupon]], '
                  '[[review]], [[notification]] và [[admin]] bằng Spring\nDự án sử dụng Redis'}]
    sections = {s['id']: s for s in repo_use_sections(generated, payload, PROJECT)}
    assert sections['repo-uses-8']['content'].splitlines() == [
        '• Xây dựng RESTful API cho tour, booking, flight, payment, refund, coupon, review, notification và quản trị bằng Spring',
        '• Dự án sử dụng Redis']
    assert '/' not in sections['repo-uses-3']['content'] and 'src' not in sections['repo-uses-8']['content']


def test_invented_or_foreign_resources_and_unsupported_claims_fall_back_to_templates():
    payload = prepare(draft('en'), 'm', PROJECT)
    for bad in ('Built RESTful APIs for [[tour]], [[hotel]] and [[booking]] with Spring',   # hotel is not in the repo
                'Built RESTful APIs for tour, hotel and booking with Spring',               # unmarked invented item
                'Built APIs for [[cart]] with Spring',                                       # resource of another repo
                'Served 10 endpoints with Spring'):                                          # number
        generated = [{'id': 'repo-uses-2', 'title': 'x', 'citations': ['github:f-api'], 'content': bad}]
        line = repo_use_sections(generated, payload, PROJECT)[1]['content'].splitlines()[0]
        assert line == ('• Built RESTful APIs for tour, booking, flight, payment, refund, coupon, review, notification '
                        'and administration with Spring'), bad
    generated = [{'id': 'repo-uses-2', 'title': 'x', 'citations': ['github:f-redis'], 'content': 'Implemented caching with Redis'}]
    assert repo_use_sections(generated, payload, PROJECT)[1]['content'].splitlines()[1] == \
        '• Redis: used in the project (declared as a dependency)'


def test_restful_requires_http_route_evidence():
    project = json.loads(json.dumps(PROJECT))
    project['repos'][1]['resources']['httpRoutes'] = False
    payload = prepare(draft(), 'm', project)
    generated = [{'id': 'repo-uses-2', 'title': 'x', 'citations': ['github:f-api'],
                  'content': 'Xây dựng RESTful API cho [[tour]] bằng Spring'}]
    line = repo_use_sections(generated, payload, project)[1]['content'].splitlines()[0]
    assert line.startswith('• Xây dựng các API cho tour, booking')


def test_missing_model_output_still_yields_one_bullet_per_confirmed_fact():
    payload = prepare(draft(), 'm', PROJECT)
    sections = repo_use_sections([], payload, PROJECT)
    assert [len(s['content'].splitlines()) for s in sections] == [1, 2]
    assert sections[0]['content'] == '• React: tham gia phần giao diện người dùng'


def test_generate_job_saves_technology_bullets_without_failing_on_a_bad_bullet():
    value = draft()
    input_value = prepare(value, 'm', PROJECT)
    saved = {}

    class Store:
        def rpc(self, name, **args):
            if name == 'cv_builder_queue_age':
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
                    {'id': 'repo-uses-2', 'title': 'x', 'citations': ['github:f-api'], 'content': 'Viết 99 API bằng Spring'}]

    assert worker.work(Store(), Sources(), Generator(), None)
    uses = {s['id']: s for s in saved['sections'] if s['id'].startswith('repo-uses-')}
    assert set(uses) == {'repo-uses-3', 'repo-uses-8'}
    assert uses['repo-uses-8']['content'].startswith('• Xây dựng RESTful API cho tour, booking, flight')


def test_auth_area_is_written_as_authentication():
    project = json.loads(json.dumps(PROJECT))
    project['repos'][1]['resources']['items'] = [{'name': 'user', 'evidence': []}, {'name': 'auth', 'evidence': []}]
    for language, expected in (('vi', '• Xây dựng RESTful API cho user và xác thực bằng Spring'),
                               ('en', '• Built RESTful APIs for user and authentication with Spring')):
        payload = prepare(draft(language), 'm', project)
        line = repo_use_sections([], payload, project)[1]['content'].splitlines()[0]
        assert line == expected


APP_FINDINGS = {5: [{'id': 'f-spring', 'skill': 'spring', 'level': 'implementation'},
                    {'id': 'f-mq', 'skill': 'rabbitmq', 'level': 'implementation'},
                    {'id': 'f-db', 'skill': 'mysql', 'level': 'contribution'},
                    {'id': 'f-java', 'skill': 'java', 'level': 'implementation'},
                    {'id': 'f-redis', 'skill': 'redis', 'level': 'technology'},
                    {'id': 'f-docker', 'skill': 'docker', 'level': 'technology'}]}
APP_PROJECT = {'jobId': 'job', 'repos': [{'repositoryId': 5, 'name': 'org/shop', 'resources': {'httpRoutes': True, 'items': [
    {'name': 'product', 'evidence': []}, {'name': 'cart', 'evidence': []}]},
    'applications': {'rabbitmq': {'role': 'messaging', 'areas': [{'name': 'order', 'evidence': []}, {'name': 'notification', 'evidence': []}]},
                     'mysql': {'role': 'database', 'areas': [{'name': 'user', 'evidence': []}, {'name': 'order item', 'evidence': []}]},
                     'redis': {'role': 'caching', 'areas': [{'name': 'session', 'evidence': []}]}},
    'findings': [{'id': 'f-spring', 'skill': 'spring', 'purposes': ['api']}, {'id': 'f-mq', 'skill': 'rabbitmq', 'purposes': ['messaging']},
                 {'id': 'f-db', 'skill': 'mysql', 'purposes': ['database']}, {'id': 'f-java', 'skill': 'java', 'purposes': ['application_logic']},
                 {'id': 'f-redis', 'skill': 'redis', 'purposes': ['dependency_declared']},
                 {'id': 'f-docker', 'skill': 'docker', 'purposes': ['dependency_declared']}]}]}


def app_draft(language='vi', role='mine'):
    value = draft(language)
    value['source'] = {'repos': [{'repositoryId': 5, 'sha': 'b' * 40, 'state': 'COMPLETED', 'findings': APP_FINDINGS[5]}]}
    value['selections'] = [{'id': f['id'], 'role': role} for f in APP_FINDINGS[5]]
    return value


def test_broker_and_database_facts_carry_their_own_areas():
    payload = prepare(app_draft(), 'm', APP_PROJECT)
    facts = {f['skill']: f for f in payload['projectUses'][0]['facts']}
    assert facts['rabbitmq']['application'] == 'messaging' and facts['rabbitmq']['areas'] == ['order', 'notification']
    assert facts['mysql']['areas'] == ['user', 'order item']
    assert 'areas' not in facts['redis']  # declared dependency only
    sections = repo_use_sections([], payload, APP_PROJECT)
    lines = sections[0]['content'].splitlines()
    assert lines[:3] == ['• Xây dựng RESTful API cho product và cart bằng Spring',
                         '• Thiết kế lưu trữ dữ liệu MySQL cho user và order item',
                         '• Áp dụng RabbitMQ để xử lý bất đồng bộ cho order và notification']
    assert len(lines) == 5 and not any('Redis' in line for line in lines)  # sixth fact: skill list only
    assert len(sections[0]['citations']) == 5


def test_area_lines_from_the_model_are_checked_against_their_own_fact():
    payload = prepare(app_draft('en', 'partial'), 'm', APP_PROJECT)
    template = '• Contributed to applying RabbitMQ for asynchronous messaging in order and notification'
    def first(content):
        generated = [{'id': 'repo-uses-1', 'title': 'x', 'citations': ['github:f-mq'], 'content': content}]
        return next(l for l in repo_use_sections(generated, payload, APP_PROJECT)[0]['content'].splitlines() if 'RabbitMQ' in l)
    assert first('Used RabbitMQ to process [[order]] and [[notification]] events asynchronously') == \
        '• Used RabbitMQ to process order and notification events asynchronously'
    for bad in ('Applied RabbitMQ for asynchronous messaging in [[order]] and [[user]]',   # a MySQL area
                'Applied RabbitMQ for asynchronous messaging in [[product]]',              # an API resource
                'Applied RabbitMQ for asynchronous messaging in order, payment and shipping',  # unmarked, invented
                'Built RESTful APIs for [[order]] with RabbitMQ'):                          # broker work called an API
        assert first(bad) == template, bad


WAVE2_FINDINGS = [{'id': 'g-redis', 'skill': 'redis', 'level': 'implementation'},
                  {'id': 'g-jwt', 'skill': 'jwt', 'level': 'implementation'},
                  {'id': 'g-react', 'skill': 'react', 'level': 'contribution'}]
WAVE2_PROJECT = {'jobId': 'job', 'repos': [{'repositoryId': 6, 'name': 'org/web', 'resources': {'httpRoutes': True, 'items': []},
    'applications': {'redis': {'role': 'caching', 'areas': [{'name': 'product', 'evidence': []}, {'name': 'cart', 'evidence': []}]},
                     'jwt': {'role': 'authentication', 'areas': [{'name': 'order', 'evidence': []}, {'name': 'admin', 'evidence': []}]},
                     'react': {'role': 'ui', 'areas': [{'name': 'tour', 'evidence': []}, {'name': 'checkout', 'evidence': []}]}},
    'findings': [{'id': 'g-redis', 'skill': 'redis', 'purposes': ['caching']}, {'id': 'g-jwt', 'skill': 'jwt', 'purposes': ['authentication']},
                 {'id': 'g-react', 'skill': 'react', 'purposes': ['ui']}]}]}


def wave2_draft(language):
    value = draft(language)
    value['source'] = {'repos': [{'repositoryId': 6, 'sha': 'c' * 40, 'state': 'COMPLETED', 'findings': WAVE2_FINDINGS}]}
    value['selections'] = [{'id': 'g-redis', 'role': 'mine'}, {'id': 'g-jwt', 'role': 'mine'}, {'id': 'g-react', 'role': 'partial'}]
    return value


def test_caching_authentication_and_ui_templates():
    for language, expected in (('vi', ['• Áp dụng JWT để xác thực truy cập cho order và quản trị',
                                       '• Tham gia xây dựng giao diện React cho tour và checkout',
                                       '• Sử dụng Redis để lưu đệm dữ liệu cho product và cart']),
                               ('en', ['• Applied JWT for authentication in order and administration',
                                       '• Contributed to building the React interface for tour and checkout',
                                       '• Used Redis to cache data for product and cart'])):
        payload = prepare(wave2_draft(language), 'm', WAVE2_PROJECT)
        assert repo_use_sections([], payload, WAVE2_PROJECT)[0]['content'].splitlines() == expected


def test_a_ui_line_may_not_borrow_cache_areas():
    payload = prepare(wave2_draft('vi'), 'm', WAVE2_PROJECT)
    def react(content):
        generated = [{'id': 'repo-uses-1', 'title': 'x', 'citations': ['github:g-react'], 'content': content}]
        return next(l for l in repo_use_sections(generated, payload, WAVE2_PROJECT)[0]['content'].splitlines() if 'React' in l)
    assert react('Tham gia phát triển giao diện React cho [[tour]] và [[checkout]]') == \
        '• Tham gia phát triển giao diện React cho tour và checkout'
    assert react('Tham gia xây dựng giao diện React cho [[tour]] và [[cart]]') == \
        '• Tham gia xây dựng giao diện React cho tour và checkout'


WAVE3_FINDINGS = [{'id': 'h-junit', 'skill': 'junit', 'level': 'implementation'},
                  {'id': 'h-docker', 'skill': 'docker', 'level': 'implementation'},
                  {'id': 'h-socket', 'skill': 'socketio', 'level': 'contribution'}]
WAVE3_PROJECT = {'jobId': 'job', 'repos': [{'repositoryId': 4, 'name': 'org/platform', 'resources': {'httpRoutes': False, 'items': []},
    'applications': {'junit': {'role': 'testing', 'areas': [{'name': 'order', 'evidence': []}, {'name': 'payment', 'evidence': []}]},
                     'docker': {'role': 'containerization', 'areas': [{'name': 'user', 'evidence': []}, {'name': 'gateway', 'evidence': []}]},
                     'socketio': {'role': 'realtime', 'areas': [{'name': 'chat', 'evidence': []}]}},
    'findings': [{'id': 'h-junit', 'skill': 'junit', 'purposes': ['testing']}, {'id': 'h-docker', 'skill': 'docker', 'purposes': ['containerization']},
                 {'id': 'h-socket', 'skill': 'socketio', 'purposes': ['realtime']}]}]}


def wave3_draft(language):
    value = draft(language)
    value['source'] = {'repos': [{'repositoryId': 4, 'sha': 'd' * 40, 'state': 'COMPLETED', 'findings': WAVE3_FINDINGS}]}
    value['selections'] = [{'id': 'h-junit', 'role': 'mine'}, {'id': 'h-docker', 'role': 'mine'}, {'id': 'h-socket', 'role': 'partial'}]
    return value


def test_testing_containerization_and_realtime_templates():
    for language, expected in (('vi', ['• Đóng gói container cho user và gateway bằng Docker',
                                       '• Viết kiểm thử tự động bằng JUnit cho order và payment',
                                       '• Tham gia áp dụng Socket.IO để cập nhật thời gian thực cho chat']),
                               ('en', ['• Packaged containers for user and gateway with Docker',
                                       '• Wrote automated JUnit tests for order and payment',
                                       '• Contributed to applying Socket.IO for real-time updates in chat'])):
        payload = prepare(wave3_draft(language), 'm', WAVE3_PROJECT)
        assert repo_use_sections([], payload, WAVE3_PROJECT)[0]['content'].splitlines() == expected


def test_model_lines_for_wave3_skills_are_checked():
    payload = prepare(wave3_draft('vi'), 'm', WAVE3_PROJECT)
    def line(skill, fact, content):
        generated = [{'id': 'repo-uses-1', 'title': 'x', 'citations': [fact], 'content': content}]
        return next(l for l in repo_use_sections(generated, payload, WAVE3_PROJECT)[0]['content'].splitlines() if skill in l)
    assert line('Socket.IO', 'github:h-socket', 'Tham gia triển khai Socket.IO cho [[chat]] thời gian thực') == \
        '• Tham gia triển khai Socket.IO cho chat thời gian thực'
    assert line('JUnit', 'github:h-junit', 'Viết kiểm thử JUnit cho [[order]] và [[user]]') == \
        '• Viết kiểm thử tự động bằng JUnit cho order và payment'
