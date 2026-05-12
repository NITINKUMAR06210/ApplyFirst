from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import DateTime, String, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class User(Base):
    __tablename__ = "users"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    email: Mapped[str] = mapped_column(String(320), unique=True, index=True, nullable=False)
    hashed_password: Mapped[str] = mapped_column(String(255), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    llm_settings: Mapped["UserLLMSettings | None"] = relationship(
        "UserLLMSettings",
        back_populates="user",
        uselist=False,
        cascade="all, delete-orphan",
    )

    profile: Mapped["UserProfile | None"] = relationship(
        "UserProfile",
        back_populates="user",
        uselist=False,
        cascade="all, delete-orphan",
    )

    resume_history: Mapped[list["ResumeUploadHistory"]] = relationship(
        "ResumeUploadHistory",
        back_populates="user",
        cascade="all, delete-orphan",
    )

    job_postings: Mapped[list["JobPosting"]] = relationship(
        "JobPosting",
        back_populates="user",
        cascade="all, delete-orphan",
    )
    job_matches: Mapped[list["JobMatchRecord"]] = relationship(
        "JobMatchRecord",
        back_populates="user",
        cascade="all, delete-orphan",
    )
    matching_feedback: Mapped[list["MatchingFeedback"]] = relationship(
        "MatchingFeedback",
        cascade="all, delete-orphan",
    )

