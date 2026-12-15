"""
/healthz, /readyz, /metrics.

These three are mounted OUTSIDE the versioned API prefix and outside the
bounded executor, deliberately.

Outside the executor because a health check that queues behind retrieval gets
the container killed exactly when it is busiest: the pool is saturated, the
liveness probe waits, the orchestrator decides the process is dead and
restarts it, dropping the in-flight work. Liveness must be answerable while
everything else is at capacity.

Outside the version prefix because an orchestrator's probe configuration
should not have to change when the API version does.

The distinction between the two probes is the useful part:
  /healthz  the process is alive and the event loop is turning. Nothing else.
  /readyz   the index is loaded AND both transformer models are warmed, so a
            request routed here can actually be served.
A container that reported ready before warm-up would hand its first real user
a ~15 second request, and behind a load balancer would take traffic it cannot
serve yet.
"""

from __future__ import annotations

from fastapi import APIRouter, Response, status

from ... import __version__
from ...core.config import get_settings
from ...core.metrics import readiness, render
from ...schemas.common import ComponentStatus, HealthResponse, ReadinessResponse
from ...services.pipeline import MANAGER
from src.llm_provider import EXPERIMENTAL_PROVIDERS, experimental_allowed
from ...state import get_cache, uptime_seconds

router = APIRouter(tags=["operations"])


@router.get(
    "/healthz",
    response_model=HealthResponse,
    summary="Liveness - cheap, no dependencies",
    description=(
        "Answers as long as the process is running. It touches no "
        "dependency and does not go through the bounded executor, so a "
        "saturated service still answers it - a liveness probe that queues "
        "behind retrieval gets the container killed exactly when it is "
        "busiest."
    ),
)
def healthz() -> HealthResponse:
    settings = get_settings()
    return HealthResponse(
        service=settings.service_name,
        version=__version__,
        uptime_seconds=round(uptime_seconds(), 1),
    )


@router.get(
    "/readyz",
    response_model=ReadinessResponse,
    summary="Readiness - index loaded and models warmed",
    description=(
        "Ready means the index is loaded AND the bi-encoder and "
        "cross-encoder have run at least once. Reporting ready before the "
        "models are warm sends the first real request into a 30-second "
        "model load. Retrieval-only mode is ready: a missing language model "
        "is a mode, not an outage."
    ),
    responses={503: {"model": ReadinessResponse}},
)
def readyz(response: Response) -> ReadinessResponse:
    components: list[ComponentStatus] = []

    index_loaded = MANAGER.loaded
    components.append(
        ComponentStatus(
            name="index",
            ready=index_loaded,
            detail=None if index_loaded else "the index has not been loaded",
        )
    )

    models_warm = MANAGER.models_warm
    components.append(
        ComponentStatus(
            name="models",
            ready=models_warm,
            detail=(
                None if models_warm else "the bi-encoder and cross-encoder have not been warmed"
            ),
        )
    )

    # The cache and the database are reported but do NOT gate readiness: the
    # service answers questions without either, and marking an instance
    # unready because Redis is down would take a working deployment offline.
    try:
        cache = get_cache()
        components.append(
            ComponentStatus(
                name="cache",
                ready=True,
                detail="connected" if cache.available else "not configured (optional)",
            )
        )
    except Exception:
        components.append(
            ComponentStatus(name="cache", ready=True, detail="not initialised (optional)")
        )

    index_version = "unknown"
    mode = "retrieval_only"
    if index_loaded:
        state = MANAGER.state
        index_version = state.index_version
        mode = state.mode
        components.append(
            ComponentStatus(
                name="llm",
                ready=True,
                detail=(
                    f"{state.provider_name}/{state.model_name}"
                    if state.llm_available
                    else "no provider available - serving retrieval-only, which is a supported mode"
                ),
            )
        )

    ready = index_loaded and models_warm
    readiness.set(1 if ready else 0)
    if not ready:
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE

    return ReadinessResponse(
        ready=ready,
        index_version=index_version,
        components=components,
        experimental_providers=list(EXPERIMENTAL_PROVIDERS) if experimental_allowed() else [],
        mode=mode,  # type: ignore[arg-type]
    )


@router.get(
    "/metrics",
    summary="Prometheus metrics",
    description=(
        "Prometheus text exposition. Carries request counts and latency by "
        "endpoint, per-stage retrieval histograms, refusals by gate|llm, "
        "invalid-citation and disclaimer-added counts, LLM errors and 429s, "
        "cache hit ratio and queue depth."
    ),
    response_class=Response,
)
def metrics() -> Response:
    settings = get_settings()
    if not settings.metrics_enabled:
        return Response(status_code=status.HTTP_404_NOT_FOUND)

    # Gauges are sampled at scrape time rather than maintained on the request
    # path: an in-flight counter incremented and decremented per request is
    # one more thing to get wrong under concurrency, and the executor already
    # tracks it accurately under its own lock.
    try:
        from ...core.metrics import (
            executor_in_flight,
            executor_queue_depth,
            index_chunks,
            index_info,
        )
        from ...state import get_executor

        snapshot = get_executor().stats.snapshot()
        executor_queue_depth.set(snapshot["queued"])
        executor_in_flight.set(snapshot["in_flight"])
        if MANAGER.loaded:
            index_info.set(MANAGER.state.documents)
            index_chunks.set(MANAGER.state.chunks)
    except Exception:  # noqa: S110 - deliberate, see below
        # A metrics endpoint that 500s during an incident is worse than one
        # with a stale gauge: the scrape is how an operator sees the incident.
        # Nothing is logged because this runs on every scrape, so a persistent
        # failure here would flood the log it is competing with.
        pass

    body, content_type = render()
    return Response(content=body, media_type=content_type)
