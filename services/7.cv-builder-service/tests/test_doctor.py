"""Deployment checks report the actual missing dependency without exposing secrets."""
import importlib.util
from pathlib import Path


def test_doctor_detects_missing_advisor_migration_even_when_builder_health_passes(monkeypatch):
    path = Path(__file__).resolve().parents[3] / 'scripts/cv-builder-doctor.py'
    spec = importlib.util.spec_from_file_location('builder_doctor', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    class Backend:
        def __init__(self, *_):
            self.http = type('Client', (), {'close': lambda self: None})()
        def rpc(self, name, **_):
            if name == 'advisor_builder_evidence':
                raise module.PersistenceError(404, 'PGRST202')
            return {'contractVersion': 1}
    monkeypatch.setattr(module, 'Backend', Backend)
    monkeypatch.setattr(module.httpx, 'get', lambda *a, **k: type('Response', (), {
        'is_success': True, 'status_code': 200, 'json': lambda self: {'public': False}})())
    config = {'SUPABASE_URL': 'https://fixture.invalid', 'SUPABASE_SECRET_KEY': 'sb_secret_synthetic',
        'GEMINI_API_KEY': 'synthetic', 'ADVISOR_MODEL': 'fixture', 'CV_BUILDER_INTERNAL_KEY': 'x'*32}
    result = module.inspect(config)
    assert result['cv_builder_operation']['ready']
    assert not result['advisorEvidence']['ready']
    assert result['advisorEvidence']['code'] == 'PGRST202'
    assert result['privateBucket']['ready']
    assert 'sb_secret' not in str(result) and 'synthetic' not in str(result)


def test_doctor_missing_config_does_not_attempt_network(monkeypatch):
    path = Path(__file__).resolve().parents[3] / 'scripts/cv-builder-doctor.py'
    spec = importlib.util.spec_from_file_location('builder_doctor_empty', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    monkeypatch.setattr(module, 'Backend', lambda *_: (_ for _ in ()).throw(AssertionError('Unexpected network')))
    result = module.inspect({})
    assert result and not any(c['ready'] for c in result.values())


def test_doctor_labels_unregistered_supabase_key(monkeypatch):
    path = Path(__file__).resolve().parents[3] / 'scripts/cv-builder-doctor.py'
    spec = importlib.util.spec_from_file_location('builder_doctor_unauthorized', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)

    class Backend:
        def __init__(self, *_):
            self.http = type('Client', (), {'close': lambda self: None})()

        def rpc(self, *_args, **_kwargs):
            raise module.PersistenceError(401)

    monkeypatch.setattr(module, 'Backend', Backend)
    monkeypatch.setattr(module.httpx, 'get', lambda *a, **k: type('Response', (), {
        'is_success': False, 'status_code': 401, 'json': lambda self: {}})())
    config = {
        'SUPABASE_URL': 'https://fixture.invalid',
        'SUPABASE_SECRET_KEY': 'sb_secret_synthetic',
        'GEMINI_API_KEY': 'synthetic',
        'ADVISOR_MODEL': 'fixture',
        'CV_BUILDER_INTERNAL_KEY': 'x' * 32,
    }

    result = module.inspect(config)
    assert result['cv_builder_operation'] == {
        'ready': False, 'status': 401, 'code': 'INVALID_API_KEY'}
    assert result['privateBucket']['code'] == 'STORAGE_UNAVAILABLE'
