from __future__ import annotations

from fastapi import APIRouter

from app.config import settings

router = APIRouter()


@router.get("/flags")
async def get_flags():
    return {
        "feature_discovery_autopull": settings.feature_discovery_autopull,
        "feature_monitoring_providers": settings.feature_monitoring_providers,
        "feature_assisted_apply_execution": settings.feature_assisted_apply_execution,
        "auth_use_http_only_cookies": settings.auth_use_http_only_cookies,
        "discovery_min_relevance_score": settings.discovery_min_relevance_score,
        "assisted_apply_weekly_limit": settings.assisted_apply_weekly_limit,
        "assisted_apply_min_job_score": settings.assisted_apply_min_job_score,
    }


@router.get("/observability")
async def get_observability():
    return {
        "log_level": settings.log_level,
        "sentry_enabled": bool(settings.sentry_dsn),
        "metrics_enabled": settings.expose_prometheus_metrics,
    }
