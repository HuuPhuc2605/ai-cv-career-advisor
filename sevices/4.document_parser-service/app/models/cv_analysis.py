from datetime import datetime
from typing import Any

from sqlalchemy import DateTime, ForeignKey, JSON, String, BigInteger
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


class CvAnalysis(Base):
    __tablename__ = "cv_analyses"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    task_id: Mapped[str] = mapped_column(String, nullable=False, index=True)
    cv_id: Mapped[str] = mapped_column(ForeignKey("cvs.id"), nullable=False, index=True)
    extracted_data: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)

    cv: Mapped["Cv"] = relationship(back_populates="analyses")


from app.models.cv import Cv
