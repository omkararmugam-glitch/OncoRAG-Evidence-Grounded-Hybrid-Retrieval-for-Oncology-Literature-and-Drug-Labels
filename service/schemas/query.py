"""
The `/query` and `/retrieve` contracts.

THE CENTRAL DESIGN CONSTRAINT (invariant 2): the API never rewrites, trims,
reorders or hides generated text. That has a concrete consequence for these
schemas, and it is worth stating because it looks like a missing feature:

  `answer_markdown` is the model's output VERBATIM, including the tier
  headings, the citation markers, the refusal sentence when it refuses, and
  the closing disclaimer lines. It is not split into a list of sections, and
  the sections that ARE reported (`sections_included`) are metadata about
  which tiers earned a heading - not a decomposition of the text for the UI to
  reassemble.

Splitting the answer server-side would mean parsing the model's markdown and
re-emitting it, which is exactly the opportunity to lose a disclaimer or
reorder a section. So the text crosses the wire once, intact, and the frontend
renders it as markdown.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import ConfigDict, Field, field_validator, model_validator

from src.answer_status import unverified_reason

from .common import ApiModel

RetrievalMethod = Literal["bm25", "vector", "hybrid", "hybrid_rerank"]
RetrievalMethodRequest = Literal["bm25", "vector", "hybrid", "hybrid_rerank", "all"]

# A question longer than this is rejected before any model runs. The cap is
# generous for a real question (the longest multi-factor question in the
# evaluation set is ~40 words) and small enough that a pasted document cannot
# be used to spend a cross-encoder pass per candidate.
MAX_QUESTION_CHARS = 2000


class QuestionRequest(ApiModel):
    """A question, validated before it reaches any model."""

    model_config = ConfigDict(extra="forbid")

    question: str = Field(
        min_length=3,
        max_length=MAX_QUESTION_CHARS,
        description="The question to answer. Plain text.",
        examples=["What are the symptoms of breast cancer?"],
    )

    @field_validator("question")
    @classmethod
    def strip_control_characters(cls, value: str) -> str:
        """Remove control characters and collapse whitespace.

        Control characters in a question reach the prompt, the logs and the
        cache key. Stripping them here means every downstream component sees
        the same normalized text, and a question cannot smuggle an ANSI escape
        into a terminal reading the logs.

        Tabs and newlines become spaces rather than being deleted, so words
        either side of them do not fuse.
        """
        cleaned = "".join(
            " " if character in "\t\n\r\v\f" else character
            for character in value
            if character.isprintable() or character in "\t\n\r\v\f"
        )
        collapsed = " ".join(cleaned.split())
        if len(collapsed) < 3:
            raise ValueError("question is empty after removing control characters")
        return collapsed


class QueryRequest(QuestionRequest):
    """POST /query."""

    bypass_cache: bool = Field(
        default=False,
        description=(
            "Skip the cache for this request. The response is still cached "
            "afterwards if it is a successful full answer."
        ),
    )
    provider: Literal["gemini", "ollama"] | None = Field(
        default=None,
        description=("Which model answers. Omit for the server's configured provider. Never falls back to another. "
                     "`ollama` (a local model) is NOT RECOMMENDED and refused with 403 unless the server sets "
                     "ALLOW_EXPERIMENTAL=1: see evaluation/results/PROVIDER_COMPARISON.md."),
    )
    self_correct: bool = Field(
        default=False,
        description=(
            "EXPERIMENTAL. Run the bounded correction loop on this answer (at most 2 rounds, 1 targeted "
            "re-retrieval) instead of withholding it whole. Off by default. It does not change retrieval, the "
            "gate or the prompts. The result is cached separately from an ordinary answer."
        ),
    )
    mode: Literal["classic", "adaptive", "corrective", "full", "agentic"] = Field(
        default="classic",
        description=(
            "`classic` is the shipped pipeline. The others are EXPERIMENTAL opt-in modes (rag/orchestrator); "
            "see evaluation/results/ADVANCED_MODES_REPORT.md for what was measured."
        ),
    )

    @model_validator(mode="after")
    def _one_experiment_at_a_time(self) -> "QueryRequest":
        if self.self_correct and self.mode != "classic":
            raise ValueError("self_correct applies to classic mode only; `full` already includes the correction loop")
        return self


class RetrieveRequest(QuestionRequest):
    """POST /retrieve - retrieval only, never an LLM call."""

    method: RetrievalMethodRequest = Field(
        default="hybrid_rerank",
        description=(
            "Which retrieval method to run. `all` runs all four over the same "
            "question and returns each ranked list plus every chunk's rank in "
            "each, which is what the Compare page is for."
        ),
    )
    top_k: int | None = Field(
        default=None,
        ge=1,
        le=50,
        description=(
            "How many results to return per method. Defaults to the "
            "configured FINAL_TOP_K. This caps the RESPONSE SIZE only - it "
            "does not change the retrieval configuration, so the ranking a "
            "client sees is the ranking the pipeline produces."
        ),
    )


# --------------------------------------------------------------------------
# Retrieval results
# --------------------------------------------------------------------------
class ChunkRef(ApiModel):
    """Enough of a chunk to cite it and to open it in the UI."""

    chunk_id: str
    document_id: str
    title: str
    section: str
    source_tier: str
    section_role: str = Field(description='Family:role from section_patterns, or "generic".')
    source_url: str | None = None
    token_count: int | None = None
    text: str = Field(description="The chunk body, exactly as indexed.")


class StageScores(ApiModel):
    """Every score a chunk picked up on the way through the pipeline.

    All of these already existed on `RetrievedChunk`; the API assembles them
    rather than the pipeline having to grow a trace object. A `null` means the
    stage did not run or did not return this chunk - which is itself
    informative on the Compare page, where "BM25 never saw it" and "BM25
    ranked it 19th" are different facts.
    """

    vector_score: float | None = Field(default=None, description="Cosine similarity, -1..1.")
    bm25_score: float | None = Field(default=None, description="BM25 relevance.")
    rrf_score: float | None = Field(
        default=None, description="Fused score. ~0.016-0.033 in practice."
    )
    rerank_score: float | None = Field(
        default=None, description="Cross-encoder logit, roughly -11..+11."
    )
    rerank_base_score: float | None = Field(
        default=None, description="Cross-encoder logit before any section boost."
    )
    rerank_boost: float = Field(
        default=0.0, description="Section boost applied. 0.0 unless enabled."
    )


class RetrievedItem(ApiModel):
    """One retrieved chunk with its rank and provenance."""

    rank: int = Field(ge=1, description="1-based rank in this method's list.")
    chunk: ChunkRef
    score: float = Field(description="Score of the final ranking stage.")
    method: str = Field(description="Which method produced this ranking.")
    scores: StageScores
    stage_ranks: dict[str, int] = Field(
        default_factory=dict,
        description=(
            "Rank within each retriever that returned it, e.g. "
            '{"vector": 3, "bm25": 11}. A missing key means that retriever '
            "did not return this chunk at all."
        ),
    )
    retrieved_by_sub_questions: list[str] = Field(
        default_factory=list,
        description=(
            "Which decomposed sub-questions retrieved this chunk. Empty on the single-pass path."
        ),
    )


class MethodResult(ApiModel):
    """One method's ranked list."""

    method: RetrievalMethod
    label: str
    items: list[RetrievedItem]
    latency_ms: float


class RankMovement(ApiModel):
    """Where one chunk landed under each method.

    This is the Compare page's core artefact and the project's central
    demonstration: the same chunk's rank under BM25, vector, hybrid and
    hybrid+rerank, side by side. `null` means that method did not return the
    chunk in its top-k at all.
    """

    chunk: ChunkRef
    ranks: dict[str, int | None] = Field(
        description="method -> rank, or null when the method did not return it."
    )
    best_method: str | None = Field(default=None, description="Method that ranked it highest.")


class RetrieveResponse(ApiModel):
    """POST /retrieve."""

    question: str = Field(description="The question as normalized by the API.")
    methods: list[MethodResult]
    rank_movement: list[RankMovement] = Field(
        default_factory=list,
        description=(
            "Populated only when method=all. One row per chunk returned by "
            "any method, with its rank under each."
        ),
    )
    timings_ms: dict[str, float]
    index_version: str
    request_id: str
    generated_at: datetime


# --------------------------------------------------------------------------
# Full answer
# --------------------------------------------------------------------------
class CitationCheck(ApiModel):
    """Post-hoc verification of the citations the model wrote.

    `invalid_numbers` is the one that matters: a bracketed number with no
    corresponding context block means the model cited something that was not
    in front of it. The pipeline computes this; the API reports it without
    softening it, and the UI shows it as a panel rather than a footnote.
    """

    verified: list[int] = Field(
        description="Cited numbers that correspond to a real context block."
    )
    invalid_numbers: list[int] = Field(
        description="Cited numbers with no such block. Should always be empty."
    )
    uncited_block_numbers: list[int] = Field(
        description="Blocks that were in the prompt but not cited. Not a fault."
    )
    has_any_citation: bool
    is_clean: bool = Field(description="True when invalid_numbers is empty.")


class ContextBlockRef(ApiModel):
    """A numbered source block as the model saw it.

    The `number` is the `[n]` the model cites, so the UI can map a citation
    chip to the exact text that was in the prompt - not to a re-retrieved
    chunk, which might differ.
    """

    number: int
    chunk_id: str
    document_id: str
    title: str
    section: str
    source_tier: str
    source_url: str | None = None
    text: str
    score: float
    retrieved_by_sub_questions: list[str] = Field(default_factory=list)


class Refusal(ApiModel):
    """Whether, and by what, the answer was refused.

    The pipeline encodes this across two places - `error == "relevance_gate"`
    and a substring test for the insufficient-context sentence. A client
    should not have to re-derive that, and the distinction is load-bearing:

      gate - the deterministic relevance gate refused in code before any model
             call. Reproducible, and attributable to a threshold.
      llm  - the gate admitted the context and the model said the
             documentation does not support an answer. The grounding prompt
             did the work.
      none - an answer was produced.

    Reporting these as one number is the conflation the project's earlier
    write-ups were corrected for.
    """

    refused: bool
    by: Literal["gate", "llm", "none"]
    reason: str | None = Field(default=None, description="Short explanation, safe to display.")
    gate_score: float | None = Field(
        default=None,
        description="Top cross-encoder score the gate saw. null when reranking was off.",
    )
    pool_floor: float | None = Field(
        default=None, description="The threshold it was compared against."
    )


class Disclaimers(ApiModel):
    """Which closing lines were required, and which the code had to add.

    `added_by_code` is kept deliberately visible rather than quietly fixed up.
    It is the measurement of prompt compliance: if the pipeline guarantees the
    line is present but hides when it had to add it, the evidence for needing
    the guarantee is destroyed.
    """

    required: list[str] = Field(description="Closing lines the cited tiers obliged.")
    added_by_code: list[str] = Field(
        description="Required lines the model omitted and the pipeline appended."
    )
    model_complied: bool = Field(description="True when added_by_code is empty.")


class TierSection(ApiModel):
    """A tier that earned a section, and its score."""

    tier: str
    heading: str
    best_score: float | None = None


class RejectedTier(ApiModel):
    """A tier that was dropped, and the score that dropped it.

    Shown in the UI because "why is there no patient section?" is a question
    the trace should answer, and the honest answer is a number.
    """

    tier: str
    best_score: float
    threshold: float


class GenerationUnavailable(ApiModel):
    """Why there is no generated prose.

    Invariant 6: a missing or failing LLM is a MODE, not an error. The
    response is 200 with retrieval results and this object populated, and the
    UI shows a notice. It never produces an error page, because the retrieval
    half of this system works and is the half with measured results.
    """

    reason: Literal[
        "no_provider_configured",
        "rate_limited",
        "provider_error",
        "timeout",
        "disabled_by_request",
    ]
    detail: str = Field(description="Safe to display. No provider internals.")


class Decomposition(ApiModel):
    """How the question was routed."""

    method: str = Field(description='"single", "clause", or "factor".')
    is_multi_intent: bool
    is_factor_mode: bool
    sub_questions: list[str] = Field(default_factory=list)
    factors: list[str] = Field(default_factory=list)


class SubRetrieval(ApiModel):
    """One sub-question's own retrieval pass and gate outcome."""

    label: str
    query: str
    top_score: float | None = None
    kept: int
    gated_out: bool


class NoticePlacement(ApiModel):
    """One closing notice and where the DISPLAY text puts it."""

    kind: Literal["treatment", "research", "trial_records", "legal"]
    text: str = Field(description="The notice, exactly as enforced. Never edited.")
    attached_to: str | None = Field(default=None, description="Heading of the section it follows, if any.")
    placement: Literal["end_of_section", "before_sources", "omitted"]
    reason: str = ""


class Usage(ApiModel):
    """What the model cost for this request."""

    calls: int = Field(description="Model calls, including ones answered from the model cache.")
    cache: Literal["hit", "miss", "partial", "none", "answer_cache"] = Field(
        description="`answer_cache`: the whole answer was cached. `none`: no model call (refused in code, or no model)."
    )
    cache_hits: int = 0
    retries: int = 0
    provider_failed: int = Field(default=0, description="Calls lost to 429, 503, timeouts or an unreachable server.")
    input_tokens: int | None = Field(default=None, description="Null when the provider did not report it.")
    output_tokens: int | None = None
    estimated_cost_usd: float = Field(default=0.0, description="From LLM_PRICE_TABLE; 0 for free tier and local.")


class UsageGroup(ApiModel):
    name: str
    requests: int
    answer_cache_hits: int
    model_calls: int
    input_tokens: int
    output_tokens: int
    estimated_cost_usd: float
    latency_p50_ms: float
    latency_p95_ms: float
    model_cache_hit_rate: float
    provider_failed_rate: float
    retries: int


class UsageResponse(ApiModel):
    """GET /usage. Counts only; no question text."""

    window_hours: int
    total: UsageGroup
    by_mode: list[UsageGroup]
    by_provider: list[UsageGroup]
    truncated: bool
    request_id: str


class QueryResponse(ApiModel):
    """POST /query.

    `answer_markdown` is the model's output verbatim. See the module docstring:
    it is not split, trimmed or reordered, and the UI renders it as markdown.
    """

    question: str = Field(description="The question as normalized by the API.")
    verified: bool = Field(
        default=True,
        description=("False when the model's text must not be read as checked: the checks did not pass, verification was off, "
                     "or the text cites a passage that is not shown. `unverified_reason` says which. True when no model text "
                     "was returned (retrieval-only, refusal by the gate, withheld). Computed by the server; never edits the text."),
    )
    unverified_reason: str | None = Field(default=None, description="Why `verified` is false; null otherwise.")
    self_correct_requested: bool = Field(
        default=False,
        description="True when this answer was produced with the experimental correction loop switched on.",
    )
    rag_mode: str = Field(default="classic", description="The request's `mode`: which retrieval strategy produced this answer.")
    mode_trace: dict[str, Any] | None = Field(
        default=None,
        description="Null for classic. Otherwise the route, chunk grades, query rewrites, controller steps and reflection record.",
    )
    answer_markdown: str = Field(
        description=(
            "The generated answer, VERBATIM - tier headings, citation markers, "
            "refusal sentence and closing disclaimer lines included. In "
            "retrieval_only mode this is empty and `retrieved` carries the "
            "results."
        )
    )
    mode: Literal["full", "retrieval_only"]
    generation_unavailable: GenerationUnavailable | None = None

    refusal: Refusal
    disclaimers: Disclaimers
    citations: CitationCheck | None = None
    context_blocks: list[ContextBlockRef] = Field(
        description="The numbered blocks the model was shown, in prompt order."
    )
    sections_included: list[TierSection] = Field(default_factory=list)
    rejected_tiers: list[RejectedTier] = Field(default_factory=list)

    retrieved: list[RetrievedItem] = Field(
        description="The full reranked pool, which is the evidence trace."
    )
    decomposition: Decomposition | None = None
    sub_retrievals: list[SubRetrieval] = Field(default_factory=list)

    timings_ms: dict[str, float] = Field(
        description=(
            "Per-stage latency. Always includes total_ms; includes "
            "dense_ms/bm25_ms/rrf_ms/rerank_ms when the retriever recorded "
            "them, and generation_ms when the model ran."
        )
    )
    model: str
    provider: str
    usage: Usage | None = None
    index_version: str
    prompt_version: str
    request_id: str
    generated_at: datetime
    cached: bool = Field(default=False, description="True when served from cache. Mirrors X-Cache.")
    verification: Verification | None = Field(
        default=None,
        description=(
            "What the verifier found and what the correction loop did. Null "
            "when verification is switched off. `outcome` is what the badge "
            "renders; `corrections` carries the before/after text so a reader "
            "can see what changed rather than take the badge on trust."
        ),
    )
    factor_coverage: FactorCoverageRef | None = Field(
        default=None,
        description=(
            "Part 3's guard: which factors the question named, which the "
            "context could support, and the note added when the corpus had "
            "nothing on one."
        ),
    )
    answer_display_markdown: str | None = Field(
        default=None,
        description=(
            "The text the console shows. `answer_markdown` is the model's text "
            "VERBATIM and is never changed; this is the same text with each "
            "closing notice moved to the section that needs it (before Sources) "
            "and tier headings labelled from the cited documents' source types. "
            "No word is added; `notices` and `heading_labels` record every change."
        ),
    )
    notices: list[NoticePlacement] = Field(default_factory=list)
    heading_labels: dict[str, str] = Field(
        default_factory=dict, description="Heading as generated -> heading as displayed."
    )

    @model_validator(mode="after")
    def _label_unverified_text(self) -> "QueryResponse":
        # Derived, never supplied: a cached response from before this field existed is labelled the same way.
        v = self.verification
        reason = unverified_reason(
            generated=self.mode == "full", outcome=v.outcome if v else None, blocking=v.blocking if v else None,
            answer_text=self.answer_markdown, shown_numbers={b.number for b in self.context_blocks})
        self.verified, self.unverified_reason = reason is None, reason
        return self


# --------------------------------------------------------------------------
# Verification and the correction loop
# --------------------------------------------------------------------------
VerificationOutcome = Literal[
    "not_run",
    "passed",
    "corrected",
    "partially_withheld",
    "withheld",
    "regenerated",
    "failed_not_withheld",
    "skipped_no_quota",
    "skipped_refusal",
    "skipped_disabled",
]

RepairKind = Literal["citation_fix", "regenerated", "re_retrieved", "withheld"]


class CorrectionRecord(ApiModel):
    """One repair the correction loop attempted, successful or not.

    The before and after text travel with it rather than a count. A badge
    saying "corrected" that a reader cannot inspect is a claim they have to
    take on trust, which is the opposite of what the citations exist for - and
    a REJECTED repair is the most informative row here, because it is the
    guard refusing to drop a supported value.
    """

    section: str = Field(description="Heading of the section repaired; empty for the opening text.")
    failed_check: str = Field(description="Verifier check(s) that failed: numeric, entity, quote, support, scope, leakage.")
    claim: str = Field(description="The sentence or token that could not be verified.")
    repair: RepairKind
    before_text: str = Field(description="The section as generated.")
    after_text: str = Field(description="The section after the repair, or the withheld sentence.")
    detail: str = Field(default="", description="Why this repair was chosen, or why it was rejected.")
    succeeded: bool = Field(description="False when the repair was refused - for example for dropping a supported value.")


class FactorCoverageRef(ApiModel):
    """Part 3's pre-generation guard: factors named against factors supported."""

    named: list[str] = Field(default_factory=list, description="Factors the question named.")
    covered: list[str] = Field(default_factory=list, description="Factors a retrieved chunk supports.")
    still_missing: list[str] = Field(default_factory=list, description="Factors the corpus had nothing on, after one targeted retrieval.")
    retrievals: int = Field(default=0, description="Targeted retrievals the guard used (capped at 1).")
    fired: bool = Field(default=False, description="True when a named factor had no supporting chunk.")
    note: str = Field(default="", description="The sentence appended to the answer, worded as the system speaking. Empty when nothing was missing.")


class Verification(ApiModel):
    """What the verifier found and what the correction loop did about it.

    `outcome` is what a badge renders. The three that matter to a reader are
    `passed`, `corrected` and `partially_withheld`: the middle one says the
    first draft was wrong and the second was right, which a single
    verified-true/false would hide.
    """

    outcome: VerificationOutcome
    rounds_used: int = Field(default=0, description="Correction rounds used, capped at 2.")
    retrieval_used: bool = Field(default=False, description="True when the one targeted re-retrieval was spent.")
    llm_calls: int = Field(default=0, description="Extra model calls the correction cost.")
    sentences: int | None = Field(default=None, description="Sentences the verifier checked.")
    cited_sentences: int | None = Field(default=None, description="Sentences carrying at least one citation.")
    findings: int | None = Field(default=None, description="Verifier findings of any severity.")
    blocking: int | None = Field(default=None, description="Findings that stop an answer being returned as written.")
    by_check: dict[str, int] = Field(default_factory=dict, description="Findings per check.")
    off_topic_sources: int | None = Field(default=None, description="Source titles naming a different value of a named factor. Evidence about retrieval, not a wrong claim.")
    withheld_sections: list[str] = Field(default_factory=list, description="Sections replaced because nothing could verify them.")
    protected_token_violations: list[str] = Field(default_factory=list, description="Supported values a rejected repair tried to drop.")
    corrections: list[CorrectionRecord] = Field(default_factory=list)


# --------------------------------------------------------------------------
# Feedback
# --------------------------------------------------------------------------
FeedbackCategory = Literal[
    "helpful",
    "not_relevant",
    "missing_citation",
    "wrong_citation",
    "unsafe_phrasing",
    "refused_but_answerable",
    "answered_but_should_refuse",
    "other",
]


class FeedbackRequest(ApiModel):
    """POST /feedback.

    Takes a `request_id` rather than the question, so feedback attaches to a
    specific answer without the client sending the question text a second
    time - which would re-expose text the privacy default exists to avoid
    storing.
    """

    model_config = ConfigDict(extra="forbid")

    request_id: str = Field(min_length=8, max_length=64)
    rating: int = Field(ge=1, le=5)
    category: FeedbackCategory
    comment: str | None = Field(
        default=None,
        max_length=1000,
        description=(
            "Optional free text. Redacted before storage by the same rules as "
            "question text, and subject to the same retention window."
        ),
    )


class FeedbackResponse(ApiModel):
    accepted: bool
    feedback_id: int
    request_id: str
