"""
RAGAnswer -> QueryResponse, and RetrievedChunk -> RetrievedItem.

INVARIANT 2 LIVES IN THIS FILE. This is the only code between the model's
output and the browser, so it is the only place that could rewrite, trim,
reorder or hide generated text. It does none of those things:

  - `answer_markdown` is `answer.answer` verbatim. Not stripped, not
    truncated, not split into sections, not re-ordered. The tier headings, the
    citation markers, the refusal sentence and the enforced closing lines all
    cross the wire exactly as produced.
  - `sections_included` is METADATA about which tiers earned a heading. It is
    not a decomposition of the text for the UI to reassemble, because
    reassembling it is how a disclaimer gets lost.
  - `disclaimers.added_by_code` is reported, not hidden. It is the measurement
    of prompt compliance, and a UI that concealed it would destroy the
    evidence for why the code guarantee exists.

The parity test (`tests/console/test_parity.py`) asserts that for a fixed
question set the API's sections, citations, refusal decision and disclaimers
equal the direct pipeline output. If this file ever starts "improving" the
text, that test fails.
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any, Literal

from ..core.logging import get_logger
from ..schemas.query import (
    ChunkRef,
    CitationCheck,
    ContextBlockRef,
    Decomposition,
    Disclaimers,
    GenerationUnavailable,
    NoticePlacement,
    QueryResponse,
    Refusal,
    RejectedTier,
    RetrievedItem,
    StageScores,
    SubRetrieval,
    TierSection,
)

logger = get_logger(__name__)


def _chunk_ref(chunk: Any) -> ChunkRef:
    return ChunkRef(
        chunk_id=chunk.chunk_id,
        document_id=chunk.document_id,
        title=chunk.title,
        section=chunk.section,
        source_tier=chunk.source_tier,
        section_role=getattr(chunk, "section_role", "generic"),
        source_url=getattr(chunk, "source_url", "") or None,
        token_count=getattr(chunk, "token_count", None),
        text=chunk.text,
    )


def retrieved_item(
    item: Any, rank: int, chunk_sources: dict[str, list[str]] | None = None
) -> RetrievedItem:
    """One RetrievedChunk as an API item.

    Every score here already existed on `RetrievedChunk`; the API assembles
    the trace rather than the pipeline growing a trace object. A `null` score
    means that stage did not run or did not return this chunk, which is itself
    informative on the Compare page - "BM25 never saw it" and "BM25 ranked it
    19th" are different facts and the UI shows them differently.
    """
    return RetrievedItem(
        rank=rank,
        chunk=_chunk_ref(item.chunk),
        score=float(item.score),
        method=item.method,
        scores=StageScores(
            vector_score=_opt_float(item.vector_score),
            bm25_score=_opt_float(item.bm25_score),
            rrf_score=_opt_float(item.rrf_score),
            rerank_score=_opt_float(item.rerank_score),
            rerank_base_score=_opt_float(getattr(item, "rerank_base_score", None)),
            rerank_boost=float(getattr(item, "rerank_boost", 0.0) or 0.0),
        ),
        stage_ranks=dict(item.ranks or {}),
        retrieved_by_sub_questions=list((chunk_sources or {}).get(item.chunk.chunk_id, [])),
    )


def _opt_float(value: Any) -> float | None:
    return None if value is None else float(value)


UnavailableReason = Literal[
    "no_provider_configured",
    "rate_limited",
    "provider_error",
    "timeout",
    "disabled_by_request",
]


def _generation_unavailable(answer: Any) -> GenerationUnavailable | None:
    """Translate a pipeline error into the API's reason enum.

    Invariant 6: a missing or failing LLM is a MODE, not an error. The mapping
    is deliberately coarse - the client is told the category, never the
    provider's raw message, which can contain quota details and endpoint
    paths.
    """
    if answer.generated:
        return None

    reason: UnavailableReason
    detail: str

    error = (answer.error or "").lower()
    if answer.error == "relevance_gate":
        # Not a generation failure: the gate refused in code and the refusal
        # text IS the answer. There is nothing unavailable.
        return None
    if (answer.error == "verification_withheld"
            or getattr(answer, "verification_outcome", "") == "withheld"):
        # The model answered; the verifier withheld the prose. The withheld
        # notice is the answer text. Reporting this as an unavailable model
        # told the reader the service was rate limited.
        return None
    if "no provider" in error or "not available" in error or error == "none":
        reason, detail = (
            "no_provider_configured",
            "No language model is configured, so the service is returning retrieval results only.",
        )
    elif "429" in error or "quota" in error or "rate" in error:
        reason, detail = (
            "rate_limited",
            "The language model is rate limited right now. Retrieval results are shown instead.",
        )
    elif "timeout" in error or "timed out" in error:
        reason, detail = (
            "timeout",
            "The language model did not respond in time. Retrieval results are shown instead.",
        )
    else:
        reason, detail = (
            "provider_error",
            "The language model could not be reached. Retrieval results are shown instead.",
        )
    return GenerationUnavailable(reason=reason, detail=detail)


def _refusal(answer: Any, pool_floor: float | None) -> Refusal:
    by = answer.refused_by
    reason = None
    if by == "gate":
        reason = (
            "The relevance gate refused in code: the best reranked passage "
            "scored below the pool floor, so no answer was generated."
        )
    elif by == "llm":
        reason = (
            "The retrieved passages reached the model, and the model reported "
            "that the documentation does not contain enough information to "
            "answer."
        )
    return Refusal(
        refused=by != "none",
        by=by,
        reason=reason,
        gate_score=_opt_float(answer.gate_score),
        pool_floor=pool_floor,
    )


def _disclaimers(answer: Any) -> Disclaimers:
    """Which closing lines the cited tiers obliged, and which code added.

    `required` is computed from the tiers actually cited, using the pipeline's
    own TIER_DISCLAIMERS map - so the API reports the same obligation the
    pipeline enforces rather than a second opinion about it.

    THE `generated` GUARD IS NOT AN OPTIMISATION. The pipeline calls
    `_ensure_disclaimers(response.text, sections_included or
    context_tiers(context))` only on the path where a model actually answered.
    Every `generated=False` path - the relevance gate, a missing provider, a
    429, a provider exception - returns earlier and therefore has NO
    disclaimer obligation at all: the text is written by code and contains no
    tier content to disclaim.

    Without the guard this function applied the formula anyway, and because a
    gate refusal still has a populated context, it reported the
    clinical_reference closing line as REQUIRED on a refusal that correctly
    does not carry it. Nothing was removed from the text - but the API was
    telling the UI that a required safety line was absent, which reads as the
    pipeline having dropped one. The parity test caught it on
    "What is the recommended dose of fictitium for feline osteosarcoma?".
    """
    from src.pipeline import TIER_DISCLAIMERS, context_tiers

    if not answer.generated:
        return Disclaimers(required=[], added_by_code=[], model_complied=True)

    tiers = answer.sections_included or context_tiers(answer.context)
    required: list[str] = []
    for tier, line in TIER_DISCLAIMERS.items():
        if tier in tiers and line not in required:
            required.append(line)

    added = list(answer.disclaimers_added or [])
    return Disclaimers(
        required=required,
        added_by_code=added,
        model_complied=not added,
    )


def _verification(answer: Any) -> Any:
    """The verifier's findings and the correction loop's record.

    READ from the answer object, never recomputed. The pipeline already ran
    both, and a second evaluation here could disagree with the one that
    actually decided what text to return - which would put a badge on the
    screen that contradicts the answer beneath it.
    """
    from ..schemas.query import CorrectionRecord, Verification

    payload = getattr(answer, "verification", None)
    outcome = getattr(answer, "verification_outcome", "not_run")
    if not payload and outcome == "not_run":
        return None
    payload = dict(payload or {})

    corrections = [
        CorrectionRecord(
            section=row.get("section", ""),
            failed_check=row.get("failed_check", ""),
            claim=row.get("claim", ""),
            repair=row.get("repair", "regenerated"),
            before_text=row.get("before_text", ""),
            after_text=row.get("after_text", ""),
            detail=row.get("detail", ""),
            succeeded=bool(row.get("succeeded", False)),
        )
        for row in payload.get("corrections", [])
        if row.get("repair") in ("citation_fix", "regenerated", "re_retrieved",
                                 "withheld")
    ]

    return Verification(
        outcome=payload.get("outcome", outcome),
        rounds_used=int(payload.get("rounds_used", 0) or 0),
        retrieval_used=bool(payload.get("retrieval_used", False)),
        llm_calls=int(payload.get("llm_calls", 0) or 0),
        sentences=payload.get("sentences"),
        cited_sentences=payload.get("cited_sentences"),
        findings=payload.get("findings"),
        blocking=payload.get("blocking"),
        by_check=dict(payload.get("by_check") or {}),
        off_topic_sources=payload.get("off_topic_sources"),
        withheld_sections=list(payload.get("withheld_sections") or []),
        protected_token_violations=list(
            payload.get("protected_token_violations") or []),
        corrections=corrections,
    )


def _factor_coverage(answer: Any) -> Any:
    from ..schemas.query import FactorCoverageRef

    payload = getattr(answer, "factor_coverage", None)
    if not payload:
        return None
    return FactorCoverageRef(
        named=list(payload.get("named") or []),
        covered=list(payload.get("covered") or []),
        still_missing=list(payload.get("still_missing") or []),
        retrievals=int(payload.get("retrievals", 0) or 0),
        fired=bool(payload.get("fired", False)),
        note=payload.get("note", "") or "",
    )


def _citations(answer: Any) -> CitationCheck | None:
    report = answer.citations
    if report is None:
        return None
    return CitationCheck(
        verified=[c.number for c in report.cited],
        invalid_numbers=list(report.invalid_numbers),
        uncited_block_numbers=[b.number for b in report.uncited_blocks],
        has_any_citation=report.has_any_citation,
        is_clean=report.is_clean,
    )


def _decomposition(answer: Any) -> Decomposition | None:
    decomposition = answer.decomposition
    if decomposition is None:
        return None
    return Decomposition(
        method=getattr(decomposition, "method", "single"),
        is_multi_intent=bool(getattr(decomposition, "is_multi_intent", False)),
        is_factor_mode=bool(getattr(decomposition, "is_factor_mode", False)),
        sub_questions=[
            getattr(sub, "query", str(sub)) for sub in getattr(decomposition, "sub_questions", [])
        ],
        factors=[
            getattr(factor, "label", str(factor))
            for factor in getattr(decomposition, "factors", [])
        ],
    )


def _display(answer: Any, blocks: list[Any]) -> Any:
    """The display text and notice placement. Never raises: a failure here must
    not cost the reader their answer, so on any error the verbatim text is used."""
    from src.answer_display import restructure

    text = answer.answer or ""
    if not text.strip() or answer.error == "relevance_gate":
        return None
    source_types: dict[str, str | None] = {}
    try:
        from ..state import get_corpus

        corpus = get_corpus()
        for block in blocks:
            if block.document_id not in source_types:
                doc = corpus.get_document(block.document_id)
                source_types[block.document_id] = getattr(doc, "source_type", None) if doc else None
    except Exception:  # noqa: BLE001
        source_types = {}
    try:
        return restructure(
            text,
            [{"number": b.number, "source_tier": b.source_tier, "document_id": b.document_id, "section": b.section}
             for b in blocks],
            list(answer.sections_included or []),
            source_types,
        )
    except Exception:  # noqa: BLE001
        return None


def build_query_response(
    answer: Any,
    *,
    state: Any,
    request_id: str,
    cached: bool = False,
    extra_timings: dict[str, float] | None = None,
) -> QueryResponse:
    """The whole conversion. Nothing here edits generated text."""
    from src.config import CONFIG
    from src.tier_selection import heading_for

    timings = {
        key: round(float(value), 2)
        for key, value in (answer.timings or {}).items()
        if isinstance(value, int | float)
    }
    if extra_timings:
        timings.update({k: round(float(v), 2) for k, v in extra_timings.items()})
    timings.setdefault(
        "total_ms",
        round(timings.get("retrieval_ms", 0.0) + timings.get("generation_ms", 0.0), 2),
    )

    sections = [
        TierSection(
            tier=tier,
            heading=heading_for(tier),
            best_score=_opt_float((answer.tier_scores or {}).get(tier)),
        )
        for tier in (answer.sections_included or [])
    ]
    rejected = [
        RejectedTier(
            tier=tier,
            best_score=float(score),
            threshold=float(CONFIG.tier_relevance_threshold),
        )
        for tier, score in (answer.rejected_tiers or {}).items()
    ]

    blocks = [
        ContextBlockRef(
            number=block.number,
            chunk_id=block.chunk_id,
            document_id=block.document_id,
            title=block.title,
            section=block.section,
            source_tier=block.source_tier,
            source_url=getattr(block, "source_url", "") or None,
            text=block.text,
            score=float(block.score),
            retrieved_by_sub_questions=list(getattr(block, "sub_questions", []) or []),
        )
        for block in answer.context.blocks
    ]

    chunk_sources = answer.chunk_sources or {}
    retrieved = [
        retrieved_item(item, rank, chunk_sources)
        for rank, item in enumerate(answer.retrieved or [], start=1)
    ]

    sub_retrievals = [
        SubRetrieval(
            label=getattr(sub.sub_question, "label", ""),
            query=getattr(sub.sub_question, "query", ""),
            top_score=_opt_float(sub.top_score),
            kept=len(sub.selected),
            gated_out=bool(sub.gated_out),
        )
        for sub in (answer.sub_retrievals or [])
    ]

    display = _display(answer, blocks)
    unavailable = _generation_unavailable(answer)
    return QueryResponse(
        question=answer.question,
        # VERBATIM. See the module docstring.
        answer_markdown=answer.answer or "",
        mode="full" if answer.generated else "retrieval_only",
        generation_unavailable=unavailable,
        refusal=_refusal(answer, float(CONFIG.pool_floor)),
        disclaimers=_disclaimers(answer),
        citations=_citations(answer),
        context_blocks=blocks,
        sections_included=sections,
        rejected_tiers=rejected,
        retrieved=retrieved,
        decomposition=_decomposition(answer),
        sub_retrievals=sub_retrievals,
        timings_ms=timings,
        model=answer.model,
        provider=answer.provider,
        verification=_verification(answer),
        factor_coverage=_factor_coverage(answer),
        answer_display_markdown=display.markdown if display else None,
        notices=[
            NoticePlacement(kind=n.kind, text=n.text, attached_to=n.attached_to,  # type: ignore[arg-type]
                            placement=n.placement, reason=n.reason)  # type: ignore[arg-type]
            for n in (display.notices if display else [])
        ],
        heading_labels=display.heading_labels if display else {},
        index_version=state.index_version,
        prompt_version=state.prompt_hash,
        request_id=request_id,
        generated_at=datetime.now(UTC),
        cached=cached,
    )


def is_cacheable(response: QueryResponse) -> tuple[bool, str]:
    """Whether this response may be cached, and why not when it may not.

    The rules are here rather than in `core/cache.py` so they sit next to the
    object they inspect and are tested against real responses. Each exclusion
    prevents a specific wrong behaviour:

      retrieval_only  - a cached LLM 429 would make a transient quota failure
                        look like a permanent property of the question.
      refusal         - a refusal is a statement about the CORPUS. Caching one
                        would let it outlive the corpus change that fixed it,
                        which is precisely the staleness the index_version
                        component of the key exists to prevent.
      invalid citation- an answer that cited a block that was not in front of
                        it is a known-bad answer; serving it repeatedly from
                        cache multiplies one failure.
    """
    if response.mode != "full":
        return False, "retrieval_only"
    if response.generation_unavailable is not None:
        return False, "generation_unavailable"
    if response.refusal.refused:
        return False, f"refusal_by_{response.refusal.by}"
    if response.citations and not response.citations.is_clean:
        return False, "invalid_citations"
    if not response.answer_markdown.strip():
        return False, "empty_answer"
    return True, "cacheable"
