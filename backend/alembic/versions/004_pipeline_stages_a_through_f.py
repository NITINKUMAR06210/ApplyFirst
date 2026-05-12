"""Extend pipeline for stages A–F: CRM fields, materials, feeds, monitoring, apply audit.

Revision ID: 004_stages
Revises: 003_jobs
Create Date: 2026-05-06
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "004_stages"
down_revision: str | None = "003_jobs"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("job_postings", sa.Column("applied_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("job_postings", sa.Column("application_portal_url", sa.String(length=2048), nullable=True))
    op.add_column("job_postings", sa.Column("follow_up_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("job_postings", sa.Column("contact_name", sa.String(length=300), nullable=True))
    op.add_column("job_postings", sa.Column("contact_email", sa.String(length=320), nullable=True))
    op.add_column(
        "job_postings",
        sa.Column("interview_rounds", sa.Integer(), server_default="0", nullable=False),
    )
    op.add_column("job_postings", sa.Column("offer_summary", sa.Text(), nullable=True))
    op.add_column(
        "job_postings",
        sa.Column("assisted_apply_opt_in", sa.Boolean(), server_default=sa.text("false"), nullable=False),
    )

    op.create_table(
        "job_application_materials",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("job_posting_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("kind", sa.String(length=40), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("sent_with_application", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["job_posting_id"], ["job_postings.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_job_application_materials_job_posting_id"), "job_application_materials", ["job_posting_id"], unique=False)
    op.create_index(op.f("ix_job_application_materials_user_id"), "job_application_materials", ["user_id"], unique=False)

    op.create_table(
        "job_feed_sources",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("feed_url", sa.String(length=2048), nullable=False),
        sa.Column("label", sa.String(length=200), nullable=True),
        sa.Column("enabled", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column("last_fetched_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_error", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_job_feed_sources_user_id"), "job_feed_sources", ["user_id"], unique=False)

    op.create_table(
        "job_feed_suggestions",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("feed_source_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("title", sa.String(length=500), nullable=False),
        sa.Column("company", sa.String(length=300), nullable=True),
        sa.Column("url", sa.String(length=2048), nullable=True),
        sa.Column("description", sa.Text(), server_default="", nullable=False),
        sa.Column("status", sa.String(length=32), server_default="pending", nullable=False),
        sa.Column("raw_payload", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["feed_source_id"], ["job_feed_sources.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_job_feed_suggestions_feed_source_id"), "job_feed_suggestions", ["feed_source_id"], unique=False)
    op.create_index(op.f("ix_job_feed_suggestions_user_id"), "job_feed_suggestions", ["user_id"], unique=False)

    op.create_table(
        "monitoring_events",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("job_posting_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("channel", sa.String(length=64), nullable=False),
        sa.Column("summary", sa.Text(), nullable=False),
        sa.Column("occurred_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("extra", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.ForeignKeyConstraint(["job_posting_id"], ["job_postings.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_monitoring_events_job_posting_id"), "monitoring_events", ["job_posting_id"], unique=False)
    op.create_index(op.f("ix_monitoring_events_user_id"), "monitoring_events", ["user_id"], unique=False)

    op.create_table(
        "apply_audit_logs",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("job_posting_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("action", sa.String(length=120), nullable=False),
        sa.Column("detail", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["job_posting_id"], ["job_postings.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_apply_audit_logs_job_posting_id"), "apply_audit_logs", ["job_posting_id"], unique=False)
    op.create_index(op.f("ix_apply_audit_logs_user_id"), "apply_audit_logs", ["user_id"], unique=False)


def downgrade() -> None:
    op.drop_index(op.f("ix_apply_audit_logs_user_id"), table_name="apply_audit_logs")
    op.drop_index(op.f("ix_apply_audit_logs_job_posting_id"), table_name="apply_audit_logs")
    op.drop_table("apply_audit_logs")

    op.drop_index(op.f("ix_monitoring_events_user_id"), table_name="monitoring_events")
    op.drop_index(op.f("ix_monitoring_events_job_posting_id"), table_name="monitoring_events")
    op.drop_table("monitoring_events")

    op.drop_index(op.f("ix_job_feed_suggestions_user_id"), table_name="job_feed_suggestions")
    op.drop_index(op.f("ix_job_feed_suggestions_feed_source_id"), table_name="job_feed_suggestions")
    op.drop_table("job_feed_suggestions")

    op.drop_index(op.f("ix_job_feed_sources_user_id"), table_name="job_feed_sources")
    op.drop_table("job_feed_sources")

    op.drop_index(op.f("ix_job_application_materials_user_id"), table_name="job_application_materials")
    op.drop_index(op.f("ix_job_application_materials_job_posting_id"), table_name="job_application_materials")
    op.drop_table("job_application_materials")

    op.drop_column("job_postings", "assisted_apply_opt_in")
    op.drop_column("job_postings", "offer_summary")
    op.drop_column("job_postings", "interview_rounds")
    op.drop_column("job_postings", "contact_email")
    op.drop_column("job_postings", "contact_name")
    op.drop_column("job_postings", "follow_up_at")
    op.drop_column("job_postings", "application_portal_url")
    op.drop_column("job_postings", "applied_at")
