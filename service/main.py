"""
The FastAPI application: lifespan, middleware, routers.

STARTUP ORDER IS LOAD-BEARING, so it is explicit here rather than implied by
import side effects:

  1. settings      - validated first, so a bad config fails before 2.4 GB of
                     models are loaded
  2. logging       - so everything after it is captured in the chosen format
  3. database      - schema created; a failure here is logged, not fatal
  4. pipeline      - index loaded AND both models warmed
  5. state         - executor, cache, corpus view
  6. retention job - started last, so it cannot interfere with startup

Only after all six does the app accept traffic, which is what makes `/readyz`
mean something.
"""

from __future__ import annotations

import asyncio
import contextlib
import time
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import ORJSONResponse

from . import __version__
from .api.v1 import admin as admin_router
from .api.v1 import corpus as corpus_router
from .api.v1 import explain as explain_router
from .api.v1 import health as health_router
from .api.v1 import query as query_router
from .core.config import get_settings
from .core.errors import install_error_handlers
from .core.logging import configure_logging, get_logger, new_request_id, set_request_context
from .core.metrics import request_duration, requests_total
from .db.session import dispose, init_engine
from .repositories import logs as log_repo
from .services.pipeline import MANAGER
from .state import attach_corpus_projection, init_state, shutdown_state

logger = get_logger(__name__)

OPENAPI_DESCRIPTION = """
HTTP API over the ClinicalRAG retrieval pipeline.

**This is an educational and research tool. It is not medical advice, and it is
not a diagnostic or treatment-planning tool.** Answers report what retrieved
documents say; they are not recommendations.

Two things about this API are unusual and deliberate:

* **Generated text is returned verbatim.** `answer_markdown` includes the tier
  headings, citation markers, refusal sentence and enforced closing
  disclaimers exactly as produced. The API never trims, reorders or
  reformats it.
* **A missing or failing language model is a MODE, not an error.** Those
  requests return 200 with `mode: "retrieval_only"` and a populated
  `generation_unavailable`, because the retrieval half of this system is the
  half with measured results.
"""


async def _retention_loop(interval_seconds: int = 3600) -> None:
    """Delete query-log rows past the retention window, hourly.

    Runs as a background task rather than a cron entry so that the retention
    promise holds wherever the container runs - a privacy guarantee that
    depends on someone remembering to install a cron job is not a guarantee.
    """
    settings = get_settings()
    while True:
        try:
            await asyncio.sleep(interval_seconds)
            deleted = await asyncio.to_thread(log_repo.purge_old_rows)
            if deleted:
                logger.info(
                    "retention_job_ran",
                    extra={
                        "deleted": deleted,
                        "retention_days": settings.log_retention_days,
                    },
                )
        except asyncio.CancelledError:
            raise
        except Exception:
            logger.warning("retention_job_failed", exc_info=True)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    settings = get_settings()
    configure_logging(settings.log_level, settings.log_format)

    logger.info(
        "starting",
        extra={
            "version": __version__,
            "environment": settings.environment,
            "max_concurrency": settings.max_concurrency,
            "cache_enabled": settings.cache_enabled,
            "log_question_text": settings.log_question_text,
        },
    )
    if not settings.auth_configured:
        logger.warning(
            "open_viewer_mode",
            extra={
                "note": "No token hashes configured: query and browse are "
                "open and admin endpoints return 403. Settings "
                "refuses this in production."
            },
        )

    try:
        init_engine(settings)
    except Exception:
        # A missing log store must not stop the service answering questions.
        logger.error("database_init_failed_continuing", exc_info=True)

    started = time.perf_counter()
    state = MANAGER.load(warm=True)
    init_state(settings, state.retriever.vector_index.chunks, Path(state.index_dir))

    # Prefer the Postgres corpus projection for the Corpus page, if one is
    # loaded and active for THIS index version. Falls back silently to the
    # in-memory reader, which is what every deployment without a loaded
    # projection gets - see service/state.py::attach_corpus_projection.
    attach_corpus_projection(state.index_version)
    logger.info(
        "ready",
        extra={
            "startup_seconds": round(time.perf_counter() - started, 2),
            "index_version": state.index_version,
            "documents": state.documents,
            "chunks": state.chunks,
            "mode": state.mode,
        },
    )

    task: asyncio.Task[None] | None = None
    if settings.retention_job_enabled:
        task = asyncio.create_task(_retention_loop())

    try:
        yield
    finally:
        if task is not None:
            task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                # Expected: we just cancelled it. Awaiting is what collects
                # the task so the loop does not warn about it on shutdown.
                await task
        shutdown_state()
        dispose()
        logger.info("stopped")


def create_app() -> FastAPI:
    settings = get_settings()

    app = FastAPI(
        title="ClinicalRAG Console API",
        version=__version__,
        description=OPENAPI_DESCRIPTION,
        lifespan=lifespan,
        default_response_class=ORJSONResponse,
        docs_url="/docs" if settings.docs_enabled else None,
        redoc_url=None,
        openapi_url="/openapi.json" if settings.docs_enabled else None,
    )

    # Strict allowlist. `allow_origins=["*"]` with credentials is rejected by
    # browsers and unsafe regardless; Settings refuses a wildcard.
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["GET", "POST", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type"],
        expose_headers=["X-Request-ID", "X-Index-Version", "X-Cache", "Retry-After"],
        max_age=600,
    )

    @app.middleware("http")
    async def request_context(
        request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        """Assign the request id, time the request, set security headers.

        The request id is generated here and nowhere else, so every log line,
        every response body and the `X-Request-ID` header carry the same
        value - which is what makes "quote the request id" a usable support
        instruction.
        """
        request_id = request.headers.get("x-request-id") or new_request_id()
        route = request.url.path
        set_request_context(request_id, route)

        started = time.perf_counter()
        response = await call_next(request)
        elapsed = time.perf_counter() - started

        # The route TEMPLATE, not the concrete path: labelling metrics with
        # `/documents/clinical_reference/label_abemaciclib_...` would create
        # one time series per document and blow up the metric cardinality.
        template = route
        matched = request.scope.get("route")
        if matched is not None and getattr(matched, "path", None):
            template = matched.path

        requests_total.labels(
            method=request.method, endpoint=template, status=str(response.status_code)
        ).inc()
        request_duration.labels(method=request.method, endpoint=template).observe(elapsed)

        response.headers["X-Request-ID"] = request_id
        if MANAGER.loaded:
            response.headers["X-Index-Version"] = MANAGER.state.index_version

        # Security headers. The API serves JSON to a separate origin, so the
        # CSP is restrictive: nothing should ever be loaded from an API
        # response, and `frame-ancestors 'none'` stops it being framed.
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["Content-Security-Policy"] = (
            "default-src 'none'; frame-ancestors 'none'; base-uri 'none'"
        )
        response.headers["Cross-Origin-Resource-Policy"] = "same-site"
        if settings.environment == "production":
            response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"

        logger.info(
            "request",
            extra={
                "method": request.method,
                "endpoint": template,
                "status": response.status_code,
                "duration_ms": round(elapsed * 1000, 2),
                "cache": response.headers.get("X-Cache"),
            },
        )
        return response

    install_error_handlers(app)

    app.include_router(query_router.router, prefix=settings.api_prefix)
    app.include_router(corpus_router.router, prefix=settings.api_prefix)
    app.include_router(explain_router.router, prefix=settings.api_prefix)
    app.include_router(admin_router.router, prefix=settings.api_prefix)
    # Unversioned and outside the executor - see api/v1/health.py.
    app.include_router(health_router.router)

    return app


app = create_app()
