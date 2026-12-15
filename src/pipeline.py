"""
RAGPipeline - wires every component into one object.

    question
      -> HybridRetriever  (vector + BM25 -> RRF -> cross-encoder rerank)
      -> build_context    (dedupe, label, budget)
      -> LLMProvider      (grounded prompt, or retrieval-only fallback)
      -> verify_citations (resolve [n] back to real chunks)
      -> RAGAnswer

Everything expensive (both models, both indexes) is loaded once when the
pipeline is constructed, so the interactive loop in scripts/query.py pays that
cost at startup and not per question.
"""

from __future__ import annotations

import contextvars
import time
from dataclasses import dataclass, field

from .answer_verifier import (
    TIER_DISPLAY_LABELS,
    WITHHELD_NOTICE,
    VerificationReport,
    regeneration_note,
    verify_answer,
)
from .citations import CitationReport, verify_citations
from .config import CONFIG, Config
from .context_builder import BuiltContext, build_context
from .clinical_factors import (
    blocks_mentioning_several,
    check_connections,
    keep_anchor_documents,
)
from .decomposition import (
    Decomposition,
    MergedRetrieval,
    SubRetrieval,
    decompose,
    merge_sub_retrievals,
)
from .tier_selection import select_by_tier
from .hybrid_retrieval import HybridRetriever, RetrievedChunk
from .logging_config import get_logger
from .llm_provider import (
    GROUNDED_SYSTEM_PROMPT,
    LEGAL_DISCLAIMER,
    ONCOLOGY_DISCLAIMER,
    RESEARCH_DISCLAIMER,
    TRIALS_DISCLAIMER,
    FACTOR_SYSTEM_PROMPT,
    MULTI_TIER_SYSTEM_PROMPT,
    build_factor_user_prompt,
    build_multi_tier_user_prompt,
    LLMProvider,
    LLMResponse,
    build_user_prompt,
    get_llm_provider,
)

logger = get_logger(__name__)

# Per-request switch for the correction loop (task 47). None means "use CONFIG.self_correction", which is
# False in the shipped build. A ContextVar so concurrent requests on worker threads cannot see each other's.
_SELF_CORRECT_REQUEST: contextvars.ContextVar[bool | None] = contextvars.ContextVar("self_correct_request", default=None)


def self_correction_active() -> bool:
    """The loop runs when this request asked for it, else when the configuration enables it (off by default)."""
    requested = _SELF_CORRECT_REQUEST.get()
    return CONFIG.self_correction if requested is None else bool(requested)

INSUFFICIENT_CONTEXT_MESSAGE = (
    "The available documentation does not contain enough information to answer "
    "this question."
)

# Which closing line each tier obliges the answer to carry.
#
# THE TIER, NOT THE DOMAIN, IS WHAT TRIGGERS IT. An encyclopedia answer about
# what chemotherapy IS describes no treatment for anyone, so it carries no line.
# Both PDQ tiers do: the professional summaries list treatment options by stage,
# and the patient summaries describe treatment by stage in plain language -
# exempting them would leave exactly the text a reader is most likely to take
# personally without the line that says it is not a recommendation. Both legal
# tiers need the legal line, because both state law. (MEDICAL_DISCLAIMER was the
# drug-label line of the archived general-medical v1 corpus, where only
# clinical_reference named medication.)
TIER_DISCLAIMERS: dict[str, str] = {
    "clinical_reference": ONCOLOGY_DISCLAIMER,
    "patient_facing": ONCOLOGY_DISCLAIMER,
    "legal_reference": LEGAL_DISCLAIMER,
    "legal_case_law": LEGAL_DISCLAIMER,
    # The two scale-up tiers carry their OWN lines, not the oncology one. See
    # the comments on RESEARCH_DISCLAIMER and TRIALS_DISCLAIMER: the oncology
    # line says "documented treatment approaches, not a recommendation", and
    # for a single study or a registry entry that framing is itself wrong - the
    # content is not a documented approach. An answer citing both a PDQ
    # summary and a trial record therefore ends with both lines.
    "research_literature": RESEARCH_DISCLAIMER,
    "clinical_trials": TRIALS_DISCLAIMER,
}


# A stable code, not prose. The service maps `error` to a reason by
# substring, and the notice's own wording ("generated") matched "rate".
WITHHELD_ERROR = "verification_withheld"


def context_tiers(context: BuiltContext) -> list[str]:
    """Tiers actually present in the prompt.

    Used only on the single-section path (MULTI_TIER_ANSWER=false), where there
    is no `sections_included` to read the obligation off. The blocks in the
    context are then the honest answer to "what could this answer be drawing
    on".
    """
    return sorted({block.source_tier for block in context.blocks})


@dataclass
class RAGAnswer:
    """Everything produced for one question, ready to print."""

    question: str
    answer: str
    retrieved: list[RetrievedChunk]
    context: BuiltContext
    citations: CitationReport | None
    provider: str
    model: str
    generated: bool                      # False => retrieval-only fallback
    error: str | None = None
    # Top cross-encoder score seen by the relevance gate. None when reranking
    # was disabled (there is no cross-encoder score to gate on).
    gate_score: float | None = None
    # Which source tiers actually earned a section in this answer. Empty when
    # the answer is a refusal or multi-tier sectioning is off.
    sections_included: list[str] = field(default_factory=list)
    # Best rerank score per tier, and tiers rejected by the per-tier gate.
    tier_scores: dict[str, float] = field(default_factory=dict)
    rejected_tiers: dict[str, float] = field(default_factory=dict)
    # Required closing lines the MODEL omitted and the pipeline appended. Empty
    # means the model complied on its own. Recorded rather than silently fixed,
    # so prompt compliance stays measurable after the code guarantee is added -
    # otherwise adding the guarantee would destroy the evidence for needing it.
    disclaimers_added: list[str] = field(default_factory=list)
    # What `normalize_closing_lines` removed from the model's text: repeated
    # copies of a required line, a copy cut off by the token limit, a section
    # holding nothing else. Empty almost always; recorded because it is an
    # edit to the model's output, however small.
    disclaimers_normalized: list[str] = field(default_factory=list)
    # How the question was routed. Always populated - a single-intent question
    # records method="single" - so a run can never be ambiguous about whether
    # decomposition happened.
    decomposition: Decomposition | None = None
    # One entry per sub-question, each holding that sub-question's own gate
    # outcome. Empty on the single-pass path.
    sub_retrievals: list[SubRetrieval] = field(default_factory=list)
    # chunk_id -> the sub-question labels that retrieved it.
    chunk_sources: dict[str, list[str]] = field(default_factory=dict)
    # Factor-sectioned answers only: block number -> factors it mentions, for
    # blocks naming 2+ (the only admissible evidence for a connection), and
    # whether the "How These Factors Connect" section kept to them. Measured
    # rather than assumed, like disclaimers_added.
    factor_combination_blocks: dict[int, list[str]] = field(default_factory=dict)
    factor_check: dict | None = None
    # What the post-generation verifier found, and what was done about it.
    # `outcome` is one of not_run / passed / regenerated / withheld. Recorded
    # rather than acted on silently, for the same reason `disclaimers_added`
    # is: a guarantee added in code destroys the evidence for needing it
    # unless the evidence is kept.
    # The verifier's summary PLUS the correction loop's record, in one dict,
    # as the self-correction contract specifies: outcome, rounds_used,
    # retrieval_used and the list of corrections each with before/after text.
    # Every correction is recorded whether or not it worked - a rejected
    # repair is the most interesting row in the table.
    verification: dict | None = None
    verification_outcome: str = "not_run"
    # Part 3's guard: which factors the question named, which the context
    # could support, and the note added when the corpus had nothing. Recorded
    # so "how often this fires" is a measurement rather than an impression.
    factor_coverage: dict | None = None
    # The draft that failed verification, kept and not shown. Deleting it
    # would destroy the only record of what the model actually produced.
    withheld_answer: str = ""
    timings: dict[str, float] = field(default_factory=dict)

    @property
    def was_decomposed(self) -> bool:
        return bool(self.decomposition and self.decomposition.is_multi_intent)

    # ----------------------------------------------------------- refusal view
    # ADDITIVE, READ-ONLY. Added for the HTTP API (service/), which has to
    # report {by: gate|llm|none} in its contract.
    #
    # The information was always here, but spread across two places: `error ==
    # "relevance_gate"` for the deterministic gate, and a substring test
    # against INSUFFICIENT_CONTEXT_MESSAGE for the model refusing on its own.
    # Any consumer wanting the distinction had to re-derive it, and the
    # distinction is load-bearing - conflating gate-only and end-to-end
    # refusal is the exact error the project's earlier write-ups were
    # corrected for.
    #
    # Nothing in the pipeline reads this. It is a view over fields that are
    # already set by the time an answer is returned.
    @property
    def refused_by(self) -> str:
        """"gate", "llm", or "none"."""
        if self.error == "relevance_gate":
            return "gate"
        marker = INSUFFICIENT_CONTEXT_MESSAGE.lower().rstrip(".")
        if marker in (self.answer or "").lower():
            return "llm"
        return "none"

    @property
    def refused(self) -> bool:
        return self.refused_by != "none"

    @property
    def retrieval_ms(self) -> float:
        return self.timings.get("retrieval_ms", 0.0)

    @property
    def generation_ms(self) -> float:
        return self.timings.get("generation_ms", 0.0)


class RAGPipeline:
    """The whole system behind one `.answer(question)` call."""

    def __init__(
        self,
        retriever: HybridRetriever | None = None,
        provider: LLMProvider | None = None,
        config: Config = CONFIG,
    ) -> None:
        self.config = config
        self.retriever = retriever or HybridRetriever.load(config)
        self.provider = provider or get_llm_provider(config)

    # --------------------------------------------------------- index version
    # ADDITIVE, READ-ONLY. The API stamps every response with the index
    # version and keys its cache on it, so that a rebuilt corpus cannot serve
    # a cached answer about a corpus that no longer exists.
    #
    # DERIVED rather than stored, deliberately: writing a version into the
    # index would mean changing scripts/build_index.py, and indexing is one of
    # the things the console build is not allowed to touch. So the version is
    # computed from artefacts that already exist - the per-document content
    # hashes in the ingestion manifest, plus the chunk count and embedding
    # model from the chunk metadata.
    #
    # That makes it change exactly when the index content changes, which is
    # the property the cache needs, and it needs no new file and no new build
    # step.
    # Per-session correction calls, so one session cannot drain the daily
    # free-tier quota. Reset by constructing a new pipeline.
    _correction_calls_used: int = 0

    @property
    def index_version(self) -> str:
        """A short, deterministic id for the loaded index, or "unknown"."""
        cached = getattr(self, "_index_version", None)
        if cached is not None:
            return cached
        version = self._compute_index_version()
        object.__setattr__(self, "_index_version", version)
        return version

    def _compute_index_version(self) -> str:
        """Delegates to `src/index_identity.py`.

        This computation used to live here, and `VectorStore.version` had a
        second, different one. Both were correct functions of the same corpus
        and they returned different strings, so the Postgres projection ended
        up keyed on one while every API response carried the other. One
        identity, one spelling - see that module for the reasoning. The output
        here is unchanged.
        """
        from .index_identity import compute_index_version

        return compute_index_version(len(self.retriever.vector_index), self.config)

    # ------------------------------------------------------------------ warm
    def warm_up(self) -> None:
        """Force both transformer models to load now rather than mid-demo."""
        self.retriever.embedding_model.encode(["warm up"])
        if self.config.use_reranker:
            self.retriever._get_reranker().model  # noqa: SLF001 - deliberate warm-up

    # ---------------------------------------------------------------- answer
    def answer(
        self,
        question: str,
        top_k: int | None = None,
        use_reranker: bool | None = None,
        self_correct: bool | None = None,
    ) -> RAGAnswer:
        """Answer one question, decomposing it first if it bundles several.

        `self_correct=True` runs the bounded correction loop for this call only; None keeps the configured
        default (off). It changes nothing else: retrieval, the gate and the prompts are not touched.

        The routing decision is made once, here, by a regex rule, and there are
        exactly two destinations. Nothing further in the run depends on a model
        deciding anything - see src/decomposition.py for why that matters to
        the scope claim.
        """
        token = _SELF_CORRECT_REQUEST.set(self_correct)
        try:
            return self._answer_inner(question, top_k, use_reranker)
        finally:
            _SELF_CORRECT_REQUEST.reset(token)

    def _answer_inner(self, question: str, top_k: int | None, use_reranker: bool | None) -> RAGAnswer:
        timings: dict[str, float] = {}

        started = time.perf_counter()
        decomposition = decompose(question, self.provider, self.config)
        timings["decomposition_ms"] = (time.perf_counter() - started) * 1000.0

        # Decomposition needs the per-tier gate to score each sub-question's
        # pool independently, so with sectioning off it stands down rather than
        # half-working.
        multi_tier = self.config.multi_tier_answer and use_reranker is not False
        if decomposition.is_multi_intent and multi_tier:
            return self._answer_decomposed(
                question, decomposition, use_reranker, timings
            )

        # Stamped onto the result rather than threaded through every return in
        # the single-pass path, which has five of them.
        result = self._answer_single_pass(question, top_k, use_reranker, timings)
        result.decomposition = decomposition
        return result

    # ------------------------------------------------------- single-pass path
    def _answer_single_pass(
        self,
        question: str,
        top_k: int | None,
        use_reranker: bool | None,
        timings: dict[str, float],
    ) -> RAGAnswer:
        """The original pipeline, unchanged.

        A single-intent question reaches this method having paid only a regex
        match, so decomposition costs the common case nothing.
        """
        # ---- 1. Retrieve -------------------------------------------------
        started = time.perf_counter()
        multi_tier = self.config.multi_tier_answer and use_reranker is not False
        # For a sectioned answer the FULL reranked pool is needed, not the top
        # few: the reranker sorts globally, so a truncated list is usually all
        # one tier and every other tier would be invisible. See tier_selection.
        fetch_k = self.config.rerank_candidates if multi_tier else top_k
        retrieved = self.retriever.retrieve_hybrid(
            question, top_k=fetch_k, use_reranker=use_reranker
        )
        timings["retrieval_ms"] = (time.perf_counter() - started) * 1000.0

        # ---- 2. Select per tier and build context ------------------------
        selection = None
        sections_included: list[str] = []
        # Kept so a tier-gate wipeout can still be reported with a real score
        # instead of being mistaken for "nothing was retrieved".
        best_overall = self._top_relevance_score(retrieved)

        if multi_tier and retrieved:
            selection = select_by_tier(retrieved, self.config)
            sections_included = list(selection.sections_included)
            # Everything downstream - the gate, the context, the citations -
            # works on the tier-selected set, so a chunk from a rejected tier
            # can never be cited.
            retrieved = selection.selected
        elif retrieved:
            retrieved = retrieved[: (top_k or self.config.final_top_k)]

        # Every tier was rejected by the per-tier gate. Chunks WERE retrieved,
        # so this is a relevance refusal, not an empty index - reporting it as
        # "no results" would hide the score that caused it.
        if selection is not None and selection.is_empty and best_overall is not None:
            logger.warning(
                "RELEVANCE_GATE_TRIGGERED: every tier rejected (best score %.3f "
                "< threshold %.3f) for question %r; skipping the LLM call.",
                best_overall,
                (self.config.pool_floor if self.config.use_relative_gate
                 else self.config.tier_relevance_threshold),
                question[:100],
            )
            empty_context = build_context([], self.config)
            return RAGAnswer(
                question=question,
                answer=self._gate_refusal_text(
                    [], best_overall,
                    (self.config.pool_floor if self.config.use_relative_gate
                     else self.config.tier_relevance_threshold),
                ),
                retrieved=[],
                context=empty_context,
                citations=None,
                provider=self.provider.name,
                model=self.provider.model,
                generated=False,
                error="relevance_gate",
                gate_score=best_overall,
                tier_scores=dict(selection.tier_scores),
                rejected_tiers=dict(selection.rejected_tiers),
                timings=timings,
            )

        context = build_context(retrieved, self.config)

        # Nothing was retrieved at all: refuse here rather than sending an
        # empty context to the model and inviting it to fill the gap.
        if context.is_empty:
            return RAGAnswer(
                question=question,
                answer=(
                    f"{INSUFFICIENT_CONTEXT_MESSAGE}\n\n"
                    "No passages in the knowledge base matched this question. "
                    "The knowledge base covers a small set of health topics and "
                    "drug reference documents; try rephrasing, or ask about a "
                    "topic that is in scope."
                ),
                retrieved=[],
                context=context,
                citations=None,
                provider=self.provider.name,
                model=self.provider.model,
                generated=False,
                error="no_results",
                timings=timings,
            )

        # ---- 2b. Relevance gate (Corrective-RAG style) -------------------
        # Chunks came back, but are they good enough to answer from? The
        # grounding prompt asks the model to notice weak context itself, and it
        # usually does - but "usually" is not a guarantee, and a plausible-
        # sounding answer built on irrelevant context is the exact failure this
        # project exists to prevent. So the decision is made in code, before the
        # model is given the chance to be creative with it.
        #
        # Only the TOP chunk's score is checked: if the single best passage the
        # retriever could find is weak, nothing below it will rescue the answer.
        gate_score = self._top_relevance_score(retrieved)
        # With the relative gate on, the global "answer at all?" decision uses
        # the absolute FLOOR, not the old fixed threshold: the floor's job is to
        # reject clearly-irrelevant pools, while the per-tier relative rule
        # decides what within a plausible pool is worth showing.
        # GATE 1: absolute, on the pool's TOP score. A relative rule cannot
        # detect "the whole pool is junk" - every gap is ~0 when everything is
        # equally bad - so this decision stays absolute. Only if it passes does
        # the relative per-chunk rule in tier_selection get to run.
        global_threshold = (
            self.config.pool_floor
            if self.config.use_relative_gate
            else self.config.relevance_threshold
        )
        if (
            self.config.use_relevance_gate
            and gate_score is not None
            and gate_score < global_threshold
        ):
            # Logged with a distinct marker so the two refusal paths - this one
            # and the LLM deciding for itself - can be counted separately.
            logger.warning(
                "RELEVANCE_GATE_TRIGGERED: top rerank score %.3f < threshold %.3f "
                "for question %r; skipping the LLM call.",
                gate_score, global_threshold, question[:100],
            )
            return RAGAnswer(
                question=question,
                answer=self._gate_refusal_text(
                    retrieved, gate_score, global_threshold
                ),
                retrieved=retrieved,
                context=context,
                citations=None,
                provider=self.provider.name,
                model=self.provider.model,
                generated=False,
                error="relevance_gate",
                gate_score=gate_score,
                # A gate refusal shows NO sections at all - not even an empty
                # heading. sections_included stays empty by design.
                tier_scores=dict(selection.tier_scores) if selection else {},
                rejected_tiers=dict(selection.rejected_tiers) if selection else {},
                timings=timings,
            )

        # ---- 2b. Part 3: the factor guard, BEFORE the prompt is built ----
        # A question naming a factor the context cannot support is the setup
        # for the model filling the gap from memory - and the correction loop
        # cannot see that failure, because a confident sentence with no block
        # to check it against has nothing to fail. So it is caught here.
        coverage, retrieved, context = self._factor_guard(
            question, retrieved, context
        )

        # ---- 3. Generate -------------------------------------------------
        started = time.perf_counter()
        if sections_included:
            system_prompt = MULTI_TIER_SYSTEM_PROMPT
            user_prompt = build_multi_tier_user_prompt(
                question, context.text, sections_included
            )
        else:
            system_prompt = GROUNDED_SYSTEM_PROMPT
            user_prompt = build_user_prompt(question, context.text)

        response: LLMResponse = self.provider.generate(system_prompt, user_prompt)
        timings["generation_ms"] = (time.perf_counter() - started) * 1000.0
        logger.info(
            "Generation via %s/%s: ok=%s, %.0f ms (retrieval %.0f ms, %d context blocks)",
            response.provider, response.model, response.ok,
            timings["generation_ms"], timings["retrieval_ms"], len(context.blocks),
        )

        if not response.ok or not response.text:
            logger.warning("Falling back to retrieval-only: %s", response.error)
            # Degraded mode: no key, or the API call failed. The retrieval
            # result is still real and still worth showing, so the caller gets
            # a valid RAGAnswer with generated=False instead of an exception.
            return RAGAnswer(
                question=question,
                answer="",
                retrieved=retrieved,
                context=context,
                citations=None,
                provider=response.provider,
                model=response.model,
                generated=False,
                error=response.error or "empty response from provider",
                sections_included=sections_included,
                tier_scores=dict(selection.tier_scores) if selection else {},
                rejected_tiers=dict(selection.rejected_tiers) if selection else {},
                timings=timings,
            )

        # ---- 4. Enforce the required closing lines -----------------------
        # The prompts ask for these, and the model usually complies. "Usually"
        # is the problem: measured over the 19 cross-domain leakage questions,
        # 15 of the 17 answers that needed a disclaimer carried it, and the two
        # misses were not the same two on a repeat run. A safety line that
        # appears 88% of the time is not a safety property, it is a tendency.
        #
        # This is the same argument the relevance gate is built on - decide in
        # code what must not depend on the model noticing - so the missing line
        # is appended here rather than hoped for, and what was appended is
        # recorded so prompt compliance can still be measured.
        # Normalise the system's own closing lines FIRST (repeats, a copy cut
        # off by the token limit, a section holding only a line), so the
        # exact-match enforcement below does not append a full copy beside a
        # fragment. Recorded on the answer object, never silent.
        response_text, normalized = self._normalize_closing_lines(response.text)
        answer_text, added = self._ensure_disclaimers(
            response_text, sections_included or list(context_tiers(context))
        )
        if normalized:
            logger.info("CLOSING_LINES_NORMALIZED for %r: %s", question[:70],
                        "; ".join(normalized))
        if added:
            logger.info(
                "DISCLAIMER_ADDED: model omitted %d required closing line(s) for %r",
                len(added), question[:80],
            )

        # ---- 5. Verify citations ----------------------------------------
        citations = verify_citations(answer_text, context.blocks)
        if citations.invalid_numbers:
            logger.warning(
                "Hallucinated citation(s) %s not present in the %d context blocks.",
                citations.invalid_numbers, len(context.blocks),
            )


        # ---- 6. Verify the answer against the blocks it cites ------------
        # Part 4's failure policy: regenerate once with the unsupported
        # claims fed back, and withhold the prose rather than show something
        # that could not be verified. Sentences are never edited or removed.
        # The guard's note is APPENDED, never substituted: it is the system
        # telling the reader the documentation is silent on a named factor,
        # which a reader has to be able to tell apart from the documents
        # saying no.
        if coverage.note and coverage.note not in answer_text:
            answer_text = (
                answer_text.rstrip() + "\n\n" + coverage.note + "\n"
            )

        answer_text, verification, outcome, withheld = self._verify_answer(
            question, answer_text, context, system_prompt, user_prompt, timings,
            sections_included or list(context_tiers(context)),
        )
        if outcome == "withheld":
            citations = None
            # The notice IS the answer the reader gets, with every closing
            # line the context requires. It used to travel in `error` beside
            # an empty answer, and the service reported it as a rate limit.
            answer_text = self.withheld_answer_text(list(context_tiers(context)))

        return RAGAnswer(
            question=question,
            answer=answer_text,
            factor_coverage=coverage.summary(),
            retrieved=retrieved,
            context=context,
            citations=citations,
            provider=response.provider,
            model=response.model,
            generated=outcome != "withheld",
            error=(WITHHELD_ERROR if outcome == "withheld" else None),
            sections_included=sections_included,
            tier_scores=dict(selection.tier_scores) if selection else {},
            rejected_tiers=dict(selection.rejected_tiers) if selection else {},
            disclaimers_added=added,
            disclaimers_normalized=normalized,
            verification=verification.summary(),
            verification_outcome=outcome,
            withheld_answer=withheld,
            timings=timings,
        )

    # ----------------------------------------------------- decomposed path
    def _answer_decomposed(
        self,
        question: str,
        decomposition: Decomposition,
        use_reranker: bool | None,
        timings: dict[str, float],
    ) -> RAGAnswer:
        """Retrieve once per sub-question, merge, then answer as usual.

        STEP 2 OF THE LAYER. Note what this method does NOT do: it does not
        touch retrieval logic, scoring, fusion, reranking or the gate. It calls
        the same two functions the single-pass path calls -
        `retrieve_hybrid` then `select_by_tier` - once per sub-question. The
        number of calls is fixed by the split, and every call is identical in
        kind to the one a single question would have made.
        """
        started = time.perf_counter()
        global_threshold = (
            self.config.pool_floor
            if self.config.use_relative_gate
            else self.config.relevance_threshold
        )

        # ---- The answer-at-all decision is made on the WHOLE question ----
        # Decomposition decides WHICH chunks reach the prompt. It must never
        # decide WHETHER to answer. Found by measurement, not anticipated:
        # letting the gate run only per sub-question dropped code-level
        # refusals on the unanswerable set from 4/7 to 3/7. q48
        #
        #   "Which vaccines are recommended for COVID-19 and how many doses
        #    are needed?"
        #
        # is refused as a whole, but its first clause alone matches the Vaccine
        # article well enough to clear the floor - and one passing sub-question
        # was enough to let the whole question through.
        #
        # Two reasons this is structural rather than a threshold to re-tune:
        #   1. N sub-questions give the gate N chances to pass instead of one.
        #   2. POOL_FLOOR was calibrated on whole questions. Short single-intent
        #      queries score systematically higher on a cross-encoder, so the
        #      same floor is looser for them.
        # So the whole question is scored once, against the calibrated floor,
        # exactly as the single-pass path would. Refusal behaviour is therefore
        # identical to the single-pass path BY CONSTRUCTION. Cost: one extra
        # retrieval pass, paid only by multi-intent questions.
        whole = self.retriever.retrieve_hybrid(
            question, top_k=self.config.rerank_candidates, use_reranker=use_reranker
        )
        whole_score = self._top_relevance_score(whole)
        if (
            self.config.use_relevance_gate
            and whole_score is not None
            and whole_score < global_threshold
        ):
            timings["retrieval_ms"] = (time.perf_counter() - started) * 1000.0
            logger.warning(
                "RELEVANCE_GATE_TRIGGERED: whole-question top score %.3f < %.3f "
                "for decomposed question %r; sub-questions not retrieved.",
                whole_score, global_threshold, question[:100],
            )
            return RAGAnswer(
                question=question,
                answer=self._gate_refusal_text(
                    whole[: self.config.final_top_k], whole_score, global_threshold
                ),
                retrieved=[],
                context=build_context([], self.config),
                citations=None,
                provider=self.provider.name,
                model=self.provider.model,
                generated=False,
                error="relevance_gate",
                gate_score=whole_score,
                decomposition=decomposition,
                timings=timings,
            )

        sub_retrievals: list[SubRetrieval] = []

        for sub in decomposition.sub_questions:
            retrieved = self.retriever.retrieve_hybrid(
                sub.query,
                top_k=self.config.rerank_candidates,
                use_reranker=use_reranker,
            )
            selection = select_by_tier(retrieved, self.config) if retrieved else None
            top_score = self._top_relevance_score(retrieved)

            # The floor also applies per sub-question, as a FILTER rather than a
            # vote: a sub-question whose own best passage is junk contributes
            # nothing to the merge. It cannot make the question answerable -
            # that was settled above, on the whole question.
            gated_out = bool(
                self.config.use_relevance_gate
                and top_score is not None
                and top_score < global_threshold
            )
            if gated_out:
                logger.info(
                    "SUBQUESTION_GATED: %s top score %.2f < %.2f for %r",
                    sub.label, top_score, global_threshold, sub.query[:70],
                )

            selected = [] if (gated_out or selection is None) else list(selection.selected)
            if decomposition.is_factor_mode and selected:
                # A question about one cancer never takes another cancer's
                # PDQ text into its context (see keep_anchor_documents).
                selected, off_cancer = keep_anchor_documents(selected, decomposition.factors)
                if off_cancer:
                    logger.info(
                        "FACTOR_OFF_CANCER_DROPPED: %s dropped %s",
                        sub.label, sorted({i.chunk.document_id for i in off_cancer}),
                    )

            sub_retrievals.append(
                SubRetrieval(
                    sub_question=sub,
                    selected=selected,
                    sections_included=list(selection.sections_included) if selection else [],
                    tier_scores=dict(selection.tier_scores) if selection else {},
                    rejected_tiers=dict(selection.rejected_tiers) if selection else {},
                    top_score=top_score,
                    gated_out=gated_out,
                )
            )

        merged: MergedRetrieval = merge_sub_retrievals(sub_retrievals, self.config)
        timings["retrieval_ms"] = (time.perf_counter() - started) * 1000.0
        timings["sub_questions"] = float(len(decomposition.sub_questions))

        best_overall = max(
            (s.top_score for s in sub_retrievals if s.top_score is not None),
            default=None,
        )

        # Every sub-question was gated out or empty. Refuse with the same
        # structured text the single-pass path uses, so a decomposed refusal is
        # not a new and differently-shaped failure mode.
        if merged.is_empty:
            threshold = (
                self.config.pool_floor if self.config.use_relative_gate
                else self.config.tier_relevance_threshold
            )
            logger.warning(
                "RELEVANCE_GATE_TRIGGERED: all %d sub-question(s) rejected "
                "(best score %s) for question %r",
                len(sub_retrievals),
                f"{best_overall:.3f}" if best_overall is not None else "n/a",
                question[:100],
            )
            return RAGAnswer(
                question=question,
                answer=(
                    self._gate_refusal_text([], best_overall, threshold)
                    if best_overall is not None
                    else f"{INSUFFICIENT_CONTEXT_MESSAGE}\n\nNo passages in the "
                         "knowledge base matched any part of this question."
                ),
                retrieved=[],
                context=build_context([], self.config),
                citations=None,
                provider=self.provider.name,
                model=self.provider.model,
                generated=False,
                error="relevance_gate",
                gate_score=best_overall,
                tier_scores=dict(merged.tier_scores),
                rejected_tiers=dict(merged.rejected_tiers),
                decomposition=decomposition,
                sub_retrievals=sub_retrievals,
                timings=timings,
            )

        context = build_context(merged.selected, self.config, merged.chunk_sources)
        sections_included = list(merged.sections_included)

        # ---- Generate ----------------------------------------------------
        started = time.perf_counter()
        several: dict[int, list[str]] = {}
        if decomposition.is_factor_mode:
            # Which blocks mention two or more factors is decided HERE, in code,
            # and handed to the model as the only admissible evidence for the
            # connections section. Every factor gets a section, including one
            # whose own retrieval found nothing - its section then says so,
            # rather than the factor silently disappearing from the answer.
            several = blocks_mentioning_several(context.blocks, decomposition.factors)
            system_prompt = FACTOR_SYSTEM_PROMPT
            user_prompt = build_factor_user_prompt(
                question, context.text,
                [s.text for s in decomposition.sub_questions], several,
            )
        else:
            system_prompt = MULTI_TIER_SYSTEM_PROMPT
            user_prompt = build_multi_tier_user_prompt(
                question,
                context.text,
                sections_included,
                sub_questions=[s.sub_question.text for s in merged.contributing],
            )
        response: LLMResponse = self.provider.generate(system_prompt, user_prompt)
        timings["generation_ms"] = (time.perf_counter() - started) * 1000.0
        logger.info(
            "Generation via %s/%s: ok=%s, %.0f ms (%d sub-questions, %d context blocks)",
            response.provider, response.model, response.ok,
            timings["generation_ms"], len(decomposition.sub_questions),
            len(context.blocks),
        )

        if not response.ok or not response.text:
            logger.warning("Falling back to retrieval-only: %s", response.error)
            return RAGAnswer(
                question=question,
                answer="",
                retrieved=merged.selected,
                context=context,
                citations=None,
                provider=response.provider,
                model=response.model,
                generated=False,
                error=response.error or "empty response from provider",
                sections_included=sections_included,
                tier_scores=dict(merged.tier_scores),
                rejected_tiers=dict(merged.rejected_tiers),
                decomposition=decomposition,
                sub_retrievals=sub_retrievals,
                chunk_sources=dict(merged.chunk_sources),
                timings=timings,
            )

        # Normalise the system's own closing lines FIRST (repeats, a copy cut
        # off by the token limit, a section holding only a line), so the
        # exact-match enforcement below does not append a full copy beside a
        # fragment. Recorded on the answer object, never silent.
        response_text, normalized = self._normalize_closing_lines(response.text)
        answer_text, added = self._ensure_disclaimers(
            response_text, sections_included or list(context_tiers(context))
        )
        if normalized:
            logger.info("CLOSING_LINES_NORMALIZED for %r: %s", question[:70],
                        "; ".join(normalized))
        if added:
            logger.info(
                "DISCLAIMER_ADDED: model omitted %d required closing line(s) for %r",
                len(added), question[:80],
            )

        citations = verify_citations(answer_text, context.blocks)
        if citations.invalid_numbers:
            logger.warning(
                "Hallucinated citation(s) %s not present in the %d context blocks.",
                citations.invalid_numbers, len(context.blocks),
            )

        factor_check = None
        if decomposition.is_factor_mode:
            factor_check = check_connections(answer_text, several)
            if not factor_check["compliant"]:
                logger.warning(
                    "FACTOR_CONNECTION_NONCOMPLIANT: %s (allowed blocks %s) for %r",
                    factor_check, sorted(several), question[:80],
                )


        # ---- 6. Verify the answer against the blocks it cites ------------
        # Part 4's failure policy: regenerate once with the unsupported
        # claims fed back, and withhold the prose rather than show something
        # that could not be verified. Sentences are never edited or removed.
        answer_text, verification, outcome, withheld = self._verify_answer(
            question, answer_text, context, system_prompt, user_prompt, timings,
            sections_included or list(context_tiers(context)),
        )
        if outcome == "withheld":
            citations = None
            # The notice IS the answer the reader gets, with every closing
            # line the context requires. It used to travel in `error` beside
            # an empty answer, and the service reported it as a rate limit.
            answer_text = self.withheld_answer_text(list(context_tiers(context)))

        return RAGAnswer(
            question=question,
            answer=answer_text,
            factor_combination_blocks=dict(several),
            factor_check=factor_check,
            retrieved=merged.selected,
            context=context,
            citations=citations,
            provider=response.provider,
            model=response.model,
            generated=outcome != "withheld",
            error=(WITHHELD_ERROR if outcome == "withheld" else None),
            verification=verification.summary(),
            verification_outcome=outcome,
            withheld_answer=withheld,
            sections_included=sections_included,
            tier_scores=dict(merged.tier_scores),
            rejected_tiers=dict(merged.rejected_tiers),
            disclaimers_added=added,
            disclaimers_normalized=normalized,
            decomposition=decomposition,
            sub_retrievals=sub_retrievals,
            chunk_sources=dict(merged.chunk_sources),
            timings=timings,
        )

    # --------------------------------------------------------- safety lines
    def _verify_answer(
        self,
        question: str,
        answer_text: str,
        context,
        system_prompt: str,
        user_prompt: str,
        timings: dict[str, float],
        tiers: list[str] | None = None,
    ) -> tuple[str, VerificationReport, str, str]:
        """Part 4's failure policy. Returns (text, report, outcome, withheld).

        The three outcomes are distinguishable on purpose. `passed` means the
        first draft was verifiable; `regenerated` means it was not and the
        second was; `withheld` means neither was, and the prose is not being
        shown. A single "verified: true/false" would hide the middle case,
        which is the one that says most about the prompt.
        """
        if not CONFIG.verify_answers:
            return answer_text, VerificationReport(), "not_run", ""

        if self_correction_active():
            return self._correct_answer(
                question, answer_text, context, system_prompt, user_prompt,
                timings,
            )

        started = time.perf_counter()
        report = verify_answer(
            answer_text, context.blocks, question=question,
            support_floor=CONFIG.verify_support_floor,
        )
        if report.passed:
            timings["verification_ms"] = (time.perf_counter() - started) * 1000.0
            return answer_text, report, "passed", ""

        logger.warning(
            "VERIFIER: %d blocking finding(s) on first draft for %r: %s",
            len(report.blocking), question[:70],
            ", ".join(sorted({f.check for f in report.blocking})),
        )

        if CONFIG.verify_regenerate_once:
            # ONCE. Feeding the specific tokens back, because "be more
            # careful" is not actionable and makes a model drop content
            # rather than ground it.
            retry_prompt = user_prompt + "\n\n" + regeneration_note(report)
            retry = self.provider.generate(system_prompt, retry_prompt)
            if retry.ok and retry.text:
                retry_text, _ = self._normalize_closing_lines(retry.text)
                # The first draft's tiers: a section with no blocks still
                # obliges its closing line.
                second_text, _ = self._ensure_disclaimers(
                    retry_text, tiers or list(context_tiers(context)))
                second = verify_answer(
                    second_text, context.blocks, question=question,
                    support_floor=CONFIG.verify_support_floor,
                )
                timings["verification_ms"] = (
                    time.perf_counter() - started) * 1000.0
                if second.passed:
                    logger.info("VERIFIER: second draft verified for %r",
                                question[:70])
                    return second_text, second, "regenerated", ""
                report = second
                answer_text = second_text
            else:
                logger.warning("VERIFIER: regeneration failed (%s); keeping "
                               "the first draft for the withholding decision",
                               retry.error)

        timings["verification_ms"] = (time.perf_counter() - started) * 1000.0
        if not CONFIG.verify_withhold_on_failure:
            # Measurement mode: the caller wants the unverified draft AND the
            # report, which is the only way to count how often the model
            # hallucinates rather than how often it is caught.
            return answer_text, report, "failed_not_withheld", ""

        logger.warning(
            "VERIFIER: withholding generated prose for %r (%d blocking)",
            question[:70], len(report.blocking),
        )
        return "", report, "withheld", answer_text

    def _correct_answer(
        self,
        question: str,
        answer_text: str,
        context,
        system_prompt: str,
        user_prompt: str,
        timings: dict[str, float],
    ) -> tuple[str, VerificationReport, str, str]:
        """Run the bounded correction loop. See src/self_correction.py.

        The loop is handed a `retrieve` callable rather than the pipeline, so
        it never reaches into retrieval itself: the callable runs the EXISTING
        retrieval unmodified and returns blocks that already cleared the
        existing gate.
        """
        from .self_correction import correct_answer

        started = time.perf_counter()
        remaining = max(
            0,
            CONFIG.self_correction_calls_per_session - self._correction_calls_used,
        )
        budget = min(CONFIG.self_correction_calls_per_answer, remaining)

        result = correct_answer(
            question=question,
            answer_text=answer_text,
            blocks=context.blocks,
            provider=self.provider,
            support_floor=CONFIG.verify_support_floor,
            retrieve=lambda claim: self._retrieve_for_claim(claim, context),
            call_budget=budget,
            # Invariant 7: a correction may not subtract an enforced line.
            required_lines=tuple(TIER_DISCLAIMERS.values()),
        )
        self._correction_calls_used += result.llm_calls
        timings["correction_ms"] = (time.perf_counter() - started) * 1000.0

        report = result.final_report or VerificationReport()
        # The loop's record is merged into the verifier summary, which is the
        # shape the contract specifies.
        summary = report.summary()
        summary.update(result.summary())
        report.loop_summary = summary  # type: ignore[attr-defined]

        if result.outcome in ("withheld",):
            return "", report, "withheld", result.text
        return result.text, report, result.outcome, ""

    def _factor_guard(self, question: str, retrieved: list, context):
        """Part 3. Returns (coverage, retrieved, context), possibly extended.

        Detection runs against the blocks the model would actually see.
        Recovery re-runs the EXISTING retrieval for the missing factor and
        rebuilds the context through `build_context`, so the dedupe, the
        budget and the position reordering all still apply - a block list
        appended by hand would bypass them and produce a context no other
        path can.
        """
        from .context_builder import build_context
        from .self_correction import check_factor_coverage

        coverage, _ = check_factor_coverage(question, context.blocks, retrieve=None)
        if not coverage.missing:
            return coverage, retrieved, context

        known = {item.chunk.chunk_id for item in retrieved}
        gained = False
        for label in list(coverage.missing):
            if coverage.retrievals >= 1:
                break
            coverage.retrievals += 1
            extra = self._retrieve_items_for(label)
            added = [item for item in extra if item.chunk.chunk_id not in known]
            if not added:
                continue
            retrieved = list(retrieved) + added
            known.update(item.chunk.chunk_id for item in added)
            gained = True

        if gained:
            context = build_context(retrieved)

        # Re-check against the context that will actually be used.
        coverage, _ = check_factor_coverage(question, context.blocks, retrieve=None)
        from .self_correction import _uncovered_note

        coverage.still_missing = list(coverage.missing)
        coverage.note = _uncovered_note(coverage.still_missing)
        if coverage.fired:
            logger.info(
                "FACTOR_GUARD: named=%s covered=%s still_missing=%s",
                coverage.named, coverage.covered, coverage.still_missing,
            )
        return coverage, retrieved, context

    def _retrieve_items_for(self, query: str) -> list:
        """Retrieved chunks for a factor, through the existing pipeline.

        Only returned when the EXISTING gate would admit them: a guard may not
        lower the bar the normal path applies.
        """
        try:
            method = "hybrid_rerank" if CONFIG.use_reranker else "hybrid"
            retrieved = self.retriever.retrieve(
                query, method=method, top_k=CONFIG.final_top_k
            )
        except Exception as exc:  # noqa: BLE001 - reported, never fatal
            logger.warning("factor retrieval failed for %r: %s", query[:60], exc)
            return []
        if not retrieved:
            return []
        gate = self._top_relevance_score(retrieved)
        if gate is not None and gate < CONFIG.pool_floor:
            logger.info("factor retrieval for %r did not clear the gate "
                        "(%.2f < %.2f)", query[:50], gate, CONFIG.pool_floor)
            return []
        return retrieved

    def _retrieve_for_claim(self, claim: str, context) -> list:
        """ONE targeted re-retrieval, through the existing pipeline unmodified.

        Returns only blocks that cleared the EXISTING gate, numbered by the
        caller. Nothing here changes retrieval, fusion, reranking or the gate -
        the claim text is simply used as a query.
        """
        from .context_builder import build_context

        try:
            # The SAME call the normal path makes, with the claim as the
            # query. Nothing about retrieval, fusion, reranking or the gate
            # changes - that is the whole of invariant "do not change
            # retrieval" for this feature.
            method = "hybrid_rerank" if CONFIG.use_reranker else "hybrid"
            retrieved = self.retriever.retrieve(
                claim, method=method, top_k=CONFIG.final_top_k
            )
        except Exception as exc:  # noqa: BLE001 - reported, never fatal
            logger.warning("targeted re-retrieval failed for %r: %s",
                           claim[:60], exc)
            return []
        if not retrieved:
            return []
        gate = self._top_relevance_score(retrieved)
        if gate is not None and gate < CONFIG.pool_floor:
            # The existing gate refused it. A correction may not lower the bar
            # that the normal path applies.
            logger.info("re-retrieval for %r did not clear the gate (%.2f < %.2f)",
                        claim[:50], gate, CONFIG.pool_floor)
            return []
        return build_context(retrieved).blocks

    @staticmethod
    def _normalize_closing_lines(text: str) -> tuple[str, list[str]]:
        """See src/closing_lines.py. Returns (text, notes)."""
        from .closing_lines import normalize

        return normalize(text, list(dict.fromkeys(TIER_DISCLAIMERS.values())))

    @classmethod
    def withheld_answer_text(cls, tiers: list[str]) -> str:
        """What a reader is shown when the verifier withholds an answer.

        The notice once, then the closing lines the tiers in the context
        require. The disclaimers are not optional because the prose is gone:
        the retrieved passages are still shown beneath, and they are what the
        lines are about.
        """
        text, _ = cls._ensure_disclaimers(WITHHELD_NOTICE, tiers)
        return text

    @staticmethod
    def _ensure_disclaimers(text: str, tiers: list[str]) -> tuple[str, list[str]]:
        """Append any required closing line the model left out.

        Returns the answer and the list of lines that had to be added. Order
        follows TIER_DISCLAIMERS so a two-domain answer always ends medical
        line first, whichever line was missing.
        """
        required: list[str] = []
        for tier, line in TIER_DISCLAIMERS.items():
            if tier in tiers and line not in required:
                required.append(line)

        missing = [line for line in required if line not in text]
        if not missing:
            return text, []
        return text.rstrip() + "\n\n" + "\n".join(missing) + "\n", missing

    # ----------------------------------------------------------- gate helpers
    @staticmethod
    def _top_relevance_score(retrieved: list) -> float | None:
        """Cross-encoder score of the best chunk, or None if not reranked.

        The gate is meaningful only on reranker logits. Fused RRF scores are
        ~0.03 for everything and carry no absolute meaning, so gating on them
        would be arbitrary; with USE_RERANKER=false the gate stands down.
        """
        if not retrieved:
            return None
        top = retrieved[0]
        return None if top.rerank_score is None else float(top.rerank_score)

    def _gate_refusal_text(
        self, retrieved: list, score: float, threshold: float | None = None
    ) -> str:
        """Structured refusal written by code, not by the model."""
        topics = []
        for item in retrieved[:3]:
            # The DISPLAY label. The raw key ("research_literature") is a
            # folder name, and the verifier's leakage check flags it.
            tier = TIER_DISPLAY_LABELS.get(
                item.chunk.source_tier, "source document")
            label = f"{item.chunk.title} ({tier})"
            if label not in topics:
                topics.append(label)
        covered = "; ".join(topics) if topics else "nothing closely related"
        return (
            f"{INSUFFICIENT_CONTEXT_MESSAGE}\n\n"
            "The retrieval stage ran normally, but the best passage it found "
            f"scored {score:.2f}, below the configured relevance threshold of "
            f"{(self.config.relevance_threshold if threshold is None else threshold):.2f}. "
            "Rather than ask the model "
            "to answer from weak context, the pipeline declined here.\n\n"
            f"Nearest material in the knowledge base: {covered}.\n"
            "Try rephrasing using the vocabulary the documents use, or ask "
            "about a topic that is in scope."
        )

    # ------------------------------------------------------------------ info
    def describe(self) -> str:
        return (
            f"  chunks indexed    : {self.retriever.chunk_count}\n"
            f"  llm provider      : {self.provider.name} ({self.provider.model})\n"
            f"  reranker enabled  : {self.config.use_reranker}"
        )
