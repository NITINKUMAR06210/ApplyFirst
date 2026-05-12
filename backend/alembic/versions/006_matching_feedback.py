"""Add matching feedback table for score quality loop.

Revision ID: 006_match_feedback
Revises: 005_prod
Create Date: 2026-05-11
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "006_match_feedback"
down_revision: str | None = "005_prod"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "matching_feedback",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("job_posting_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("verdict", sa.String(length=16), nullable=False),
        sa.Column("overall_score", sa.Float(), nullable=False),
        sa.Column("job_title", sa.String(length=300), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["job_posting_id"], ["job_postings.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_matching_feedback_job_posting_id"), "matching_feedback", ["job_posting_id"], unique=False)
    op.create_index(op.f("ix_matching_feedback_user_id"), "matching_feedback", ["user_id"], unique=False)


def downgrade() -> None:
    op.drop_index(op.f("ix_matching_feedback_user_id"), table_name="matching_feedback")
    op.drop_index(op.f("ix_matching_feedback_job_posting_id"), table_name="matching_feedback")
    op.drop_table("matching_feedback")
