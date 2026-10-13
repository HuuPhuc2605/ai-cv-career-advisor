import pytest
from sqlalchemy import create_engine, text, select
from app.repositories.job_store import metadata, jobs
from app.services.coordinator import accept_request
from app.schemas.events import CvParseRequested


@pytest.fixture
def engine():
    engine = create_engine("sqlite://")
    metadata.create_all(engine)
    with engine.begin() as conn:
        conn.execute(text("CREATE TABLE cvs (id TEXT,user_id TEXT,file_url TEXT,file_type TEXT,version INTEGER)"))
        conn.execute(text("CREATE TABLE workflows (id TEXT,user_id TEXT,cv_id TEXT,retry_count INTEGER,current_state TEXT,deleted_at TEXT)"))
        conn.execute(text("INSERT INTO cvs VALUES ('c','owner','s3://bucket/k','pdf',2)"))
        conn.execute(text("INSERT INTO workflows VALUES ('t','owner','c',1,'PARSING',NULL)"))
    return engine


def event(**changes):
    return CvParseRequested.model_validate({"taskId": "t", "cvId": "c",
        "fileUrl": "s3://bucket/k", "fileType": "pdf", "attempt": 1, **changes})


def test_legacy_event_derives_owner_and_version_from_metadata(engine):
    key = accept_request(event(), engine)
    with engine.connect() as conn:
        job = conn.execute(select(jobs).where(jobs.c.id == key)).mappings().one()
        assert job["user_id"] == "owner"
        assert job["version"] == 2
        assert job["request"]["documentVersion"] == 2


@pytest.mark.parametrize("changes,error", [
    ({"userId": "other"}, PermissionError),
    ({"fileUrl": "s3://bucket/other"}, ValueError),
    ({"documentVersion": 1}, ValueError),
    ({"attempt": 0}, ValueError),
    ({"cvId": "missing"}, ValueError),
])
def test_invalid_metadata_and_stale_attempt_never_enqueue(engine, changes, error):
    with pytest.raises(error):
        accept_request(event(**changes), engine)
    with engine.connect() as conn:
        assert conn.execute(select(jobs)).first() is None
