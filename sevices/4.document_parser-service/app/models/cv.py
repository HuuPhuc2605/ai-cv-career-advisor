from datetime import datetime

from sqlalchemy import DateTime, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


class Cv(Base):
    __tablename__ = "cvs"

    id: Mapped[str] = mapped_column(String, primary_key=True)
    file_url: Mapped[str] = mapped_column(Text, nullable=False)
    file_type: Mapped[str] = mapped_column(String, nullable=False)
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    file_hash: Mapped[str | None] = mapped_column(String, nullable=True, index=True)
    uploaded_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)

    analyses: Mapped[list["CvAnalysis"]] = relationship(back_populates="cv")


from app.models.cv_analysis import CvAnalysis
