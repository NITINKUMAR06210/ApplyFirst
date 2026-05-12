from logging.config import fileConfig

from alembic import context
from sqlalchemy import engine_from_config, pool

from app.config import settings
from app.db.base import Base
from app.models.apply_audit_log import ApplyAuditLog  # noqa: F401
from app.models.assisted_apply_run import AssistedApplyRun  # noqa: F401
from app.models.email_connection import EmailConnection  # noqa: F401
from app.models.email_message import EmailMessage  # noqa: F401
from app.models.job_application_material import JobApplicationMaterial  # noqa: F401
from app.models.job_feed_source import JobFeedSource  # noqa: F401
from app.models.job_feed_suggestion import JobFeedSuggestion  # noqa: F401
from app.models.job_match_record import JobMatchRecord  # noqa: F401
from app.models.job_posting import JobPosting  # noqa: F401
from app.models.matching_feedback import MatchingFeedback  # noqa: F401
from app.models.monitoring_event import MonitoringEvent  # noqa: F401
from app.models.worker_dead_letter import WorkerDeadLetter  # noqa: F401
from app.models.resume_upload_history import ResumeUploadHistory  # noqa: F401
from app.models.user import User  # noqa: F401
from app.models.user_llm_settings import UserLLMSettings  # noqa: F401
from app.models.user_profile import UserProfile  # noqa: F401

config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

sync_url = settings.database_url.replace("postgresql+asyncpg://", "postgresql+psycopg://")
config.set_main_option("sqlalchemy.url", sync_url)

target_metadata = Base.metadata


def run_migrations_offline() -> None:
    url = config.get_main_option("sqlalchemy.url")
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )

    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    connectable = engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )

    with connectable.connect() as connection:
        context.configure(connection=connection, target_metadata=target_metadata)

        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
