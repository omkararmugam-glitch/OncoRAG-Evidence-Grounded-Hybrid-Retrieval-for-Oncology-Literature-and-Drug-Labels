"""
Corpus browsing, statistics, evaluation results and admin contracts.

Invariant 5 shapes all of this: the corpus is 4,167 documents and 85,000
chunks, so nothing here returns a full-corpus payload. Every collection is
server-paginated with a hard cap, filters are applied server-side, and the
per-document chunk list is itself paginated because a single FDA label can
run to 60 chunks.
"""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import ConfigDict, Field

from .common import ApiModel

# Hard server-side cap. A client asking for more gets 422, not 85,000 rows.
MAX_PAGE_SIZE = 100
DEFAULT_PAGE_SIZE = 25


class DocumentSummary(ApiModel):
    """One row in the corpus table."""

    document_id: str
    title: str
    source_tier: str
    cancer_type: str | None = Field(
        default=None,
        description=(
            "Registry key from src/corpus_sources.py, or null when no fetch "
            "manifest covers this document. This is a DOCUMENT-level label: a "
            "summary spanning several diseases carries one, so a chunk inside "
            "it may be about a different cancer than the label says."
        ),
    )
    source: str | None = Field(
        default=None, description="Which fetcher produced it, e.g. dailymed."
    )
    license: str | None = None
    source_url: str | None = None
    word_count: int | None = None
    chunk_count: int | None = None
    fetched_at: datetime | None = None


class DocumentDetail(DocumentSummary):
    """A document plus its chunk list (paginated separately)."""

    sections: list[str] = Field(
        default_factory=list, description="Distinct heading paths, in order."
    )
    content_hash: str | None = None
    path: str | None = Field(default=None, description="Repo-relative path, for provenance only.")


class ChunkDetail(ApiModel):
    """GET /chunks/{id}."""

    chunk_id: str
    document_id: str
    document_title: str
    section: str
    section_role: str
    source_tier: str
    source_url: str | None = None
    token_count: int | None = None
    text: str
    indexed_text: str | None = Field(
        default=None,
        description=(
            "The contextually-prefixed text that was actually embedded and "
            "BM25-tokenized (title + section + body). Exposed because it "
            "explains retrievals the bare body does not."
        ),
    )
    position_in_document: int | None = None


class DocumentFilters(ApiModel):
    """Query parameters for GET /documents. All optional, all server-side."""

    model_config = ConfigDict(extra="forbid")

    tier: str | None = None
    cancer_type: str | None = None
    source: str | None = None
    license: str | None = None
    search: str | None = Field(
        default=None,
        max_length=200,
        description="Case-insensitive substring match on the document title.",
    )
    page: int = Field(default=1, ge=1)
    page_size: int = Field(default=DEFAULT_PAGE_SIZE, ge=1, le=MAX_PAGE_SIZE)
    sort: Literal["title", "chunks", "words", "tier"] = "title"
    order: Literal["asc", "desc"] = "asc"


# --------------------------------------------------------------------------
# Corpus statistics
# --------------------------------------------------------------------------
class TierStats(ApiModel):
    tier: str
    label: str
    documents: int
    chunks: int
    words: int
    chunks_per_document: float
    share_of_documents_percent: float


class CancerTypeStats(ApiModel):
    key: str
    label: str
    documents: int
    chunks: int
    share_of_documents_percent: float


class ChunkSizeStats(ApiModel):
    """Chunk token distribution.

    `below_min_tokens` is reported because it is a measured, known defect of
    the corpus rather than a curiosity: short sections followed by a sibling
    rather than a child are not absorbed by the merge rule, so a tenth of the
    corpus sits below MIN_CHUNK_TOKENS. Hiding it in the UI would be the
    dashboard disagreeing with the scale report.
    """

    total_chunks: int
    min_tokens: int
    median_tokens: float
    p95_tokens: float
    max_tokens: int
    target_tokens: int
    min_chunk_tokens_config: int
    below_min_tokens: int
    below_min_tokens_percent: float


class IndexInfo(ApiModel):
    index_version: str
    built_at: datetime | None = None
    embedding_model: str
    cross_encoder_model: str
    dimension: int | None = None
    faiss_size_mb: float | None = None
    bm25_size_mb: float | None = None
    metadata_size_mb: float | None = None


class CorpusStatsResponse(ApiModel):
    """GET /corpus/stats."""

    documents: int
    chunks: int
    words: int
    tiers: list[TierStats]
    cancer_types: list[CancerTypeStats]
    licenses: dict[str, int]
    sources: dict[str, int]
    chunk_sizes: ChunkSizeStats | None = None
    index: IndexInfo
    largest_tier_share_percent: float
    largest_cancer_type_share_percent: float
    named_cancer_types: int
    request_id: str
    index_version: str


# --------------------------------------------------------------------------
# Evaluation results
# --------------------------------------------------------------------------
class ConfidenceInterval(ApiModel):
    """A 95% interval, with the KIND of interval named.

    The project reports two different things and labels them differently on
    purpose: a Wilson score interval for proportions (hit rate), which is
    defined at 0 and 1 where the textbook interval has zero width, and a
    normal interval on the mean for recall and precision, which are means of
    per-question fractions rather than counts of successes. Collapsing them
    into one unnamed "95% CI" would make two different claims look identical.
    """

    low: float
    high: float
    kind: Literal["wilson", "mean"] = Field(
        description="wilson for proportions, mean for averages of fractions."
    )


class MetricValue(ApiModel):
    name: str
    value: float
    interval: ConfidenceInterval | None = None
    sample_size: int = Field(
        description="n for THIS number. Always present - a metric without its "
        "sample size is not interpretable."
    )


class EvalMethodResult(ApiModel):
    method: str
    label: str
    sample_size: int
    metrics: list[MetricValue]
    p95_latency_ms: float | None = None


class EvalBreakdown(ApiModel):
    """Per-tier or per-cancer-type numbers, each with its own n."""

    dimension: Literal["tier", "cancer_type"]
    key: str
    sample_size: int
    hit_rate: float
    hit_rate_interval: ConfidenceInterval | None = None
    recall: float | None = None
    mrr: float | None = None


class EvalSetInfo(ApiModel):
    """One evaluation set, and how much weight it carries.

    `synthetic` is surfaced in the API rather than left to the UI, because the
    distinction between hand-written and LLM-generated questions is the single
    most important caveat on these numbers, and a frontend should not have to
    infer it from a set name.
    """

    name: str
    sample_size: int
    synthetic: bool = Field(description="True when the questions were LLM-generated from chunks.")
    note: str = Field(description="What the set measures and what it cannot.")


class RefusalRates(ApiModel):
    """Gate-only and end-to-end refusal, never merged.

    These are measurements of different layers - the deterministic gate
    refusing before any model call, and the answer containing the
    insufficient-context sentence from either the gate or the prompt. The
    project's earlier write-ups conflated them, so the API keeps them as two
    named fields and the UI shows two labelled numbers.
    """

    gate_only: float | None = None
    gate_only_sample_size: int | None = None
    end_to_end: float | None = None
    end_to_end_sample_size: int | None = None
    false_block_rate: float | None = Field(
        default=None,
        description="Share of ANSWERABLE questions the gate would refuse.",
    )


class RegressionRow(ApiModel):
    """One question's before/after across the corpus scale-up."""

    question: str
    expected_document: str | list[str]
    rank_before: int | None = None
    rank_after: int | None = None
    score_before: float | None = None
    score_after: float | None = None
    new_documents_outranking: int | None = None
    verdict: str
    failure_stage: str | None = None


class EvalRunSummary(ApiModel):
    """One recorded evaluation run.

    `measured_index_version` IS NOT `index_version`. Every response in this
    API carries `index_version`, meaning the index the service is serving
    right now. For an evaluation run that is the wrong thing to report: a run
    from last week was measured on whatever corpus existed then, and stamping
    it with the current one would claim a result for an index it never saw.

    Both fields previously shared the name `index_version` - the summary
    declaring the run's own and the detail subclass redeclaring it as the live
    one - and the handler passed both, which raised
    `TypeError: got multiple values for keyword argument 'index_version'` and
    surfaced as a 500 on `GET /api/v1/eval/runs/{run_id}`. One name, two
    meanings, and the collision was the symptom.

    `measured_index_version` is null for every run recorded before the field
    existed, which is most of them. Null means "not recorded", not "the same
    as the current one".
    """

    run_id: str
    kind: str = Field(description="metrics | regression | gate | safety | build")
    generated_at: datetime | None = None
    corpus_documents: int | None = None
    corpus_chunks: int | None = None
    measured_index_version: str | None = Field(
        default=None,
        description=(
            "The index version this run was measured on, if the result file "
            "recorded one. Null means not recorded - never 'the current one'."
        ),
    )
    git_commit: str | None = None
    headline: str | None = Field(default=None, description="One-line summary for the runs list.")


class EvalRunDetail(EvalRunSummary):
    """A run plus everything needed to interpret it.

    `config_snapshot` and `corpus_hash` are required by the brief for a
    reason: a metric without the configuration and corpus that produced it is
    not reproducible, and this project has already had to correct numbers that
    had drifted from the config they were measured under.
    """

    config_snapshot: dict[str, object] = Field(default_factory=dict)
    corpus_hash: str | None = None
    sets: list[EvalSetInfo] = Field(default_factory=list)
    methods: list[EvalMethodResult] = Field(default_factory=list)
    breakdowns: list[EvalBreakdown] = Field(default_factory=list)
    refusal_rates: RefusalRates | None = None
    regression: list[RegressionRow] = Field(default_factory=list)
    notes: list[str] = Field(default_factory=list)
    raw: dict[str, object] | None = Field(
        default=None,
        description=(
            "The underlying result file, for fields this contract does not "
            "model yet. Present so the UI can show a value rather than "
            "inventing a default."
        ),
    )
    request_id: str
    index_version: str


# --------------------------------------------------------------------------
# Admin
# --------------------------------------------------------------------------
class QueryLogRow(ApiModel):
    """A redacted query-log row.

    `question_text` is null unless LOG_QUESTION_TEXT is enabled, and redacted
    when present. The default stores only `question_hash`, which supports
    frequency analysis without holding what was asked.
    """

    id: int
    created_at: datetime
    request_id: str
    question_hash: str
    question_text: str | None = None
    question_length: int
    mode: str
    refused_by: str
    gate_score: float | None = None
    sections_included: list[str] = Field(default_factory=list)
    citation_count: int
    invalid_citation_count: int
    disclaimers_added_count: int
    cache_hit: bool
    total_ms: float
    model: str | None = None
    index_version: str | None = None


class QueryAggregate(ApiModel):
    question_hash: str
    question_text: str | None = None
    times_asked: int
    last_asked: datetime
    refusal_rate: float
    mean_total_ms: float


class AdminQueriesResponse(ApiModel):
    """GET /admin/queries."""

    total_queries: int
    window_hours: int
    text_logging_enabled: bool = Field(
        description=(
            "When false, question_text is null everywhere in this response "
            "by design - see docs/adr/0004-log-privacy.md."
        )
    )
    refusals_by_kind: dict[str, int]
    aggregates: list[QueryAggregate]
    recent: list[QueryLogRow]
    request_id: str
    index_version: str


class ReloadIndexRequest(ApiModel):
    model_config = ConfigDict(extra="forbid")

    index_dir: str | None = Field(
        default=None,
        description=(
            "Directory holding the new index. Defaults to the configured "
            "INDEX_DIR, which is the case where the files were replaced "
            "in place."
        ),
    )
    expected_version: str | None = Field(
        default=None,
        description=(
            "Refuse the swap unless the new index reports this version. A "
            "guard against reloading the index that is already live."
        ),
    )


class ReloadIndexResponse(ApiModel):
    """POST /admin/reload-index.

    The swap is atomic and the old index keeps serving until the new one
    passes a readiness check, so `swapped: false` with `ready: false` means
    nothing changed and traffic was never affected.
    """

    swapped: bool
    ready: bool
    previous_index_version: str
    new_index_version: str | None = None
    documents: int | None = None
    chunks: int | None = None
    readiness_check: str = Field(description="What was verified before promoting the new index.")
    detail: str | None = None
    request_id: str


class FeedbackSummaryRow(ApiModel):
    category: str
    count: int
    mean_rating: float


class AdminFeedbackResponse(ApiModel):
    total: int
    by_category: list[FeedbackSummaryRow]
    recent: list[dict[str, object]]
    request_id: str
    index_version: str
