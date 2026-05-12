"""Production D/E/F: feed scheduling, email sync, assisted apply runs, dead letters.

Revision ID: 005_prod
Revises: 004_stages
Create Date: 2026-05-07
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "005_prod"
down_revision: str | None = "004_stages"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("job_feed_sources", sa.Column("poll_interval_seconds", sa.Integer(), server_default="3600", nullable=False))
    op.add_column("job_feed_sources", sa.Column("next_scheduled_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("job_feed_suggestions", sa.Column("relevance_score", sa.Float(), nullable=True))

    op.create_table(
        "email_connections",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("provider", sa.String(length=32), nullable=False),
        sa.Column("label", sa.String(length=200), nullable=True),
        sa.Column("imap_host", sa.String(length=255), nullable=True),
        sa.Column("imap_port", sa.Integer(), server_default="993", nullable=False),
        sa.Column("imap_use_ssl", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column("username", sa.String(length=320), nullable=True),
        sa.Column("password_encrypted", sa.Text(), nullable=True),
        sa.Column("oauth_metadata", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("sync_cursor", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("enabled", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column("last_sync_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_error", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_email_connections_user_id"), "email_connections", ["user_id"], unique=False)

    op.create_table(
        "email_messages",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("connection_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("external_uid", sa.String(length=255), nullable=False),
        sa.Column("subject", sa.String(length=998), nullable=True),
        sa.Column("from_address", sa.String(length=500), nullable=True),
        sa.Column("snippet", sa.Text(), nullable=True),
        sa.Column("received_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("job_posting_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("link_status", sa.String(length=32), server_default="unlinked", nullable=False),
        sa.Column("classification", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("raw_headers", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["connection_id"], ["email_connections.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["job_posting_id"], ["job_postings.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("connection_id", "external_uid", name="uq_email_messages_conn_uid"),
    )
    op.create_index(op.f("ix_email_messages_connection_id"), "email_messages", ["connection_id"], unique=False)
    op.create_index(op.f("ix_email_messages_job_posting_id"), "email_messages", ["job_posting_id"], unique=False)
    op.create_index(op.f("ix_email_messages_user_id"), "email_messages", ["user_id"], unique=False)

    op.create_table(
        "assisted_apply_runs",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("job_posting_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("target_domain", sa.String(length=255), nullable=True),
        sa.Column("plan_json", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("consent_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("confirmed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("error", sa.Text(), nullable=True),
        sa.Column("idempotency_key", sa.String(length=64), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["job_posting_id"], ["job_postings.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_assisted_apply_runs_job_posting_id"), "assisted_apply_runs", ["job_posting_id"], unique=False)
    op.create_index(op.f("ix_assisted_apply_runs_user_id"), "assisted_apply_runs", ["user_id"], unique=False)

    op.create_table(
        "worker_dead_letters",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("queue_name", sa.String(length=120), nullable=False),
        sa.Column("task_name", sa.String(length=120), nullable=False),
        sa.Column("payload", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("error", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )


def downgrade() -> None:
    op.drop_table("worker_dead_letters")
    op.drop_index(op.f("ix_assisted_apply_runs_user_id"), table_name="assisted_apply_runs")
    op.drop_index(op.f("ix_assisted_apply_runs_job_posting_id"), table_name="assisted_apply_runs")
    op.drop_table("assisted_apply_runs")
    op.drop_index(op.f("ix_email_messages_user_id"), table_name="email_messages")
    op.drop_index(op.f("ix_email_messages_job_posting_id"), table_name="email_messages")
    op.drop_index(op.f("ix_email_messages_connection_id"), table_name="email_messages")
    op.drop_table("email_messages")
    op.drop_index(op.f("ix_email_connections_user_id"), table_name="email_connections")
    op.drop_table("email_connections")
    op.drop_column("job_feed_suggestions", "relevance_score")
    op.drop_column("job_feed_sources", "next_scheduled_at")
    op.drop_column("job_feed_sources", "poll_interval_seconds")
