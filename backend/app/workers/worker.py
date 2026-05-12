"""ARQ worker process entry (run: `arq app.workers.worker.WorkerSettings`)."""

from __future__ import annotations

from arq.connections import RedisSettings
from arq.cron import cron

from app.config import settings
from app.workers.tasks import discovery_poll_batch, email_poll_batch, run_assisted_apply


def _minute_set(spec: str) -> set[int]:
    out: set[int] = set()
    for part in spec.split(","):
        p = part.strip()
        if p.isdigit():
            v = int(p)
            if 0 <= v <= 59:
                out.add(v)
    return out if out else {0}


class WorkerSettings:
    redis_settings = RedisSettings.from_dsn(settings.redis_url)
    functions = [run_assisted_apply]
    cron_jobs = [
        cron(discovery_poll_batch, minute=_minute_set(settings.worker_discovery_cron_minutes)),
        cron(email_poll_batch, minute=_minute_set(settings.worker_email_poll_cron_minutes)),
    ]
