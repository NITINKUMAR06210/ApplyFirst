from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

_BACKEND_ROOT = Path(__file__).resolve().parents[1]
_REPO_ROOT = _BACKEND_ROOT.parent
_DEFAULT_UPLOAD_ROOT = _BACKEND_ROOT / "uploads"


def _env_files() -> tuple[str, ...]:
    """Prefer repo-root `.env`, then `backend/.env` for overrides (when running from `backend/`)."""
    candidates = [_REPO_ROOT / ".env", _BACKEND_ROOT / ".env"]
    return tuple(str(p) for p in candidates if p.is_file())


_cfg_kwargs: dict = {"env_file_encoding": "utf-8", "extra": "ignore"}
_env = _env_files()
if _env:
    _cfg_kwargs["env_file"] = _env


class Settings(BaseSettings):
    model_config = SettingsConfigDict(**_cfg_kwargs)

    database_url: str = "postgresql+asyncpg://postgres:open123@localhost:5432/ApplyFirst"
    secret_key: str = "change-me"
    frontend_origin: str = "http://localhost:5173"
    redis_url: str = "redis://localhost:6379/0"
    access_token_expire_minutes: int = 60 * 24
    refresh_token_expire_minutes: int = 60 * 24 * 14
    auth_cookie_name: str = "applyfirst_access_token"
    refresh_cookie_name: str = "applyfirst_refresh_token"
    auth_cookie_secure: bool = False
    auth_cookie_samesite: str = "lax"
    auth_cookie_path: str = "/"
    auth_use_http_only_cookies: bool = True
    csrf_cookie_name: str = "applyfirst_csrf_token"
    csrf_header_name: str = "x-csrf-token"
    log_level: str = "INFO"
    sentry_dsn: str | None = None
    sentry_environment: str = "dev"
    upload_root: Path = _DEFAULT_UPLOAD_ROOT
    resume_max_bytes: int = 5 * 1024 * 1024

    # Public job URL import (Stage A) — empty allowlist = any host (still respects blocklist + robots.txt).
    job_fetch_max_bytes: int = 2 * 1024 * 1024
    job_fetch_timeout_seconds: float = 15.0
    job_fetch_domain_allowlist: str = ""
    job_fetch_domain_blocklist: str = "localhost,127.0.0.1,::1"
    job_fetch_user_agent: str = "ApplyFirstBot/1.0"
    job_fetch_enforce_robots: bool = True

    # Feature flags (production rollout)
    feature_discovery_autopull: bool = True
    feature_monitoring_providers: bool = True
    feature_assisted_apply_execution: bool = True

    # Workers (arq + Redis)
    worker_enabled: bool = True
    worker_discovery_cron_minutes: str = "0,2,4,6,8,10,12,14,16,18,20,22,24,26,28,30,32,34,36,38,40,42,44,46,48,50,52,54,56,58"
    worker_email_poll_cron_minutes: str = "0,5,10,15,20,25,30,35,40,45,50,55"
    worker_max_concurrent_per_user: int = 3
    worker_default_feed_poll_interval_seconds: int = 3600
    dead_letter_max_payload_kb: int = 256

    # Discovery policy / rate limits (Redis-backed when available)
    discovery_domain_qps: float = 0.5
    discovery_user_agent: str = "ApplyFirstWorker/1.0"
    discovery_min_relevance_score: float = 0.75

    # API hardening
    rate_limit_preview_url_per_minute: int = 20
    expose_prometheus_metrics: bool = True
    assisted_apply_weekly_limit: int = 10
    assisted_apply_min_job_score: float = 0.7
    assisted_apply_domain_allowlist: str = ""


settings = Settings()
