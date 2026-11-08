"""
GET /eval/runs, /eval/runs/{id}, and the admin endpoints.

The evaluation endpoints are viewer-readable: the whole point of the
Evaluation page is that the measurements are public within the deployment,
including the unflattering ones.

The admin endpoints are not, for two different reasons:
  /admin/queries       exposes query data, which may contain health details
                       even with the privacy default on (a question hash plus
                       timing is still a trace of someone's session).
  /admin/reload-index  can swap the index out from under live traffic.
"""

from __future__ import annotations

from typing import Annotated, Any

from fastapi import APIRouter, Depends, Path, Query, Request

from ...core.config import Settings, get_settings
from ...core.errors import NotFoundError, error_responses
from ...core.logging import get_logger, get_request_id
from ...core.security import Principal, get_rate_limiter, require_admin, require_viewer
from ...repositories import evaluation as eval_repo
from ...repositories import logs as log_repo
from ...schemas.corpus import (
    AdminFeedbackResponse,
    AdminQueriesResponse,
    EvalRunDetail,
    EvalRunSummary,
    ReloadIndexRequest,
    ReloadIndexResponse,
)
from ...services.pipeline import MANAGER
from ...state import get_corpus, get_executor, rebuild_corpus

logger = get_logger(__name__)
router = APIRouter(tags=["evaluation", "admin"])


# --------------------------------------------------------------------------
# Evaluation (viewer)
# --------------------------------------------------------------------------
@router.get(
    "/eval/runs",
    response_model=list[EvalRunSummary],
    responses=error_responses(401, 429),
    summary="List evaluation runs",
    description=(
        "Evaluation runs recorded in the database, newest first. A run is "
        "a stored snapshot of a metrics script's output together with the "
        "config and index version it was measured under - without those a "
        "number cannot be compared with any other number."
    ),
)
def list_eval_runs(
    request: Request,
    settings: Annotated[Settings, Depends(get_settings)],
    principal: Annotated[Principal, Depends(require_viewer)],
) -> list[EvalRunSummary]:
    get_rate_limiter().check(request, "read", settings.rate_limit_read_per_minute)
    return [EvalRunSummary(**row) for row in eval_repo.list_runs()]


@router.get(
    "/eval/runs/{run_id}",
    response_model=EvalRunDetail,
    responses=error_responses(401, 404, 429),
    summary="One evaluation run, with its config snapshot",
    description=(
        "Metrics carry their sample size and, where the source file provides "
        "one, a 95% confidence interval labelled with its KIND - Wilson for "
        "proportions, mean for averages of per-question fractions. Fields the "
        "contract does not model are returned under `raw` so the UI can show "
        "a value rather than a default."
    ),
)
def get_eval_run(
    request: Request,
    settings: Annotated[Settings, Depends(get_settings)],
    principal: Annotated[Principal, Depends(require_viewer)],
    run_id: str = Path(...),
) -> EvalRunDetail:
    get_rate_limiter().check(request, "read", settings.rate_limit_read_per_minute)
    detail = eval_repo.get_run(run_id)
    if detail is None:
        raise NotFoundError(
            f"No evaluation run {run_id!r}. Its result file may not have been generated yet."
        )
    return EvalRunDetail(
        **detail,
        request_id=get_request_id(),
        index_version=MANAGER.state.index_version,
    )


# --------------------------------------------------------------------------
# Admin
# --------------------------------------------------------------------------
@router.get(
    "/admin/queries",
    response_model=AdminQueriesResponse,
    responses=error_responses(401, 403, 429, 503),
    summary="Query aggregates and redacted recent queries (admin)",
    description=(
        "`question_text` is null throughout unless CONSOLE_LOG_QUESTION_TEXT "
        "is enabled, and redacted when present. The default stores only a "
        "question hash - see docs/adr/0004-log-privacy.md."
    ),
)
def admin_queries(
    request: Request,
    settings: Annotated[Settings, Depends(get_settings)],
    principal: Annotated[Principal, Depends(require_admin)],
    window_hours: int = Query(default=24, ge=1, le=720),
    limit: int = Query(default=50, ge=1, le=200),
) -> AdminQueriesResponse:
    data = log_repo.query_aggregates(window_hours=window_hours, limit=limit)
    return AdminQueriesResponse(
        **data,
        request_id=get_request_id(),
        index_version=MANAGER.state.index_version,
    )


@router.get(
    "/admin/feedback",
    response_model=AdminFeedbackResponse,
    responses=error_responses(401, 403, 429, 503),
    summary="Feedback queue (admin)",
    description=(
        "Submitted feedback with per-category counts and mean ratings. "
        "Comments are always stored redacted, regardless of the question "
        "text-logging flag."
    ),
)
def admin_feedback(
    request: Request,
    settings: Annotated[Settings, Depends(get_settings)],
    principal: Annotated[Principal, Depends(require_admin)],
    limit: int = Query(default=50, ge=1, le=200),
) -> AdminFeedbackResponse:
    data = log_repo.feedback_summary(limit=limit)
    return AdminFeedbackResponse(
        **data,
        request_id=get_request_id(),
        index_version=MANAGER.state.index_version,
    )


@router.get(
    "/admin/runtime",
    responses=error_responses(401, 403),
    summary="Executor, cache and mode state (admin)",
    description=(
        "What the Operations page needs that is not a Prometheus metric: "
        "queue depth, in-flight count, rejection counts, and whether the "
        "service is in full or retrieval-only mode."
    ),
)
def admin_runtime(
    settings: Annotated[Settings, Depends(get_settings)],
    principal: Annotated[Principal, Depends(require_admin)],
) -> dict[str, Any]:
    from ...state import get_cache

    state = MANAGER.state
    executor = get_executor()
    cache = get_cache()
    return {
        "mode": state.mode,
        "provider": state.provider_name,
        "model": state.model_name,
        "llm_available": state.llm_available,
        "index_version": state.index_version,
        "index_dir": state.index_dir,
        "documents": state.documents,
        "chunks": state.chunks,
        "loaded_at": state.loaded_at,
        "executor": executor.stats.snapshot(),
        "executor_limits": {
            "max_concurrency": executor.max_workers,
            "capacity": executor.capacity,
            "queue_timeout_seconds": settings.queue_timeout_seconds,
        },
        "cache": {
            "enabled": settings.cache_enabled,
            "available": cache.available,
            "ttl_seconds": settings.cache_ttl_seconds,
        },
        "privacy": {
            "log_question_text": settings.log_question_text,
            "log_retention_days": settings.log_retention_days,
        },
        "rate_limits": {
            "enabled": settings.rate_limit_enabled,
            "query_per_minute": settings.rate_limit_query_per_minute,
            "read_per_minute": settings.rate_limit_read_per_minute,
        },
        "request_id": get_request_id(),
    }


@router.post(
    "/admin/reload-index",
    response_model=ReloadIndexResponse,
    responses=error_responses(401, 403, 422, 503),
    summary="Atomically swap in a new index (admin)",
    description=(
        "Loads the new index, verifies it answers a known-answerable "
        "question, and only then promotes it in a single assignment. If any "
        "step fails the previous index is still serving and nothing changed - "
        "so a failed reload is safe, and `swapped: false` means exactly that."
    ),
)
def admin_reload_index(
    payload: ReloadIndexRequest,
    settings: Annotated[Settings, Depends(get_settings)],
    principal: Annotated[Principal, Depends(require_admin)],
) -> ReloadIndexResponse:
    result = MANAGER.reload(
        index_dir=payload.index_dir,
        expected_version=payload.expected_version,
    )
    if result.get("swapped"):
        # The corpus browser must follow the swap, or the dashboard shows one
        # index's documents next to another index's retrievals.
        state = MANAGER.state
        from pathlib import Path

        rebuild_corpus(state.retriever.vector_index.chunks, Path(state.index_dir))
        logger.info(
            "corpus_view_rebuilt_after_swap",
            extra={"documents": get_corpus().document_count},
        )
    return ReloadIndexResponse(**result, request_id=get_request_id())
