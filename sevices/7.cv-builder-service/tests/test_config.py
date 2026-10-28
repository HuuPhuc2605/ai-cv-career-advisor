import pytest

from app.config import configure_runtime


def test_runtime_config_reports_all_missing_settings_without_values(monkeypatch):
    for name in ('SUPABASE_URL', 'SUPABASE_SECRET_KEY', 'GEMINI_API_KEY',
                 'CV_BUILDER_MODEL', 'ADVISOR_MODEL', 'CV_BUILDER_INTERNAL_KEY'):
        monkeypatch.delenv(name, raising=False)

    with pytest.raises(RuntimeError) as error:
        configure_runtime()

    message = str(error.value)
    assert 'SUPABASE_URL' in message
    assert 'SUPABASE_SECRET_KEY' in message
    assert 'GEMINI_API_KEY' in message
    assert 'CV_BUILDER_MODEL' in message
    assert 'CV_BUILDER_INTERNAL_KEY' in message


def test_runtime_config_maps_advisor_model(monkeypatch):
    monkeypatch.setenv('SUPABASE_URL', 'https://fixture.invalid')
    monkeypatch.setenv('SUPABASE_SECRET_KEY', 'synthetic-secret')
    monkeypatch.setenv('GEMINI_API_KEY', 'synthetic-gemini')
    monkeypatch.setenv('ADVISOR_MODEL', 'fixture-model')
    monkeypatch.setenv('CV_BUILDER_INTERNAL_KEY', 'x' * 32)
    monkeypatch.delenv('CV_BUILDER_MODEL', raising=False)

    configure_runtime()

    assert __import__('os').environ['CV_BUILDER_MODEL'] == 'fixture-model'
