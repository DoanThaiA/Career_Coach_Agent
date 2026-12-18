import asyncio
import time
import uuid
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles

from src.api.errors import register_exception_handlers
from src.api.routes.document import router as document_router
from src.api.routes.evaluation import router as evaluation_router
from src.api.routes.interview import router as interview_router
from src.api.schemas import HealthResponse
from src.core.config import settings
from src.core.logger import get_logger
from src.database.mongodb import MongoDB

logger = get_logger(__name__)

STATIC_DIR = Path(__file__).resolve().parents[2] / "static"
API_PREFIX = "/api/v1"


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("API starting (env=%s)", settings.ENVIRONMENT)
    try:
        await MongoDB.ensure_indexes()
    except Exception as exc:
        logger.warning("MongoDB index creation skipped: %s", exc)
    yield
    MongoDB.reset()
    logger.info("API stopped")


def _celery_status() -> str:
    try:
        from worker.celery_app import celery_app

        return "connected" if celery_app.control.inspect(timeout=1.0).ping() else "no_workers"
    except Exception:
        return "disconnected"


def create_app() -> FastAPI:
    app = FastAPI(
        title="Career Coach Agent API",
        description="CV/JD processing, CV–JD evaluation and AI mock interviews",
        version="1.0.0",
        lifespan=lifespan,
    )

    origins = settings.cors_origins
    app.add_middleware(
        CORSMiddleware,
        allow_origins=origins,
        # Browsers reject credentials with a wildcard origin.
        allow_credentials="*" not in origins,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.middleware("http")
    async def request_context(request: Request, call_next):
        request_id = request.headers.get("X-Request-ID") or uuid.uuid4().hex
        started = time.perf_counter()
        response = await call_next(request)
        elapsed_ms = (time.perf_counter() - started) * 1000
        response.headers["X-Request-ID"] = request_id
        if request.url.path.startswith("/static"):
            response.headers["Cache-Control"] = "no-cache"
        if not request.url.path.startswith(("/static", "/health")):
            logger.info(
                "%s %s -> %d (%.0f ms) [%s]",
                request.method,
                request.url.path,
                response.status_code,
                elapsed_ms,
                request_id,
            )
        return response

    register_exception_handlers(app)

    app.include_router(document_router, prefix=API_PREFIX)
    app.include_router(interview_router, prefix=API_PREFIX)
    app.include_router(evaluation_router, prefix=API_PREFIX)

    if STATIC_DIR.is_dir():
        app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

    @app.get("/", include_in_schema=False)
    async def root():
        return RedirectResponse(url="/static/index.html")

    @app.get("/interview", include_in_schema=False)
    @app.get("/interview-test", include_in_schema=False)  # legacy URL
    async def interview_page():
        return RedirectResponse(url="/static/interview.html")

    @app.get("/health", response_model=HealthResponse, tags=["Health"])
    async def health():
        celery_status, mongo_ok = await asyncio.gather(run_in_threadpool(_celery_status), MongoDB.ping())
        return HealthResponse(
            status="healthy" if mongo_ok else "degraded",
            celery_status=celery_status,
            mongo_status="connected" if mongo_ok else "disconnected",
            timestamp=datetime.now(UTC),
        )

    return app


app = create_app()
