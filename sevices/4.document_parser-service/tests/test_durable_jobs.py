import pytest
from sqlalchemy import create_engine, select, update
from app.repositories.job_store import JobStore, metadata, jobs, outbox, now
from app.schemas.events import CvParseRequested
from datetime import timedelta


@pytest.fixture
def store():
    engine = create_engine("sqlite://")
    metadata.create_all(engine)
    return JobStore(engine)


def request(**changes):
    payload = {"taskId": "t", "cvId": "c", "fileUrl": "s3://bucket/c.pdf", "fileType": "pdf"}
    return CvParseRequested.model_validate({**payload, **changes})


def test_duplicate_claim_and_atomic_terminal(store):
    key = store.enqueue(request(), "owner", 1)
    assert store.enqueue(request(), "owner", 1) == key
    job = store.claim(key, 60)
    assert store.claim(key, 60) is None
    assert store.finish(job, {"taskId": "t", "cvId": "c", "extractedData": {}}, "cv.parsed")
    assert not store.finish(job, {}, "cv.parsed")
    assert store.claim(key, 60) is None
    with store.engine.connect() as conn:
        assert len(conn.execute(select(outbox)).all()) == 1


def test_attempts_have_separate_identity_and_stable_replay(store):
    first = store.enqueue(request(attempt=0), "owner", 1)
    second = store.enqueue(request(attempt=1), "owner", 1)
    assert first != second
    store.finish(store.claim(first, 60), {"reason": "LLM_TIMEOUT"}, "cv.parse.failed")
    class Publisher:
        def __init__(self):
            self.payloads = []
        def publish(self, key, payload):
            self.payloads.append(payload)
            raise ConnectionError()
    publisher = Publisher()
    for _ in range(2):
        with pytest.raises(ConnectionError):
            store.relay(publisher)
    assert publisher.payloads[0]["eventId"] == publisher.payloads[1]["eventId"]


def test_recovery_and_stale_worker_cannot_commit(store):
    key = store.enqueue(request(), "owner", 1)
    old = store.claim(key, 60)
    with store.engine.begin() as conn:
        conn.execute(update(jobs).where(jobs.c.id == key).values(lease_until=now() - timedelta(seconds=1)))
    assert key in store.recoverable()
    current = store.claim(key, 60)
    assert not store.finish(old, {}, "cv.parsed")
    assert store.finish(current, {}, "cv.parsed")


def test_conflicting_duplicate_rejected(store):
    store.enqueue(request(), "owner", 1)
    with pytest.raises(ValueError):
        store.enqueue(request(fileUrl="s3://bucket/other.pdf"), "owner", 1)


def test_retry_budget_survives_new_worker(store):
    key = store.enqueue(request(), "owner", 1)
    old = store.claim(key, 60)
    store.retry_later(old, -1)
    current = store.claim(key, 60)
    assert current["failures"] == 1
    assert not store.finish(old, {}, "cv.parsed")


def test_revision_owner_conflict_and_confirmation(store):
    key = store.enqueue(request(), "owner", 1)
    store.finish(store.claim(key, 60), {"extractedData": {}}, "cv.parsed")
    with pytest.raises(LookupError):
        store.revise("c", "other", key, {})
    revision = store.revise("c", "owner", key, {"skills": ["Python"]})
    store.confirm(revision, "owner")
    store.confirm(revision, "owner")
    with pytest.raises(ValueError):
        store.revise("c", "owner", key, {})
    new = store.revise("c", "owner", revision, {"skills": ["Python", "React"]})
    with pytest.raises(ValueError):
        store.confirm(revision, "owner")


def test_tombstone_blocks_finish_claim_and_new_request(store):
    from app.repositories.job_store import tombstones
    key = store.enqueue(request(), "owner", 1)
    job = store.claim(key, 60)
    with store.engine.begin() as conn:
        conn.execute(tombstones.insert().values(user_id="owner", request_id="delete", created_at=now()))
    assert not store.finish(job, {}, "cv.parsed")
    assert store.claim(key, 60) is None
    with pytest.raises(PermissionError):
        store.enqueue(request(attempt=1), "owner", 1)


def test_legacy_write_failure_rolls_back_result_and_outbox(store):
    from sqlalchemy.exc import SQLAlchemyError
    key = store.enqueue(request(), "owner", 1)
    job = store.claim(key, 60)
    with pytest.raises(SQLAlchemyError):
        store.finish(job, {"extractedData": {}}, "cv.parsed", save_analysis=True)
    with store.engine.connect() as conn:
        assert conn.execute(select(jobs.c.state)).scalar() == "RUNNING"
        assert conn.execute(select(outbox)).first() is None
