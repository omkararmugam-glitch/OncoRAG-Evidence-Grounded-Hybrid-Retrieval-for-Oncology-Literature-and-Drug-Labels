"""
Central configuration for DomainRAG.

Every tunable number in this project lives here. Nothing else in the codebase
should contain a magic number for chunk sizes, top-k values, model names or
fusion constants. Every value can be overridden from the environment (or a
`.env` file) so the pipeline can be re-tuned without touching code.
"""

from __future__ import annotations

import os
import sys
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv

# Load .env from the project root (the parent of src/) if it exists.
PROJECT_ROOT = Path(__file__).resolve().parent.parent
load_dotenv(PROJECT_ROOT / ".env")


# --------------------------------------------------------------------------
# Small typed helpers for reading environment overrides
# --------------------------------------------------------------------------
def _env_str(key: str, default: str) -> str:
    value = os.getenv(key)
    return value if value not in (None, "") else default


def _env_int(key: str, default: int) -> int:
    raw = os.getenv(key)
    if raw in (None, ""):
        return default
    try:
        return int(raw)
    except ValueError:
        raise ValueError(f"Environment variable {key}={raw!r} is not a valid integer")


def _env_float(key: str, default: float) -> float:
    raw = os.getenv(key)
    if raw in (None, ""):
        return default
    try:
        return float(raw)
    except ValueError:
        raise ValueError(f"Environment variable {key}={raw!r} is not a valid float")


def _resolve(raw: str) -> Path:
    path = Path(raw)
    return path if path.is_absolute() else PROJECT_ROOT / path


def _env_path(key: str, default: Path) -> Path:
    raw = os.getenv(key)
    return _resolve(raw) if raw not in (None, "") else default


def _env_bool(key: str, default: bool) -> bool:
    raw = os.getenv(key)
    if raw in (None, ""):
        return default
    return raw.strip().lower() in {"1", "true", "yes", "y", "on"}


@dataclass(frozen=True)
class Config:
    """Immutable snapshot of all settings, resolved at import time."""

    # ---------------- Paths ----------------
    project_root: Path = PROJECT_ROOT
    documents_dir: Path = field(
        default_factory=lambda: _env_path("DOCUMENTS_DIR", PROJECT_ROOT / "data" / "documents")
    )
    index_dir: Path = field(
        default_factory=lambda: _env_path("INDEX_DIR", PROJECT_ROOT / "data" / "indexes")
    )
    # A folder under documents_dir with this name is NEVER ingested as a tier.
    # It holds retired corpora - the general-medical v1 set and the legal tiers -
    # kept intact so their results stay reproducible. Excluded by name, not by
    # relying on the tier glob happening not to recurse into it.
    archive_dir_name: str = "archived"
    # Extra corpus roots, each laid out like documents_dir (<root>/<tier>/*.md),
    # ingested IN ADDITION to the default corpus. This is how an archived set is
    # rebuilt on purpose, e.g. the cross-domain leakage demo:
    #   EXTRA_DOCUMENT_DIRS=data/documents/archived/legal_v1
    #   INDEX_DIR=data/indexes_crossdomain  python scripts/build_index.py
    # Comma-separated; relative paths resolve against the project root.
    extra_document_dirs: tuple = field(
        default_factory=lambda: tuple(
            _resolve(p.strip())
            for p in os.getenv("EXTRA_DOCUMENT_DIRS", "").split(",")
            if p.strip()
        )
    )
    eval_dataset_path: Path = field(
        default_factory=lambda: PROJECT_ROOT / "evaluation" / "eval_dataset.json"
    )

    # Index artefact filenames. FAISS vectors and the parallel metadata list are
    # written/read as a set — they must never drift apart (see vector_index.py).
    # ---------------- Dense vector backend ----------------
    # FAISS IndexFlatIP is the default and the only backend any published
    # measurement in evaluation/results/ was taken on. Qdrant is available and
    # measured (see evaluation/results/vector_backend.md), and is NOT the
    # default: FAISS flat meets its search budget at this corpus size, and an
    # exact index has no recall to trade away.
    vector_backend: str = field(
        default_factory=lambda: _env_str("VECTOR_BACKEND", "faiss").strip().lower()
    )
    qdrant_url: str = field(
        default_factory=lambda: _env_str("QDRANT_URL", "http://localhost:6333")
    )
    qdrant_collection: str = field(
        default_factory=lambda: _env_str("QDRANT_COLLECTION", "clinicalrag_chunks")
    )

    faiss_index_file: str = "faiss.index"
    metadata_file: str = "chunk_metadata.json"
    bm25_file: str = "bm25.pkl"
    manifest_file: str = "ingestion_manifest.json"

    # ---------------- Chunking ----------------
    # Sizes are in *tokens* (approximated by whitespace words, see chunking.py),
    # not characters, so they stay meaningful across the embedding model's limit.
    chunk_size_tokens: int = field(default_factory=lambda: _env_int("CHUNK_SIZE_TOKENS", 220))
    chunk_overlap_tokens: int = field(default_factory=lambda: _env_int("CHUNK_OVERLAP_TOKENS", 40))
    # A section shorter than this is merged into the next one instead of
    # becoming a near-useless 8-word chunk of its own.
    min_chunk_tokens: int = field(default_factory=lambda: _env_int("MIN_CHUNK_TOKENS", 25))

    # ---------------- Models ----------------
    embedding_model: str = field(
        default_factory=lambda: _env_str("EMBEDDING_MODEL", "sentence-transformers/all-MiniLM-L6-v2")
    )
    cross_encoder_model: str = field(
        default_factory=lambda: _env_str("CROSS_ENCODER_MODEL", "cross-encoder/ms-marco-MiniLM-L-6-v2")
    )
    embedding_batch_size: int = field(default_factory=lambda: _env_int("EMBEDDING_BATCH_SIZE", 32))

    # ---------------- Retrieval ----------------
    vector_top_k: int = field(default_factory=lambda: _env_int("VECTOR_TOP_K", 20))
    bm25_top_k: int = field(default_factory=lambda: _env_int("BM25_TOP_K", 20))
    # How many fused candidates survive RRF and go on to the cross-encoder.
    # Cross-encoders score one (query, document) pair at a time, so this is the
    # single biggest lever on query latency — keep it small.
    rerank_candidates: int = field(default_factory=lambda: _env_int("RERANK_CANDIDATES", 18))
    # How many chunks end up in the LLM prompt.
    final_top_k: int = field(default_factory=lambda: _env_int("FINAL_TOP_K", 5))
    # RRF smoothing constant. 60 is the value from the original Cormack et al.
    # (2009) paper; larger values flatten the contribution of top ranks.
    rrf_k: int = field(default_factory=lambda: _env_int("RRF_K", 60))
    # Fusion strategy: "rrf" (rank-based, default) or "convex" (weighted sum of
    # min-max normalized scores). RRF stays the default; convex exists so the
    # choice can be measured rather than asserted. See src/rrf.py.
    fusion_method: str = field(
        default_factory=lambda: _env_str("FUSION_METHOD", "rrf").lower()
    )
    # Weight on the DENSE retriever for convex fusion. 1.0 = dense only,
    # 0.0 = BM25 only, 0.5 = equal.
    convex_alpha: float = field(
        default_factory=lambda: _env_float("CONVEX_ALPHA", 0.5)
    )
    use_reranker: bool = field(default_factory=lambda: _env_bool("USE_RERANKER", True))
    # "base" (shipped) or "finetuned" (opt-in, evaluation/reranker/plan.md). It changes order only.
    reranker: str = field(default_factory=lambda: _env_str("RERANKER", "base").lower())
    reranker_finetuned_dir: Path = field(
        default_factory=lambda: _env_path("RERANKER_FINETUNED_DIR", PROJECT_ROOT / "data" / "reranker" / "model"))

    # ---------- Answer fidelity verification (the anti-hallucination layer) --
    # Runs in code after generation, on every answer. See src/answer_verifier.py
    # for what each check asks. These are configurable because the right
    # setting differs between a demo and a measurement run: an evaluation that
    # needs to count how often the model hallucinates must see the UNVERIFIED
    # draft, so it sets verify_withhold_on_failure=False and reads the report.
    verify_answers: bool = field(
        default_factory=lambda: _env_bool("VERIFY_ANSWERS", True))
    # ONCE, not until it passes. A loop that retries until the checker is
    # satisfied optimises the answer for the checker, and the checker is a
    # heuristic that a reworded wrong answer can satisfy.
    verify_regenerate_once: bool = field(
        default_factory=lambda: _env_bool("VERIFY_REGENERATE_ONCE", True))
    verify_withhold_on_failure: bool = field(
        default_factory=lambda: _env_bool("VERIFY_WITHHOLD_ON_FAILURE", True))
    # Content-word overlap below which a sentence is recorded as unverified.
    # Calibrated against hand-labelled sentences, not chosen; `unverified`
    # never blocks an answer, so this threshold cannot withhold anything.
    verify_support_floor: float = field(
        default_factory=lambda: _env_float("VERIFY_SUPPORT_FLOOR", 0.28))

    # ---------- Self-correction loop ----------------------------------------
    # OFF BY DEFAULT, and that is a decision rather than caution. The loop
    # ships only if it measurably lowers the unsupported-claim rate without a
    # false-correction rate above 5%; defaulting it on before that is measured
    # would be shipping on hope. It also makes the A/B free: off is the
    # verifier-plus-withhold arm, on is the correction arm, same questions
    # through the same code.
    self_correction: bool = field(
        default_factory=lambda: _env_bool("SELF_CORRECTION", False))
    # Two budgets, because they fail differently: one answer looping is a bug,
    # a session draining the daily free tier is a capacity problem.
    self_correction_calls_per_answer: int = field(
        default_factory=lambda: _env_int("SELF_CORRECTION_CALLS_PER_ANSWER", 3))
    self_correction_calls_per_session: int = field(
        default_factory=lambda: _env_int("SELF_CORRECTION_CALLS_PER_SESSION", 60))
    # Seconds between correction calls, for the free tier.
    self_correction_delay: float = field(
        default_factory=lambda: _env_float("SELF_CORRECTION_DELAY", 0.0))

    # ---------- Section boost for treatment-seeking questions ----------
    # DIAGNOSED FIX, not a hunch. On the multi-part question
    #   "What is hypertension, why does it increase the risk of heart problems,
    #    what medication is typically used to manage it, and is it connected to
    #    stroke risk?"
    # the LISINOPRIL "Indications and Usage" chunk - which literally says
    # "indicated for hypertension" - was retrieved fine (dense rank 11, BM25
    # rank 9, fused rank 7) but the cross-encoder scored it -4.77, BELOW that
    # same document's "Drug Interactions" chunk at -3.81, and below the tier
    # threshold, so it never reached the prompt.
    #
    # The cross-encoder is not blind to Indications chunks in general. Asked the
    # single-intent question "What medication is used to treat hypertension?" it
    # scores that same chunk +3.77 and beats Drug Interactions by 6.2 points.
    # The failure is specific to MULTI-INTENT questions: a cross-encoder scores
    # whole-query against whole-passage, so a passage that partially matches
    # four sub-questions outscores one that answers a single sub-question
    # exactly. Bundling four asks dilutes the signal for the precise answer.
    #
    # The boost is therefore deliberately narrow: it applies only to sections
    # that ARE the direct answer to a treatment question, only when the question
    # actually asks for a treatment, and only when the chunk shares a content
    # word with the question. Every application is logged.
    # DEFAULT NOW FALSE. The boost was a workaround for weak clinical_reference
    # retrieval; contextual chunk prefixing (see Chunk.indexed_text) addresses
    # the cause instead. Kept as an optional legacy toggle so the two can be
    # compared, but the system must not depend on it being on.
    use_section_boost: bool = field(
        default_factory=lambda: _env_bool("USE_SECTION_BOOST", False)
    )
    # Whether the cross-encoder scores the contextually-prefixed text or the
    # bare body. True keeps the reranker consistent with the other retrievers.
    rerank_on_indexed_text: bool = field(
        default_factory=lambda: _env_bool("RERANK_ON_INDEXED_TEXT", True)
    )
    # +2.0 lifts the observed case (-4.77) to -2.77, clearing the -3.0 tier
    # threshold and overtaking the Drug Interactions chunk at -3.81. Small
    # enough that it cannot promote a chunk the cross-encoder scored very low.
    section_boost: float = field(
        default_factory=lambda: _env_float("SECTION_BOOST", 2.0)
    )

    # ---------------- Context building ----------------
    max_context_chars: int = field(default_factory=lambda: _env_int("MAX_CONTEXT_CHARS", 8000))
    # Jaccard similarity above which two retrieved chunks are treated as
    # near-duplicates and the lower-ranked one is dropped.
    dedupe_threshold: float = field(default_factory=lambda: _env_float("DEDUPE_THRESHOLD", 0.85))
    # How the final chunks are ORDERED inside the prompt.
    #   "reranked"     - strongest chunks at both ends, weakest in the middle,
    #                    countering the "Lost in the Middle" position effect.
    #   "score_sorted" - plain best-first. Kept so the two can be compared.
    context_ordering: str = field(
        default_factory=lambda: _env_str("CONTEXT_ORDERING", "reranked").lower()
    )

    # ---------------- Relevance gate (Corrective-RAG style) ----------------
    # If the TOP reranked chunk scores below this, the pipeline refuses in code
    # rather than asking the LLM to notice that its context is weak.
    # Cross-encoder outputs are raw logits, roughly -11..+11 for this model.
    #
    # HOW TO TUNE THIS, with the measured curve on this corpus
    # (59 answerable / 7 unanswerable questions, scripts/evaluate.py data):
    #
    #   threshold   blocks answerable   catches unanswerable
    #      -6.0          0 (0%)              3 (43%)   <- default
    #      -4.0          0 (0%)              3 (43%)   empirical max-safe value
    #      -3.0          1 (2%)              4 (57%)
    #      -2.0          3 (5%)              5 (71%)
    #      -1.0          6 (10%)             6 (86%)
    #
    # The two groups OVERLAP (worst answerable -3.58, best unanswerable +0.68),
    # so no threshold is clean. -6.0 is chosen deliberately conservative: it
    # never blocks an answerable question, leaves margin for unseen queries, and
    # still catches the three most clearly out-of-scope ones. Anything above
    # -3.0 starts refusing questions the corpus can genuinely answer.
    #
    # The gate is a SECOND line of defence, not the primary one - the remaining
    # 57% of unanswerable questions are caught by the grounding prompt instead,
    # which is why both layers exist. Raise toward -3.0 if a false answer costs
    # more than a false refusal in your setting.
    relevance_threshold: float = field(
        default_factory=lambda: _env_float("RELEVANCE_THRESHOLD", -6.0)
    )
    use_relevance_gate: bool = field(
        default_factory=lambda: _env_bool("USE_RELEVANCE_GATE", True)
    )

    # ---------------- Multi-tier sectioned answers ----------------
    # When more than one source_tier has gate-passing chunks, the answer is
    # split into labelled sections per tier instead of one blended paragraph.
    #
    # WHY TIER-AWARE SELECTION IS NEEDED. The cross-encoder ranks globally, so
    # the single strongest tier monopolises the top-k: measured on
    # "What is Type 2 diabetes and what medications treat it?", the top 5 are
    # 5/5 patient_facing, and clinical_reference does not appear until rank 8.
    # Simply filtering the top 5 by tier would therefore produce a one-section
    # answer for almost every question. Instead the full reranked pool is
    # grouped by tier and the best few chunks are taken FROM EACH tier that
    # passes the gate.
    multi_tier_answer: bool = field(
        default_factory=lambda: _env_bool("MULTI_TIER_ANSWER", True)
    )
    # Max chunks contributed by any single tier.
    tier_top_k: int = field(default_factory=lambda: _env_int("TIER_TOP_K", 3))
    # Overall cap across all tiers, so a three-tier answer cannot triple the
    # context budget.
    max_context_blocks: int = field(
        default_factory=lambda: _env_int("MAX_CONTEXT_BLOCKS", 8)
    )
    # Threshold a tier's BEST chunk must clear to earn its own section.
    #
    # STRICTER THAN THE GLOBAL GATE (-6.0), and deliberately so: the two answer
    # different questions. "Should we answer at all" tolerates weak context;
    # "does this tier deserve a labelled section" does not, because a section
    # heading is a promise that there is something worth reading under it.
    #
    # At -6.0 the diabetes question produced an "Overview (Wikipedia)" section
    # whose entire content was "physical inactivity causes about 7% of type 2
    # diabetes" - pulled from the Exercise article at -4.99. Technically related,
    # but not an overview of diabetes, and the corpus has no diabetes article.
    # A heading promising general background delivered a tangential statistic.
    #
    # Measured best-per-tier scores, judged by hand:
    #
    #   -1.50  relevant     wikipedia (Exercise)   on exercise/diabetes
    #   -2.84  relevant     patient (Hypertension) on BP + lisinopril
    #   -3.03  relevant     clinical (ALBUTEROL)   on asthma + inhalers
    #   -3.23  IRRELEVANT   clinical (SUMATRIPTAN) on "cold symptoms"
    #   -3.89  relevant     patient (GERD)         on reflux + omeprazole
    #   -4.69  IRRELEVANT   patient (cold vs flu)  on AMR + amoxicillin
    #   -4.99  IRRELEVANT   wikipedia (Exercise)   on diabetes + meds
    #
    # THE BANDS OVERLAP, and the clearest proof is a 0.02 gap with opposite
    # verdicts:
    #
    #   -3.23  IRRELEVANT  SUMATRIPTAN adverse reactions, on "cold symptoms"
    #   -3.25  RELEVANT    LISINOPRIL dosing, on "first-line BP medicines"
    #
    # Two chunks two hundredths apart, one useless and one exactly what the
    # question asked for. The cross-encoder rated SUMATRIPTAN's "Adverse
    # Reactions" highly for a question about cold *symptoms* - a semantic match
    # on "symptoms" vs "adverse reactions" with no topical connection at all.
    # No absolute threshold can separate these two cases. This is a real limit
    # of score-thresholding a cross-encoder, not a tuning failure.
    #
    # -3.0 is chosen as the tightest value that removes the observed false
    # section. The bias is deliberate: a wrong section is worse than a missing
    # one, because a heading is a promise that something worth reading sits
    # under it. The cost is real and is not hidden - ALBUTEROL on an
    # asthma-inhaler question loses by 0.03, and GERD on a reflux question by
    # 0.89. Lower it to -4.0 to recover those at the risk of false sections.
    tier_relevance_threshold: float = field(
        default_factory=lambda: _env_float("TIER_RELEVANCE_THRESHOLD", -3.0)
    )

    # ---------------- RELATIVE relevance gate ----------------
    # Replaces the absolute threshold above. Diagnosed reason:
    #
    # Cross-encoder logits have no stable absolute meaning. The same relevance
    # lands anywhere depending on how many sub-questions the query bundles.
    # Measured on this corpus, an ABSOLUTE cutoff cannot work:
    #   -3.23  IRRELEVANT  sumatriptan adverse reactions, on "cold symptoms"
    #   -3.25  RELEVANT    lisinopril dosing, on "first-line BP medicines"
    # Two hundredths apart, opposite verdicts. And q67 passed by only 0.23,
    # so a 0.36 formatting change broke it.
    #
    # What IS stable is the score's position relative to the rest of the same
    # retrieval. A four-part question drags every candidate down together, so
    # the GAP to the pool's best chunk stays informative where the raw number
    # does not. So: keep a candidate if it is within `relative_margin` of the
    # top-scoring chunk in its own retrieval, subject to a low absolute floor
    # that only catches obvious nonsense.
    use_relative_gate: bool = field(
        default_factory=lambda: _env_bool("USE_RELATIVE_GATE", True)
    )
    # How far below the pool's best a candidate may sit and still count.
    relative_margin: float = field(
        default_factory=lambda: _env_float("RELATIVE_MARGIN", 9.0)
    )
    # ---- GATE 1 of 2: is this pool worth answering from at all? ----
    # ABSOLUTE, applied to the pool's TOP score only. This is the one question a
    # relative rule structurally cannot answer: on an unanswerable question every
    # candidate is equally bad, so they cluster tightly and every gap is ~0 - a
    # purely relative gate happily admits the whole pool. Measured: refusals on
    # the 7 unanswerable questions collapsed from 4/7 to 1/7 when the global
    # decision was made relative. So "is anything here any good?" stays absolute.
    #
    # Set near the original -3.0. It refuses the four unanswerable questions
    # scoring -8.70, -7.08, -6.18 and -3.18 (q50). NOT free: it also refuses one
    # answerable question, q39 at -3.177 - effectively tied with q50. Dated
    # history: evaluation/results/relevance_gate_history.md.
    pool_floor: float = field(
        default_factory=lambda: _env_float("POOL_FLOOR", -3.0)
    )
    # Backstop only, for the per-chunk relative check. Once the pool has cleared
    # pool_floor the RELATIVE rule decides; this just stops a barely-passing pool
    # from dragging in genuine noise alongside its one good chunk. It is NOT the
    # deciding bar - see the step-13 finding that an absolute bar cannot separate
    # -3.23 (irrelevant) from -3.25 (relevant).
    absolute_floor: float = field(
        default_factory=lambda: _env_float("ABSOLUTE_FLOOR", -8.0)
    )

    # ---------------- LLM ----------------
    # "gemini" | "anthropic" | "openai" | "ollama" | "none".
    # Gemini is the default because it has a usable free tier, so the demo runs
    # end-to-end with one key and no billing setup. The other two stay fully
    # supported and are selected by changing this one variable.
    llm_provider: str = field(default_factory=lambda: _env_str("LLM_PROVIDER", "gemini").lower())
    gemini_model: str = field(default_factory=lambda: _env_str("GEMINI_MODEL", "gemini-flash-lite-latest"))
    anthropic_model: str = field(default_factory=lambda: _env_str("ANTHROPIC_MODEL", "claude-sonnet-5"))
    openai_model: str = field(default_factory=lambda: _env_str("OPENAI_MODEL", "gpt-4o-mini"))
    llm_max_tokens: int = field(default_factory=lambda: _env_int("LLM_MAX_TOKENS", 1200))
    # Local model (LLM_PROVIDER=ollama, or provider=ollama on a request). No key.
    ollama_model: str = field(default_factory=lambda: _env_str("OLLAMA_MODEL", "qwen2.5:3b"))
    ollama_base_url: str = field(default_factory=lambda: _env_str("OLLAMA_BASE_URL", "http://localhost:11434"))
    ollama_num_ctx: int = field(default_factory=lambda: _env_int("OLLAMA_NUM_CTX", 12288))
    ollama_timeout: int = field(default_factory=lambda: _env_int("OLLAMA_TIMEOUT", 900))
    # Gemini 3.x models are "thinking" models: internal reasoning tokens are
    # billed against max_output_tokens before a single character of the answer
    # is emitted. Left unmanaged, the four-section answer gets truncated
    # mid-sentence. Two knobs handle it:
    #   - thinking_level trades reasoning depth for speed and budget. This is a
    #     grounded extraction task, not a reasoning task, so "low" is right.
    #   - headroom is added on top of llm_max_tokens when the request is built,
    #     so LLM_MAX_TOKENS keeps meaning "tokens for the answer" on every
    #     provider rather than silently meaning something different on Gemini.
    gemini_thinking_level: str = field(
        default_factory=lambda: _env_str("GEMINI_THINKING_LEVEL", "low")
    )
    gemini_thinking_headroom: int = field(
        default_factory=lambda: _env_int("GEMINI_THINKING_HEADROOM", 2048)
    )
    # The Gemini free tier allows only a few requests per minute, so a 429 in a
    # batch run is routine rather than exceptional. The provider waits out the
    # quota window (using the delay the API itself suggests) and retries.
    gemini_max_retries: int = field(
        default_factory=lambda: _env_int("GEMINI_MAX_RETRIES", 2)
    )
    llm_temperature: float = field(default_factory=lambda: _env_float("LLM_TEMPERATURE", 0.1))
    # ---------------- Query decomposition (iterative multi-step retrieval) ----
    # Split a bundled question into sub-questions, retrieve for each with the
    # UNCHANGED pipeline, merge the results. See src/decomposition.py.
    #
    # WHY IT EXISTS. Section-level assertions pass 8/8 on single-intent
    # questions and 6/8 on bundled multi-intent ones. A cross-encoder scores
    # whole-query against whole-passage and emits one logit, so a passage that
    # shallowly matches four sub-intents outscores one that answers a single
    # sub-intent exactly. Splitting the query removes the dilution; nothing in
    # the retriever changes.
    #
    # Single-intent questions skip the whole layer, so the common case pays
    # only a regex match - microseconds, no extra retrieval, no model call.
    use_query_decomposition: bool = field(
        default_factory=lambda: _env_bool("USE_QUERY_DECOMPOSITION", True)
    )
    # Each sub-question costs a full retrieval + rerank pass, which is ~500 ms.
    # Four is the most any question in the evaluation set needs, and beyond a
    # handful the merged answer stops being readable anyway. Clauses past the
    # cap are appended to the last sub-question rather than dropped, so no part
    # of the question goes unasked.
    decomposition_max_sub_questions: int = field(
        default_factory=lambda: _env_int("DECOMPOSITION_MAX_SUB_QUESTIONS", 4)
    )
    # How many non-stopword words a REJECTED clause needs before it is recorded
    # as ambiguous. Below this ("and stopped") there is no intent to miss.
    decomposition_min_clause_words: int = field(
        default_factory=lambda: _env_int("DECOMPOSITION_MIN_CLAUSE_WORDS", 3)
    )
    # ---- Clinical-factor decomposition (oncology) ----
    # A question naming several clinical factors - stage, biomarker status,
    # treatment history, or more than one cancer type - is split BY FACTOR:
    # one retrieval pass per factor (anchored to the cancer type), merged with
    # the same fair-share rule, answered in factor-labelled sections plus a
    # "How These Factors Connect" section restricted to what a single source
    # states. Recognition is by regex lexicon (src/clinical_factors.py); no
    # model call. Checked BEFORE the clause rules: a multi-factor question is
    # usually one sentence, which the clause rules would leave whole.
    use_factor_decomposition: bool = field(
        default_factory=lambda: _env_bool("USE_FACTOR_DECOMPOSITION", True)
    )
    # Section factors needed to trigger it. One factor is just a precise
    # single-intent question and gains nothing from being split.
    factor_min_factors: int = field(
        default_factory=lambda: _env_int("FACTOR_MIN_FACTORS", 2)
    )

    # ---- Topic anchoring ----
    # Splitting a question strands its pronouns: "how is it dosed?" retrieved
    # albuterol and sumatriptan, and "what medication is typically used to
    # manage it?" retrieved seasonal allergies. Both are worse than not
    # splitting at all. So a sub-question that cannot stand alone gets the
    # question's topic appended - derived by word filtering, so the layer stays
    # deterministic. See decomposition._apply_topic_anchor.
    #
    # Longer anchors start competing with the sub-question itself for the
    # reranker's attention; 6 covers every topic phrase in the evaluation set.
    decomposition_anchor_max_words: int = field(
        default_factory=lambda: _env_int("DECOMPOSITION_ANCHOR_MAX_WORDS", 6)
    )
    # A sub-question with at least this many content words and no dangling
    # pronoun already names its own subject, and is left alone.
    #
    # MEASURED, and it is a trade rather than a free choice. Anchoring EVERY
    # later sub-question (set this to 99) was run against the same checks:
    #   + fixes the bundled albuterol probe ("What triggers asthma attacks and
    #     what drug opens the airways quickly?" -> albuterol back in the prompt)
    #   - REGRESSES q41: "how is treatment started and stopped?" finds the
    #     sertraline Dosage section on its own, but with "SSRI used anxiety
    #     disorders" appended it is pulled toward the patient-facing overview.
    # Bundled section assertions: 7/8 selective vs 6/8 always. q41 is one of
    # the formal assertions and the albuterol wording is an ad-hoc probe, so
    # selective anchoring stays the default and the probe's regression is
    # reported, not patched. See evaluation/results/DECOMPOSITION.md.
    decomposition_min_standalone_words: int = field(
        default_factory=lambda: _env_int("DECOMPOSITION_MIN_STANDALONE_WORDS", 3)
    )
    # DEFAULT FALSE, deliberately. The rules are deterministic and auditable;
    # a model call is neither. Turning this on allows ONE classification call,
    # and only for questions where the rules found a boundary they could not
    # settle - it can change how many sub-questions there are and nothing else.
    #
    # Measured: of 95 questions (67 eval + 28 coverage), the rules split 20 and
    # would consult the model on only 2 - q05 ("difference between a reliever
    # inhaler and a controller inhaler") and q39 ("I have asthma and need a
    # painkiller. Which...?"). Gemini classified both as single-intent, the same
    # as the rules. So on this corpus the call changes no outcome, which is why
    # it stays off: it would add a model dependency for zero measured benefit.
    # (q39 rightly stays whole - its first sentence is context, not a question.)
    decomposition_llm_fallback: bool = field(
        default_factory=lambda: _env_bool("DECOMPOSITION_LLM_FALLBACK", False)
    )

    # ---------------- Corpus sourcing ----------------
    # CourtListener's SEARCH endpoint is open to anonymous callers, but its
    # full-text opinion endpoints return 401 without a token. With a token set,
    # scripts/fetch_courtlistener.py takes text straight from CourtListener;
    # without one it falls back to the Caselaw Access Project's static files,
    # which are the same public-domain opinions and need no credential.
    courtlistener_api_token: str = field(
        default_factory=lambda: _env_str("COURTLISTENER_API_TOKEN", "")
    )

    gemini_api_key: str = field(default_factory=lambda: _env_str("GEMINI_API_KEY", ""))
    anthropic_api_key: str = field(default_factory=lambda: _env_str("ANTHROPIC_API_KEY", ""))
    openai_api_key: str = field(default_factory=lambda: _env_str("OPENAI_API_KEY", ""))

    # ---------------- Evaluation ----------------
    eval_k: int = field(default_factory=lambda: _env_int("EVAL_K", 5))

    # ---------------- Derived paths ----------------
    @property
    def faiss_index_path(self) -> Path:
        return self.index_dir / self.faiss_index_file

    @property
    def metadata_path(self) -> Path:
        return self.index_dir / self.metadata_file

    @property
    def bm25_path(self) -> Path:
        return self.index_dir / self.bm25_file

    @property
    def manifest_path(self) -> Path:
        return self.index_dir / self.manifest_file

    def ensure_dirs(self) -> None:
        self.index_dir.mkdir(parents=True, exist_ok=True)
        self.documents_dir.mkdir(parents=True, exist_ok=True)

    def describe(self) -> str:
        """Human-readable dump used by the scripts' banners."""
        return (
            f"  embedding model   : {self.embedding_model}\n"
            f"  cross-encoder     : {self.cross_encoder_model}\n"
            f"  chunk size/overlap: {self.chunk_size_tokens} / {self.chunk_overlap_tokens} tokens\n"
            f"  vector_top_k      : {self.vector_top_k}\n"
            f"  bm25_top_k        : {self.bm25_top_k}\n"
            f"  rrf_k             : {self.rrf_k}\n"
            f"  rerank_candidates : {self.rerank_candidates}\n"
            f"  final_top_k       : {self.final_top_k}\n"
            f"  llm_provider      : {self.llm_provider}"
        )


# Single shared instance imported everywhere else.
CONFIG = Config()

# Tiers are derived from the sub-folder names under data/documents/.
# Adding a new tier = adding a new folder; no code change required.
TIER_LABELS = {
    "patient_facing": "NCI patient summary (PDQ, or NCI cancer.gov pages where PDQ has none)",
    "clinical_reference": "NCI PDQ health professional summary",
    "wikipedia_general": "Oncology concept background (Wikipedia)",
    "legal_case_law": "U.S. court opinion (case law)",
    "legal_reference": "Statutory and contract reference",
    "research_literature": "Open-access research article (Europe PMC / PMC OA)",
    "clinical_trials": "ClinicalTrials.gov study registry record",
}

# Which knowledge DOMAIN each tier belongs to. Tiers were always a provenance
# label; this is a coarser grouping on top of them, and it exists for one
# measurement: cross-domain leakage. "Did a medical question cite a legal
# source" is a question about domains, not tiers, and answering it by listing
# tier names at every call site would put the corpus layout in five places.
#
# A tier that is not listed here is `unknown`, which the leakage report counts
# separately rather than silently assigning to either side.
TIER_DOMAINS = {
    "patient_facing": "medical",
    "clinical_reference": "medical",
    "wikipedia_general": "medical",
    "legal_case_law": "legal",
    "legal_reference": "legal",
    # Both scale-up tiers are medical-domain. The cross-domain leakage report
    # counts an unlisted tier as `unknown` rather than guessing, so leaving
    # them out would have shown every literature and trial citation as a
    # domain the report could not name.
    "research_literature": "medical",
    "clinical_trials": "medical",
}


def domain_of(source_tier: str) -> str:
    """Domain a tier belongs to: 'medical', 'legal', or 'unknown'."""
    return TIER_DOMAINS.get(source_tier, "unknown")


def configure_stdout() -> None:
    """Force UTF-8 on stdout/stderr.

    The Windows console still defaults to a legacy code page (cp1252), which
    cannot encode characters an LLM routinely emits - superscripts in units
    ("m²"), en dashes, curly quotes. Without this the answer prints with
    replacement characters, or dies outright with UnicodeEncodeError partway
    through. Called at the top of each script in scripts/.
    """
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure is not None:
            try:
                reconfigure(encoding="utf-8", errors="replace")
            except (ValueError, OSError):
                pass  # already wrapped or redirected; not worth failing over
