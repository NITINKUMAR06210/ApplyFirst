from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, String, Text, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class JobPosting(Base):
    __tablename__ = "job_postings"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), index=True)
    title: Mapped[str] = mapped_column(String(300), nullable=False)
    company: Mapped[str | None] = mapped_column(String(300), nullable=True)
    source: Mapped[str | None] = mapped_column(String(120), nullable=True)
    url: Mapped[str | None] = mapped_column(String(2048), nullable=True)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    pipeline_status: Mapped[str] = mapped_column(String(32), nullable=False, default="discovered")
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    applied_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    application_portal_url: Mapped[str | None] = mapped_column(String(2048), nullable=True)
    follow_up_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    contact_name: Mapped[str | None] = mapped_column(String(300), nullable=True)
    contact_email: Mapped[str | None] = mapped_column(String(320), nullable=True)
    interview_rounds: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    offer_summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    assisted_apply_opt_in: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="false")

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    user: Mapped["User"] = relationship("User", back_populates="job_postings")
    matches: Mapped[list["JobMatchRecord"]] = relationship(
        "JobMatchRecord",
        back_populates="job_posting",
        cascade="all, delete-orphan",
    )
    materials: Mapped[list["JobApplicationMaterial"]] = relationship(
        "JobApplicationMaterial",
        back_populates="job_posting",
        cascade="all, delete-orphan",
    )
    monitoring_events: Mapped[list["MonitoringEvent"]] = relationship(
        "MonitoringEvent",
        back_populates="job_posting",
    )
    apply_audit_logs: Mapped[list["ApplyAuditLog"]] = relationship(
        "ApplyAuditLog",
        back_populates="job_posting",
        cascade="all, delete-orphan",
    )
