"""Durable request inbox, leases and atomic result/outbox commits."""
from datetime import datetime, timedelta, timezone
import hashlib
import uuid

from sqlalchemy import (Table, Column, MetaData, String, JSON, DateTime,
                        Integer, Boolean, select, update, insert, delete, or_, text)
from sqlalchemy.exc import IntegrityError

metadata = MetaData()
account_locks = Table("parser_account_locks", metadata,
                      Column("user_id", String(100), primary_key=True))
revisions = Table("parser_revisions", metadata,
    Column("id", String(64), primary_key=True),
    Column("cv_id", String(200), nullable=False),
    Column("user_id", String(100), nullable=False),
    Column("parent_id", String(64), nullable=False),
    Column("data", JSON, nullable=False),
    Column("confirmed", Boolean, nullable=False, default=False),
    Column("created_at", DateTime(timezone=True), nullable=False))
jobs = Table(
    "parser_jobs", metadata,
    Column("id", String(64), primary_key=True),
    Column("event_id", String(200), unique=True, nullable=False),
    Column("task_id", String(200), nullable=False),
    Column("cv_id", String(200), nullable=False),
    Column("user_id", String(100), nullable=False),
    Column("version", Integer, nullable=False),
    Column("attempt", Integer, nullable=False),
    Column("failures", Integer, nullable=False, default=0),
    Column("request", JSON, nullable=False),
    Column("state", String(20), nullable=False),
    Column("lease_token", String(64)),
    Column("lease_until", DateTime(timezone=True)),
    Column("result", JSON),
    Column("created_at", DateTime(timezone=True), nullable=False),
)
outbox = Table(
    "parser_outbox", metadata,
    Column("id", String(64), primary_key=True),
    Column("job_id", String(64), unique=True, nullable=False),
    Column("routing_key", String(100), nullable=False),
    Column("payload", JSON, nullable=False),
    Column("sent_at", DateTime(timezone=True)),
)
tombstones = Table(
    "parser_deletions", metadata,
    Column("user_id", String(100), primary_key=True),
    Column("request_id", String(200), nullable=False),
    Column("created_at", DateTime(timezone=True), nullable=False),
)


def now() -> datetime:
    return datetime.now(timezone.utc)


class JobStore:
    def __init__(self, engine) -> None:
        self.engine = engine

    def lock_account(self, conn, user_id: str) -> None:
        conn.execute(text("INSERT INTO parser_account_locks (user_id) VALUES (:id) "
                          "ON CONFLICT (user_id) DO NOTHING"), {"id": user_id})
        conn.execute(select(account_locks).where(account_locks.c.user_id == user_id).with_for_update())

    def enqueue(self, event, user_id: str, version: int) -> str:
        identity = f"{event.task_id}:{event.cv_id}:{version}:{event.attempt}:{event.document_type}"
        job_id = hashlib.sha256(identity.encode()).hexdigest()
        payload = event.model_dump(mode="json", by_alias=True)
        payload.update(userId=user_id, documentVersion=version)
        try:
            with self.engine.begin() as conn:
                self.lock_account(conn, user_id)
                if conn.execute(select(tombstones).where(tombstones.c.user_id == user_id)).first():
                    raise PermissionError("Account deletion in progress")
                conn.execute(insert(jobs).values(
                    id=job_id, event_id=event.event_id or job_id,
                    task_id=event.task_id, cv_id=event.cv_id, user_id=user_id,
                    version=version, attempt=event.attempt, request=payload,
                    state="PENDING", created_at=now()))
        except IntegrityError:
            with self.engine.connect() as conn:
                existing = conn.execute(select(jobs).where(jobs.c.id == job_id)).mappings().first()
                if existing is None or existing["request"] != payload:
                    raise ValueError("Conflicting request identity") from None
        return job_id

    def claim(self, job_id: str, seconds: int) -> dict | None:
        token = uuid.uuid4().hex
        with self.engine.begin() as conn:
            row = conn.execute(select(jobs).where(jobs.c.id == job_id)).mappings().first()
            if not row or conn.execute(select(tombstones).where(
                    tombstones.c.user_id == row["user_id"])).first():
                return None
            self.lock_account(conn, row["user_id"])
            if conn.execute(select(tombstones).where(tombstones.c.user_id == row["user_id"])).first():
                return None
            count = conn.execute(update(jobs).where(
                jobs.c.id == job_id,
                or_(jobs.c.state == "PENDING",
                    (jobs.c.state == "RUNNING") & (jobs.c.lease_until < now()))
            ).values(state="RUNNING", lease_token=token,
                     lease_until=now() + timedelta(seconds=seconds))).rowcount
            return {**dict(row), "lease_token": token} if count else None

    def release(self, job_id: str, token: str) -> None:
        with self.engine.begin() as conn:
            conn.execute(update(jobs).where(jobs.c.id == job_id,
                         jobs.c.lease_token == token, jobs.c.state == "RUNNING")
                         .values(state="PENDING", lease_until=None, lease_token=None))

    def retry_later(self, job: dict, delay: int) -> None:
        with self.engine.begin() as conn:
            conn.execute(update(jobs).where(jobs.c.id == job["id"],
                jobs.c.lease_token == job["lease_token"], jobs.c.state == "RUNNING")
                .values(failures=jobs.c.failures + 1, lease_token=None,
                        lease_until=now() + timedelta(seconds=delay)))

    def finish(self, job: dict, payload: dict, routing_key: str,
               save_analysis: bool = False) -> bool:
        payload = {**payload, "eventId": job["id"], "attempt": job["attempt"],
                   "documentVersion": job["version"], "userId": job["user_id"],
                   "schemaVersion": "1.0", "occurredAt": now().isoformat()}
        with self.engine.begin() as conn:
            self.lock_account(conn, job["user_id"])
            if conn.execute(select(tombstones).where(
                    tombstones.c.user_id == job["user_id"])).first():
                return False
            count = conn.execute(update(jobs).where(
                jobs.c.id == job["id"], jobs.c.lease_token == job["lease_token"],
                jobs.c.state == "RUNNING", jobs.c.lease_until > now()
            ).values(state="COMPLETED" if routing_key == "cv.parsed" else "FAILED",
                     result=payload, lease_until=None, lease_token=None)).rowcount
            if not count:
                return False
            if save_analysis:
                legacy = Table("cv_analyses", MetaData(), autoload_with=conn)
                conn.execute(insert(legacy).values(task_id=job["task_id"], cv_id=job["cv_id"],
                    extracted_data=payload["extractedData"], created_at=now()))
            conn.execute(insert(outbox).values(id=job["id"], job_id=job["id"],
                         routing_key=routing_key, payload=payload))
            return True

    def recoverable(self) -> list[str]:
        with self.engine.connect() as conn:
            return list(conn.execute(select(jobs.c.id).where(or_(
                jobs.c.state == "PENDING",
                (jobs.c.state == "RUNNING") & (jobs.c.lease_until < now()))).limit(50)).scalars())

    def relay(self, publisher) -> int:
        sent = 0
        with self.engine.connect() as conn:
            pending = conn.execute(select(outbox).where(outbox.c.sent_at.is_(None)).limit(50)).mappings().all()
        for row in pending:
            with self.engine.begin() as conn:
                owner = row["payload"].get("userId")
                if owner:
                    self.lock_account(conn, owner)
                    if conn.execute(select(tombstones).where(tombstones.c.user_id == owner)).first():
                        conn.execute(delete(outbox).where(outbox.c.id == row["id"]))
                        continue
                publisher.publish(row["routing_key"], row["payload"])
                conn.execute(update(outbox).where(outbox.c.id == row["id"]).values(sent_at=now()))
            sent += 1
        return sent

    def latest(self, cv_id: str, user_id: str | None = None) -> dict | None:
        query = select(jobs).where(jobs.c.cv_id == cv_id)
        if user_id:
            query = query.where(jobs.c.user_id == user_id)
        with self.engine.connect() as conn:
            row = conn.execute(query.order_by(jobs.c.created_at.desc()).limit(1)).mappings().first()
            if row and conn.execute(select(tombstones).where(
                    tombstones.c.user_id == row["user_id"])).first():
                return None
            return dict(row) if row else None

    def check_schema(self) -> None:
        with self.engine.connect() as conn:
            for table in (jobs, outbox, tombstones, account_locks, revisions):
                conn.execute(select(table).limit(0))

    def revise(self, cv_id: str, user_id: str, parent_id: str, data: dict) -> str:
        revision_id = uuid.uuid4().hex
        with self.engine.begin() as conn:
            self.lock_account(conn, user_id)
            if conn.execute(select(tombstones).where(tombstones.c.user_id == user_id)).first():
                raise PermissionError("Account deletion in progress")
            parent = conn.execute(select(jobs).where(jobs.c.id == parent_id,
                jobs.c.cv_id == cv_id, jobs.c.user_id == user_id,
                jobs.c.state == "COMPLETED")).first()
            previous = conn.execute(select(revisions).where(revisions.c.id == parent_id,
                revisions.c.cv_id == cv_id, revisions.c.user_id == user_id)).first()
            if not parent and not previous:
                raise LookupError("Parent revision not found")
            if conn.execute(select(revisions).where(revisions.c.parent_id == parent_id)).first():
                raise ValueError("Revision has already been superseded")
            conn.execute(insert(revisions).values(id=revision_id, cv_id=cv_id,
                user_id=user_id, parent_id=parent_id, data=data, confirmed=False, created_at=now()))
        return revision_id

    def confirm(self, revision_id: str, user_id: str) -> None:
        with self.engine.begin() as conn:
            self.lock_account(conn, user_id)
            if conn.execute(select(tombstones).where(tombstones.c.user_id == user_id)).first():
                raise PermissionError("Account deletion in progress")
            revision = conn.execute(select(revisions).where(revisions.c.id == revision_id,
                revisions.c.user_id == user_id)).mappings().first()
            if not revision:
                raise LookupError("Revision not found")
            if conn.execute(select(revisions).where(revisions.c.parent_id == revision_id)).first():
                raise ValueError("Revision has been superseded")
            conn.execute(update(revisions).where(revisions.c.id == revision_id).values(confirmed=True))

    def delete_account(self, user_id: str, request_id: str, storage) -> None:
        # This runtime never uploads source objects: only deletes registered cvs references.
        with self.engine.begin() as conn:
            self.lock_account(conn, user_id)
            conn.execute(text("INSERT INTO parser_deletions (user_id,request_id,created_at) "
                "VALUES (:u,:r,:t) ON CONFLICT (user_id) DO NOTHING"),
                {"u": user_id, "r": request_id, "t": now()})
        with self.engine.begin() as conn:
            self.lock_account(conn, user_id)
            cvs = conn.execute(text("SELECT id,file_url FROM cvs WHERE user_id=:u"), {"u": user_id}).mappings().all()
            for cv in cvs:
                storage.delete(cv["file_url"])
                conn.execute(text("DELETE FROM cv_analyses WHERE cv_id=:id"), {"id": cv["id"]})
            conn.execute(delete(outbox).where(outbox.c.job_id.in_(
                select(jobs.c.id).where(jobs.c.user_id == user_id))))
            conn.execute(delete(revisions).where(revisions.c.user_id == user_id))
            conn.execute(delete(jobs).where(jobs.c.user_id == user_id))
            conn.execute(text("DELETE FROM cvs WHERE user_id=:u"), {"u": user_id})
