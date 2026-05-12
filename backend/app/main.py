from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from prometheus_client import make_asgi_app
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from slowapi.middleware import SlowAPIMiddleware
from sqlalchemy.exc import ProgrammingError

from app.api.v1.router import api_router
from app.config import settings
from app.db.redis_client import close_redis
from app.middleware.correlation import CorrelationIdMiddleware
from app.middleware.request_logging import RequestLoggingMiddleware
from app.observability.logging_setup import setup_logging
from app.observability.limiter import limiter
from app.observability.sentry import init_sentry
from app.workers.arq_pool import close_arq_pool

setup_logging()
init_sentry()


@asynccontextmanager
async def lifespan(_app: FastAPI):
    settings.upload_root.mkdir(parents=True, exist_ok=True)
    yield
    await close_arq_pool()
    await close_redis()


app = FastAPI(title="ApplyFirst API", lifespan=lifespan)
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)
app.add_middleware(SlowAPIMiddleware)
app.add_middleware(CorrelationIdMiddleware)
app.add_middleware(RequestLoggingMiddleware)

if settings.expose_prometheus_metrics:
    app.mount("/metrics", make_asgi_app())


@app.exception_handler(ProgrammingError)
async def _programming_error_handler(_request, exc: ProgrammingError):
    msg = str(exc.orig if hasattr(exc, "orig") else exc)
    if "does not exist" in msg or "UndefinedTableError" in msg:
        return JSONResponse(
            status_code=503,
            content={
                "detail": (
                    "Database schema is missing tables (run migrations). "
                    "From the repo: cd backend && python -m uv run alembic upgrade head"
                ),
            },
        )
    return JSONResponse(status_code=500, content={"detail": "Database query failed"})

app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.frontend_origin],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(api_router, prefix="/api/v1")


@app.get("/health")
async def health_root():
    return {"status": "ok"}
