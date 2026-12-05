from collections.abc import Mapping
from datetime import datetime
from typing import Any

from sqlalchemy import select, update
from sqlalchemy.orm import Session, sessionmaker

from app.models.cv import Cv
from app.models.cv_analysis import CvAnalysis
from app.models.skill import Skill


class SqlAlchemyParserRepository:
    def __init__(self, session_factory: sessionmaker[Session]) -> None:
        self.session_factory = session_factory

    def find_completed_by_hash(self, file_hash: str) -> Mapping[str, object] | None:
        # Cross-document hash reuse is disabled until owner/model/catalog cache
        # scoping is represented in the persistence contract.
        return None

    def _legacy_unscoped_lookup(self, file_hash: str) -> Mapping[str, object] | None:
        with self.session_factory() as session:
            statement = (
                select(CvAnalysis)
                .join(Cv, Cv.id == CvAnalysis.cv_id)
                .where(Cv.file_hash == file_hash, CvAnalysis.extracted_data.is_not(None))
                .order_by(CvAnalysis.created_at.desc())
                .limit(1)
            )
            analysis = session.scalar(statement)
        if analysis is None:
            return None
        return {"extracted_data": analysis.extracted_data}

    def update_cv_file_metadata(
        self, cv_id: str, file_url: str, file_hash: str
    ) -> None:
        with self.session_factory() as session:
            session.execute(
                update(Cv)
                .where(Cv.id == cv_id)
                .values(file_url=file_url, file_hash=file_hash)
            )
            session.commit()

    def save_extracted_data(
        self, task_id: str, cv_id: str, extracted_data: Mapping[str, object]
    ) -> None:
        with self.session_factory() as session:
            statement = select(CvAnalysis).where(
                CvAnalysis.task_id == task_id, CvAnalysis.cv_id == cv_id
            )
            analysis = session.scalar(statement)
            if analysis is None:
                analysis = CvAnalysis(
                    task_id=task_id,
                    cv_id=cv_id,
                    extracted_data=dict(extracted_data),
                    created_at=datetime.utcnow(),
                )
                session.add(analysis)
            else:
                analysis.extracted_data = dict(extracted_data)
            session.commit()

    def get_latest_by_cv_id(self, cv_id: str) -> Mapping[str, object] | None:
        with self.session_factory() as session:
            statement = (
                select(CvAnalysis)
                .where(CvAnalysis.cv_id == cv_id)
                .order_by(CvAnalysis.created_at.desc())
                .limit(1)
            )
            analysis = session.scalar(statement)
        if analysis is None:
            return None
        return {
            "id": analysis.id,
            "task_id": analysis.task_id,
            "cv_id": analysis.cv_id,
            "extracted_data": analysis.extracted_data,
            "created_at": analysis.created_at,
        }

    def get_retry_request(self, cv_id: str) -> Mapping[str, object]:
        with self.session_factory() as session:
            cv = session.get(Cv, cv_id)
        if cv is None:
            raise LookupError(cv_id)
        return {"cv_id": cv.id, "file_url": cv.file_url, "file_type": cv.file_type}


class SqlAlchemySkillCatalogRepository:
    def __init__(self, session_factory: sessionmaker[Session]) -> None:
        self.session_factory = session_factory

    def find_canonical(self, normalized_name: str) -> str | None:
        with self.session_factory() as session:
            statement = select(Skill.name).where(Skill.normalized_name == normalized_name)
            return session.scalar(statement)
