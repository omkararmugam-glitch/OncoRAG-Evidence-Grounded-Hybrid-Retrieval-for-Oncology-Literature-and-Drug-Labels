"""
POST /query and POST /retrieve.

The two endpoints differ in cost by about three orders of magnitude, and the
contract reflects that rather than hiding it:

  /query     runs the pipeline and, if a model is available, generates prose.
             Rate limited tightly, cached, logged, and the only endpoint that
             can be affected by LLM quota.
  /retrieve  never touches a provider. Cheap, uncached, loosely limited, and
             the endpoint the Compare page hammers freely.

Both run inside the bounded executor, because both are CPU-bound and neither
is awaitable. See docs/adr/0006-concurrency-model.md.
"""

from __future__ import annotations

import time
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Query, Request, Response

from rag import orchestrator
from src import llm_gateway
from src.llm_provider import EXPERIMENTAL_PROVIDERS, experimental_allowed, provider_by_name

from ...core.config import Settings, get_settings
from ...core.errors import ForbiddenError, error_responses
from ...core.logging import get_logger, get_request_id
from ...core.metrics import llm_calls_total, llm_errors_total, record_answer_metrics, record_usage_metrics
from ...core.security import Principal, get_rate_limiter, require_viewer
from ...repositories import logs as log_repo
from ...schemas.query import (
    FeedbackRequest,
    FeedbackResponse,
    QueryRequest,
    QueryResponse,
    RetrieveRequest,
    RetrieveResponse,
    Usage,
    UsageResponse,
)
from ...services import answer as answer_service
from ...services import retrieval as retrieval_service
from ...services.pipeline import MANAGER
from ...state import get_cache, get_executor

logger = get_logger(__name__)
router = APIRouter(tags=["query"])


@router.post(
    "/query",
    response_model=QueryResponse,
    responses=error_responses(401, 403, 422, 429, 503, 500),
    summary="Answer a question with the full pipeline",
    description=(
        "Runs retrieval and, when a language model is available, generates a "
        "grounded answer. The answer text is returned VERBATIM - tier "
        "headings, citation markers, refusal sentence and enforced closing "
        "lines included.\n\n"
        "When no model is configured or the model fails, this returns **200** "
        "with `mode: retrieval_only` and a populated `generation_unavailable`, "
        "never an error: the retrieval half of the system is the half with "
        "measured results."
    ),
)
def post_query(
    payload: QueryRequest,
    request: Request,
    response: Response,
    settings: Annotated[Settings, Depends(get_settings)],
    principal: Annotated[Principal, Depends(require_viewer)],
) -> QueryResponse:
    get_rate_limiter().check(request, "query", settings.rate_limit_query_per_minute)

    state = MANAGER.state
    cache = get_cache()
    request_id = get_request_id()

    # A request may name its provider; everything downstream of the model is the same pipeline.
    other, model_name = None, state.model_name
    if payload.provider in EXPERIMENTAL_PROVIDERS and not experimental_allowed():
        raise ForbiddenError(f"Provider {payload.provider!r} is experimental and not recommended; the server does not allow it.")
    if payload.provider and payload.provider != state.provider_name:
        other = provider_by_name(payload.provider, state.pipeline.config)
        model_name = f"{other.name}/{other.model}"

    key = cache.build_key(
        question=payload.question,
        # An answer made with the correction loop is a different answer: it must not be served to, or
        # from, a request that did not ask for it.
        config_hash=(state.config_hash + ("+self_correct" if payload.self_correct else "")
                     + ("" if payload.mode == "classic" else f"+mode:{payload.mode}")),
        prompt_hash=state.prompt_hash,
        model=model_name,
        index_version=state.index_version,
    )
    started = time.perf_counter()
    lookup = cache.get(key, bypass=payload.bypass_cache)
    response.headers["X-Cache"] = lookup.header_value

    if lookup.hit and lookup.value is not None:
        cached_response = QueryResponse.model_validate(lookup.value)
        # The request id is this request's, not the one that produced the
        # cached answer - a client correlating logs needs the id of the call
        # it actually made. `generated_at` stays as it was, so the UI can show
        # that the answer is not fresh.
        no_calls = llm_gateway.summarise([])
        cached_response = cached_response.model_copy(
            update={"request_id": request_id, "cached": True,
                    "usage": Usage(**{**no_calls, "cache": "answer_cache"})}
        )
        _record_usage(cached_response, rag_mode=payload.mode, latency_ms=(time.perf_counter() - started) * 1000)
        log_repo.record_query(cached_response, question=payload.question, cached=True)
        return cached_response

    executor = get_executor()
    stage_timings: dict[str, float] = {}

    mode_trace: dict[str, Any] = {}
    usage: list[dict] = []

    def run() -> Any:
        # Collected inside the worker thread: the context does not cross into the executor.
        with llm_gateway.collect(use_cache=not payload.bypass_cache) as records, \
                orchestrator.with_provider(state.pipeline, other) as pipeline:
            try:
                if payload.mode != "classic":
                    answer, trace = orchestrator.run(pipeline, payload.question, payload.mode)
                    mode_trace.update(trace)
                    return answer
                return pipeline.answer(payload.question, self_correct=True if payload.self_correct else None)
            finally:
                usage.extend(records)

    rag_answer = executor.run(run)

    if rag_answer.generated:
        llm_calls_total.labels(outcome="success").inc()
    elif rag_answer.error == "relevance_gate":
        # Not an LLM call at all: the gate refused before one was made.
        pass
    else:
        llm_calls_total.labels(outcome="failed").inc()
        detail = (rag_answer.error or "").lower()
        if "429" in detail or "quota" in detail or "rate" in detail:
            llm_errors_total.labels(kind="rate_limit").inc()
        elif "timeout" in detail:
            llm_errors_total.labels(kind="timeout").inc()
        elif "no provider" in detail or "not available" in detail:
            llm_errors_total.labels(kind="not_configured").inc()
        else:
            llm_errors_total.labels(kind="provider_error").inc()

    built = answer_service.build_query_response(
        rag_answer,
        state=state,
        request_id=request_id,
        cached=False,
        extra_timings=stage_timings,
    )

    if payload.self_correct:
        built = built.model_copy(update={"self_correct_requested": True})
    if payload.mode != "classic":
        built = built.model_copy(update={"rag_mode": payload.mode, "mode_trace": mode_trace})
    built = built.model_copy(update={"usage": Usage(**llm_gateway.summarise(usage))})
    record_usage_metrics(usage)

    record_answer_metrics(
        refused_by=built.refusal.by,
        invalid_citations=len(built.citations.invalid_numbers) if built.citations else 0,
        verified_citations=len(built.citations.verified) if built.citations else 0,
        disclaimers_added=len(built.disclaimers.added_by_code),
        timings_ms=built.timings_ms,
    )

    cacheable, why = answer_service.is_cacheable(built)
    if cacheable:
        cache.set(key, built.model_dump(mode="json"))
    else:
        logger.debug("not_cached", extra={"reason": why})

    log_repo.record_query(built, question=payload.question, cached=False)
    _record_usage(built, rag_mode=payload.mode, latency_ms=(time.perf_counter() - started) * 1000)
    return built


def _record_usage(built: QueryResponse, *, rag_mode: str, latency_ms: float) -> None:
    log_repo.record_usage(
        request_id=built.request_id, rag_mode=rag_mode, provider=built.provider, model=built.model,
        answer_cached=built.cached, usage=built.usage.model_dump(), latency_ms=latency_ms)


@router.get(
    "/usage",
    response_model=UsageResponse,
    responses=error_responses(401, 422, 429, 503, 500),
    summary="Model usage totals: calls, tokens, cost, latency, cache and provider-failure rates",
    description="Counts only, grouped by mode and by provider. No question text is stored or returned.",
)
def get_usage(
    request: Request,
    settings: Annotated[Settings, Depends(get_settings)],
    principal: Annotated[Principal, Depends(require_viewer)],
    window_hours: int = Query(default=24, ge=1, le=720),
) -> UsageResponse:
    get_rate_limiter().check(request, "read", settings.rate_limit_read_per_minute)
    return UsageResponse(**log_repo.usage_summary(window_hours=window_hours), request_id=get_request_id())


@router.post(
    "/retrieve",
    response_model=RetrieveResponse,
    responses=error_responses(401, 422, 429, 503, 500),
    summary="Retrieval only - no language model is called",
    description=(
        "Runs one retrieval method, or `all` four side by side over the same "
        "question. With `all`, `rank_movement` gives each chunk's rank under "
        "every method, which is the project's central demonstration.\n\n"
        "No language model is called on this path at all, so it is unaffected "
        "by quota and costs nothing but local CPU."
    ),
)
def post_retrieve(
    payload: RetrieveRequest,
    request: Request,
    settings: Annotated[Settings, Depends(get_settings)],
    principal: Annotated[Principal, Depends(require_viewer)],
) -> RetrieveResponse:
    get_rate_limiter().check(request, "read", settings.rate_limit_read_per_minute)
    state = MANAGER.state
    executor = get_executor()

    def run() -> RetrieveResponse:
        return retrieval_service.run_retrieval(
            retriever=state.retriever,
            question=payload.question,
            method=payload.method,
            top_k=payload.top_k,
            index_version=state.index_version,
            request_id=get_request_id(),
        )

    return executor.run(run)


@router.post(
    "/feedback",
    response_model=FeedbackResponse,
    responses=error_responses(401, 422, 429, 500),
    summary="Rate an answer",
    description=(
        "Attaches a rating to a previous answer by its `request_id`. The "
        "comment is redacted before storage and is subject to the same "
        "retention window as the query log."
    ),
)
def post_feedback(
    payload: FeedbackRequest,
    request: Request,
    settings: Annotated[Settings, Depends(get_settings)],
    principal: Annotated[Principal, Depends(require_viewer)],
) -> FeedbackResponse:
    get_rate_limiter().check(request, "read", settings.rate_limit_read_per_minute)
    feedback_id = log_repo.record_feedback(payload, index_version=MANAGER.state.index_version)
    return FeedbackResponse(
        accepted=feedback_id is not None,
        feedback_id=feedback_id or -1,
        request_id=get_request_id(),
    )
