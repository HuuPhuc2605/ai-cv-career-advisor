from types import SimpleNamespace

import pytest

from app.core.capability_cache import check_capability


def test_schema_probe_reused_only_within_ttl_and_per_client(monkeypatch):
    now = [100]
    monkeypatch.setattr("app.core.capability_cache.time.monotonic", lambda: now[0])
    client, other = SimpleNamespace(), SimpleNamespace()
    calls = []
    probe = lambda: calls.append(True)
    check_capability(client, "schema", probe)
    check_capability(client, "schema", probe)
    assert len(calls) == 1
    check_capability(other, "schema", probe)
    now[0] += 31
    check_capability(client, "schema", probe)
    assert len(calls) == 3


def test_failed_probe_is_never_cached():
    client = SimpleNamespace()
    for _ in range(2):
        with pytest.raises(ConnectionError):
            check_capability(client, "schema", lambda: (_ for _ in ()).throw(ConnectionError()))
    calls = []
    check_capability(client, "schema", lambda: calls.append(True))
    assert calls == [True]
