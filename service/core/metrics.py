"""
Prometheus metrics.

The metric set is chosen to answer the questions an operator of THIS system
actually has, rather than a generic HTTP dashboard:

  - Is the LLM quota exhausted?            llm_errors_total{kind="rate_limit"}
  - Are we refusing more than usual, and   refusals_total{by="gate"|"llm"}
    is it the gate or the model?
  - Is the cross-encoder the bottleneck?   retrieval_stage_seconds{stage=...}
  - Is the cache earning its place?        cache_requests_total{result=...}
  - Are we shedding load?                  executor_rejected_total{reason=...}
  - Did the model cite something that      citations_invalid_total
    was not in front of it?
  - How often does the code have to add    disclaimers_added_total
    a disclaimer the model omitted?

The last two are unusual as metrics and are here on purpose: both are
correctness properties that this project measures rather than assumes, and
both should be zero. A dashboard where they are visibly zero is evidence; a
dashboard that omits them makes their being non-zero invisible.

Histogram buckets are set from the measured latency profile (retrieval p50
0.66 s, p95 0.97 s; cross-encoder ~66% of that), not from the library
defaults, which bucket everything above 10 s together and would put every
real request in one or two buckets.
"""

from __future__ import annotations

from prometheus_client import (
    CollectorRegistry,
    Counter,
    Gauge,
    Histogram,
    generate_latest,
)

REGISTRY = CollectorRegistry()

# Request-level buckets span a cache hit (~1 ms) to a slow generated answer
# (~30 s on a cold free-tier LLM).
_REQUEST_BUCKETS = (
    0.005,
    0.025,
    0.1,
    0.25,
    0.5,
    1.0,
    2.0,
    5.0,
    10.0,
    20.0,
    30.0,
    60.0,
)
# Stage buckets are tighter: the whole retrieval is under a second, so the
# interesting resolution is in the tens of milliseconds.
_STAGE_BUCKETS = (
    0.001,
    0.005,
    0.01,
    0.025,
    0.05,
    0.1,
    0.25,
    0.5,
    0.75,
    1.0,
    2.0,
    5.0,
)

requests_total = Counter(
    "console_requests_total",
    "HTTP requests by endpoint and status.",
    ["method", "endpoint", "status"],
    registry=REGISTRY,
)

request_duration = Histogram(
    "console_request_duration_seconds",
    "End-to-end request latency by endpoint.",
    ["method", "endpoint"],
    buckets=_REQUEST_BUCKETS,
    registry=REGISTRY,
)

retrieval_stage_duration = Histogram(
    "console_retrieval_stage_seconds",
    "Per-stage retrieval latency. Stages: dense, bm25, rrf, rerank, retrieval_total, generation.",
    ["stage"],
    buckets=_STAGE_BUCKETS,
    registry=REGISTRY,
)

refusals_total = Counter(
    "console_refusals_total",
    'Refusals by layer. "gate" is the deterministic relevance gate refusing '
    'before any model call; "llm" is the grounding prompt refusing. These are '
    "different layers and are never summed into one number.",
    ["by"],
    registry=REGISTRY,
)

citations_invalid_total = Counter(
    "console_citations_invalid_total",
    "Citations referring to a block that was not in the prompt. Should be 0.",
    registry=REGISTRY,
)

citations_verified_total = Counter(
    "console_citations_verified_total",
    "Citations that matched a real context block.",
    registry=REGISTRY,
)

disclaimers_added_total = Counter(
    "console_disclaimers_added_total",
    "Required closing lines the model omitted and the pipeline appended. "
    "Tracked because it measures prompt compliance - the code guarantee hides "
    "the failure, so the count is the only remaining evidence.",
    registry=REGISTRY,
)

llm_errors_total = Counter(
    "console_llm_errors_total",
    "LLM failures by kind: rate_limit, provider_error, timeout, not_configured.",
    ["kind"],
    registry=REGISTRY,
)

llm_calls_total = Counter(
    "console_llm_calls_total",
    "LLM calls attempted, by outcome.",
    ["outcome"],
    registry=REGISTRY,
)

cache_requests_total = Counter(
    "console_cache_requests_total",
    "Cache lookups by result: hit, miss, bypass, disabled, error.",
    ["result"],
    registry=REGISTRY,
)

executor_rejected_total = Counter(
    "console_executor_rejected_total",
    "Requests shed before starting, by reason: queue_full, timeout.",
    ["reason"],
    registry=REGISTRY,
)

executor_queue_depth = Gauge(
    "console_executor_queue_depth",
    "Requests waiting for a worker thread.",
    registry=REGISTRY,
)

executor_in_flight = Gauge(
    "console_executor_in_flight",
    "Pipeline calls currently running.",
    registry=REGISTRY,
)

index_info = Gauge(
    "console_index_documents",
    "Documents in the loaded index. 0 means no index is loaded.",
    registry=REGISTRY,
)

index_chunks = Gauge(
    "console_index_chunks",
    "Chunks in the loaded index.",
    registry=REGISTRY,
)

readiness = Gauge(
    "console_ready",
    "1 when the index and both models are loaded and the service can answer.",
    registry=REGISTRY,
)

retention_deleted_total = Counter(
    "console_retention_deleted_rows_total",
    "Query-log rows deleted by the retention job.",
    registry=REGISTRY,
)


def record_answer_metrics(
    *,
    refused_by: str,
    invalid_citations: int,
    verified_citations: int,
    disclaimers_added: int,
    timings_ms: dict[str, float],
) -> None:
    """Fold one answer's outcome into the metric set.

    Called once per `/query`, after the response is built, so a metric can
    never be recorded for a response that was not returned.
    """
    refusals_total.labels(by=refused_by).inc()
    if invalid_citations:
        citations_invalid_total.inc(invalid_citations)
    if verified_citations:
        citations_verified_total.inc(verified_citations)
    if disclaimers_added:
        disclaimers_added_total.inc(disclaimers_added)

    for stage, milliseconds in timings_ms.items():
        name = stage.removesuffix("_ms")
        if name in {
            "dense",
            "bm25",
            "rrf",
            "rerank",
            "retrieval",
            "generation",
            "decomposition",
        }:
            retrieval_stage_duration.labels(stage=name).observe(milliseconds / 1000.0)


llm_tokens_total = Counter(
    "console_llm_tokens_total",
    "Tokens reported by the provider, by direction (input, output). Cache hits are not counted again.",
    ["provider", "model", "direction"],
    registry=REGISTRY,
)

llm_cost_usd_total = Counter(
    "console_llm_cost_usd_total",
    "Estimated model cost from the configured price table (0 for free tier and local).",
    ["provider", "model"],
    registry=REGISTRY,
)

llm_cache_total = Counter(
    "console_llm_cache_total", "Model calls by model-cache result: hit, miss, off.", ["provider", "result"], registry=REGISTRY
)

llm_retries_total = Counter("console_llm_retries_total", "Retries after 429/503.", ["provider"], registry=REGISTRY)

llm_provider_failed_total = Counter(
    "console_llm_provider_failed_total", "Calls lost to the provider.", ["provider"], registry=REGISTRY
)

llm_call_seconds = Histogram(
    "console_llm_call_seconds",
    "Duration of one real model call, retries included.",
    ["provider"],
    buckets=(0.5, 1.0, 2.0, 5.0, 10.0, 20.0, 30.0, 60.0, 120.0, 300.0, 900.0),
    registry=REGISTRY,
)


def record_usage_metrics(records: list[dict]) -> None:
    for r in records:
        llm_cache_total.labels(provider=r["provider"], result=r["cache"]).inc()
        if r["cache"] == "hit":
            continue
        for direction in ("input", "output"):
            if r[f"{direction}_tokens"]:
                llm_tokens_total.labels(provider=r["provider"], model=r["model"], direction=direction).inc(
                    r[f"{direction}_tokens"])
        llm_cost_usd_total.labels(provider=r["provider"], model=r["model"]).inc(r["cost_usd"])
        llm_retries_total.labels(provider=r["provider"]).inc(r["retries"])
        if r["provider_failed"]:
            llm_provider_failed_total.labels(provider=r["provider"]).inc()
        llm_call_seconds.labels(provider=r["provider"]).observe(r["seconds"])


def render() -> tuple[bytes, str]:
    """The /metrics body and its content type."""
    return generate_latest(REGISTRY), "text/plain; version=0.0.4; charset=utf-8"
