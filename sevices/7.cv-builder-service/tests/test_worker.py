from app import worker
from app.domain import prepare


def test_cleanup_failure_does_not_block_queued_export(monkeypatch):
    calls = []

    class Store:
        def rpc(self, name, **args):
            calls.append(name)
            if name == 'cv_builder_operation':
                action = args['p_action']
                if action == 'cleanup_next':
                    return {'object_key': 'legacy-key'}
                if action == 'cleanup_fail':
                    return {}
                if action == 'next':
                    return {'user': 'owner', 'id': 'job-id', 'draftId': 'draft-id'}
                if action == 'job':
                    return {'id': 'job-id', 'kind': 'export', 'state': 'QUEUED'}
                raise AssertionError(action)
            if name == 'cv_builder_claim_export_snapshot':
                return {'id': 'job-id', 'kind': 'export', 'draft_id': 'draft-id',
                        'input': {'profile': {}, 'sections': [], 'contentHash': 'hash',
                                  'revisionId': 'revision-id'},
                        'object_key': 'cv-builder/owner/draft-id/token.pdf'}
            if name == 'cv_builder_queue_age':
                return 0
            if name == 'cv_builder_finish_export_snapshot':
                return {'ok': True}
            raise AssertionError(name)

    class Storage:
        def delete(self, key):
            raise ValueError('stale cleanup key')

        def upload(self, key, data):
            calls.append('upload')

    monkeypatch.setattr(worker, 'digest', lambda value: 'hash')
    monkeypatch.setattr(worker, 'render', lambda document: b'%PDF-1.7')
    assert worker.work(Store(), None, None, Storage())
    assert 'cv_builder_claim_export_snapshot' in calls
    assert 'upload' in calls
    assert 'cv_builder_finish_export_snapshot' in calls


def test_generation_does_not_reinsert_sidebar_project_fragments():
    text = ('DỰ ÁN NỔI BẬT\nJWT Socket.IO Service-Based E-Commerce System\n'
            'Spring Boot · Node.js · React\nThiết kế API.\n'
            'CƠ SỞ DỮ LIỆU\nRedis DynamoDB\n'
            'Docker AWS Real-Time Chat Service\nNode.js · Socket.IO · Redis\n'
            'Xây dựng chat.\nKINH NGHIỆM\n')
    cv = {'data': {'sourceSegments': [{'sourceId': 'page-1', 'text': text}]}}
    fragments = ['JWT Socket.IO Service-Based E-Commerce System', 'CƠ SỞ DỮ LIỆU',
                 'Real-Time Chat Service']
    draft = {'id': 'draft', 'github_job_id': 'github', 'source': {'repos': []},
             'cv': cv, 'version': 1, 'selections': [],
             'profile': {'name': 'Synthetic Candidate', 'targetRole': 'Engineer',
                         'projects': '\n'.join(fragments), 'language': 'vi'},
             'sections': [{'id': f'profile-project-{i}', 'title': 'Dự án nổi bật',
                           'content': fragment, 'citations': ['user:projects']}
                          for i, fragment in enumerate(fragments)]}
    input_value = prepare(draft, 'test-model')
    saved = {}

    class Store:
        def rpc(self, name, **args):
            if name == 'cv_builder_queue_age':
                return 0
            if name == 'cv_builder_check_source':
                return {}
            assert name == 'cv_builder_operation'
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
                return draft
            if action == 'finish':
                saved['sections'] = args['p_args']['sections']
                return {}
            raise AssertionError(action)

    class Sources:
        def evidence(self, user, job_id):
            return draft['source']

    class Generator:
        def generate(self, payload):
            return [{'id': 'model-fragment', 'title': 'Dự án nổi bật',
                     'content': 'CƠ SỞ DỮ LIỆU', 'citations': ['cv:page-1']}]

    assert worker.work(Store(), Sources(), Generator(), None)
    projects = [section for section in saved['sections'] if section['title'] == 'Dự án nổi bật']
    assert [section['id'] for section in projects] == ['profile-project-0', 'profile-project-1']
    assert projects[0]['content'].startswith('Service-Based E-Commerce System')
    assert projects[1]['content'].startswith('Real-Time Chat Service')
