from __future__ import annotations

import logging

from app.config import settings

logger = logging.getLogger(__name__)


def init_sentry() -> None:
    if not settings.sentry_dsn:
        return
    try:
        import sentry_sdk  # type: ignore
    except Exception:
        logger.warning("sentry_dsn_configured_but_sdk_missing")
        return

    sentry_sdk.init(dsn=settings.sentry_dsn, environment=settings.sentry_environment)
    logger.info("sentry_initialized")
