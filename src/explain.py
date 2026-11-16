"""
"Explain more": extend one section of an answer, or one glossary term, to
Medium or Large depth.

WHAT THIS MODULE IS AND IS NOT
------------------------------
The Small text is the answer the pipeline already produced and is never
touched here. Medium and Large are ADDITIONAL passages, retrieved for the
section's topic and shown VERBATIM. Nothing in this module changes retrieval,
fusion, reranking, chunking, the gate threshold or the prompts: a topic query
is handed to `retriever.retrieve` exactly as the pipeline's own targeted
re-retrieval does it (`RAGPipeline._retrieve_for_claim`), and the existing
`pool_floor` decides whether anything clears the gate.

The only things this module decides are presentation and selection AFTER
retrieval:

  * the order in which already-retrieved chunks are shown (a stable sort by
    tier preference, so retrieval order is kept inside each group);
  * how many passages fit in the depth's budget;
  * which passages are withheld because they are about a different value of a
    factor the question or section names (the existing scope rule, reused from
    `clinical_factors.conflicting_value`);
  * an OPTIONAL one-call plain-language summary of ONLY those passages, which
    must pass the existing verifier or is not shown.

Passages are never edited, so every number, unit, drug name, gene symbol and
stage in them is preserved by construction. `assert_passages_verbatim` makes
that a checked property rather than a claim.
"""

from __future__ import annotations

import hashlib
import re
from collections import OrderedDict
from dataclasses import dataclass, field
from typing import Any, Callable, Literal

from .answer_verifier import (
    TIER_DISPLAY_LABELS,
    TIER_FOLDER_NAMES,
    VerificationReport,
    verify_answer,
)
from .clinical_factors import conflicting_value, extract_factors
from .config import CONFIG
from .context_builder import ContextBlock, deduplicate

Depth = Literal["medium", "large"]

# Bump when the summary prompt below changes. It is part of the cache key.
EXPLAIN_PROMPT_VERSION = "explain-1"

# Medium reads like a patient summary; Large reads like the clinical record.
# These are PREFERENCES applied to chunks retrieval already returned, not
# filters: a preferred tier moves up, a non-preferred one stays available.
PREFERRED_TIERS: dict[str, tuple[str, ...]] = {
    "medium": ("patient_facing", "wikipedia_general"),
    "large": ("clinical_reference", "research_literature", "clinical_trials"),
}

# Retrieval depth and display budget per level. Large asks the retriever for
# more candidates and shows more text. `top_k` is a parameter of the existing
# call, not a change to it.
BUDGETS: dict[str, dict[str, int]] = {
    "medium": {"top_k": 12, "max_passages": 4, "max_chars": 3200},
    "large": {"top_k": 30, "max_passages": 10, "max_chars": 12000},
}

# Words per minute used for the reading-time label.
READING_WPM = 200

NO_MORE_DETAIL = "The documentation does not contain more detail on this topic."
SUMMARY_UNVERIFIED = "This summary could not be verified against the documentation."

_CITATION_RE = re.compile(r"\s*\[\d+(?:\s*,\s*\d+)*\]")
_SENTENCE_RE = re.compile(r"(?<=[.!?])\s+(?=[A-Z0-9])")


# --------------------------------------------------------------------------
# Result types
# --------------------------------------------------------------------------
@dataclass
class Passage:
    """One retrieved chunk, shown exactly as indexed."""

    number: int
    chunk_id: str
    document_id: str
    title: str
    section: str
    text: str
    tier_key: str          # internal; never serialised to a reader
    tier: str              # display label, e.g. "clinical reference"
    url: str | None
    license: str | None
    score: float | None


@dataclass
class Withheld:
    chunk_id: str
    title: str
    section: str
    reason: str


@dataclass
class ExplainOutcome:
    depth: str
    passages: list[Passage] = field(default_factory=list)
    withheld: list[Withheld] = field(default_factory=list)
    no_more_detail: bool = False
    message: str | None = None
    query: str = ""
    summary: str | None = None
    summary_status: str = "not_requested"   # not_requested|verified|failed|unavailable
    verifier_outcome: str = "not_run"       # not_run|passed|regenerated|failed|unavailable
    failed_checks: list[str] = field(default_factory=list)
    llm_calls: int = 0
    top_score: float | None = None


# --------------------------------------------------------------------------
# Reading time and the cache key
# --------------------------------------------------------------------------
def reading_time_seconds(text: str) -> int:
    words = len(re.findall(r"\S+", text))
    return max(1, round(words / READING_WPM * 60)) if words else 0


def reading_time_label(seconds: int) -> str:
    if seconds <= 0:
        return "not available"
    if seconds < 60:
        return f"about {max(10, round(seconds / 10) * 10)} sec"
    return f"about {round(seconds / 60)} min"


def explain_cache_key(
    *,
    section_text: str,
    term: str,
    depth: str,
    summary: bool,
    model: str,
    prompt_version: str,
    index_version: str,
) -> str:
    """Every input that can change an expansion is in the key.

    Joined with a unit separator that cannot occur in any component, so two
    different tuples cannot produce the same string.
    """
    canonical = "\x1f".join(
        (
            section_text.strip(),
            term.strip().lower(),
            depth,
            "1" if summary else "0",
            model,
            prompt_version,
            index_version,
        )
    )
    return "explain:" + hashlib.sha256(canonical.encode("utf-8")).hexdigest()


class LRUCache:
    """A small in-process cache. The service may also write through to Redis."""

    def __init__(self, capacity: int = 512) -> None:
        self.capacity = capacity
        self._data: OrderedDict[str, Any] = OrderedDict()

    def get(self, key: str) -> Any | None:
        if key not in self._data:
            return None
        self._data.move_to_end(key)
        return self._data[key]

    def set(self, key: str, value: Any) -> None:
        self._data[key] = value
        self._data.move_to_end(key)
        while len(self._data) > self.capacity:
            self._data.popitem(last=False)

    def __len__(self) -> int:
        return len(self._data)


class SessionBudget:
    """Per-session cap on LLM-backed summaries.

    A session id is client-supplied, so this limits an honest reader's
    spending rather than defending against an adversary; the per-IP rate limit
    is the defence. Counted only when a model call is actually about to be
    made - a cache hit costs nothing.
    """

    def __init__(self, limit: int, window_seconds: int = 3600, clock: Callable[[], float] | None = None) -> None:
        import time

        self.limit = limit
        self.window = window_seconds
        self._clock = clock or time.monotonic
        self._uses: dict[str, list[float]] = {}

    def _live(self, session: str) -> list[float]:
        now = self._clock()
        live = [t for t in self._uses.get(session, []) if now - t < self.window]
        self._uses[session] = live
        return live

    def remaining(self, session: str) -> int:
        return max(0, self.limit - len(self._live(session)))

    def try_spend(self, session: str) -> bool:
        live = self._live(session)
        if len(live) >= self.limit:
            return False
        live.append(self._clock())
        if len(self._uses) > 10_000:
            for key in [k for k in self._uses if not self._live(k)]:
                self._uses.pop(key, None)
        return True


# --------------------------------------------------------------------------
# Topic query
# --------------------------------------------------------------------------
def strip_citations(text: str) -> str:
    return re.sub(r"\s+", " ", _CITATION_RE.sub("", text)).strip()


def topic_query(*, question: str = "", section_text: str = "", term: str = "") -> str:
    """A topic-focused query for a section or a term.

    For a term: a plain "what is X" question. For a section: the question that
    produced the answer plus the section's own first two sentences, citations
    removed, so the query is about what THIS section says and not only about
    the whole question. Deterministic, no model call.
    """
    if term.strip():
        return f"What is {term.strip()}? Definition and meaning of {term.strip()}."
    sentences = [s for s in _SENTENCE_RE.split(strip_citations(section_text)) if s.strip()]
    lead = " ".join(sentences[:2])
    # Headings and bullets are noise in a query.
    lead = re.sub(r"^[#\-*\s]+", "", lead)
    query = f"{question.strip()} {lead}".strip()
    return query[:900]


# --------------------------------------------------------------------------
# Selection after retrieval
# --------------------------------------------------------------------------
def _scope_conflict(factors: list, text: str) -> str | None:
    """Describe a different value of a named factor in `text`, or None.

    Reuses `clinical_factors.conflicting_value` sentence by sentence. A
    passage that merely contains the named value somewhere is kept: the rule
    only fires on a sentence that names a different value WITHOUT also naming
    the factor's own.
    """
    for sentence in _SENTENCE_RE.split(text):
        for factor in factors:
            if factor.kind == "cancer_type":
                continue
            other = conflicting_value(factor, sentence)
            if other:
                return f"describes {other}, while this section is about {factor.label}"
    return None


def order_by_tier(items: list, depth: str) -> list:
    """Stable sort: preferred tiers first, retrieval order kept within groups."""
    preferred = PREFERRED_TIERS[depth]
    return sorted(items, key=lambda item: 0 if item.chunk.source_tier in preferred else 1)


def display_tier(tier_key: str) -> str:
    return TIER_DISPLAY_LABELS.get(tier_key, "source document")


def _passage_from(item: Any, number: int, lookup: Callable[[str], dict[str, str | None]]) -> Passage:
    chunk = item.chunk
    meta = lookup(chunk.document_id) or {}
    score = getattr(item, "rerank_score", None)
    return Passage(
        number=number,
        chunk_id=chunk.chunk_id,
        document_id=chunk.document_id,
        title=chunk.title,
        section=chunk.section,
        text=chunk.text,
        tier_key=chunk.source_tier,
        tier=display_tier(chunk.source_tier),
        url=meta.get("url") or getattr(chunk, "source_url", "") or None,
        license=meta.get("license"),
        score=float(score) if score is not None else None,
    )


def select_passages(
    retrieved: list,
    *,
    depth: str,
    question: str,
    section_text: str,
    exclude_chunk_ids: set[str],
    lookup: Callable[[str], dict[str, str | None]],
    pool_floor: float | None = None,
) -> ExplainOutcome:
    """Apply the gate, the scope rule, the tier preference and the budget.

    Returns an outcome whose `passages` are the ones to show. When nothing
    clears the gate, or nothing is left after exclusion and scope, the outcome
    carries `no_more_detail` and the closest retrieved passages instead.
    """
    floor = CONFIG.pool_floor if pool_floor is None else pool_floor
    budget = BUDGETS[depth]
    outcome = ExplainOutcome(depth=depth)

    if not retrieved:
        outcome.no_more_detail = True
        outcome.message = NO_MORE_DETAIL
        return outcome

    top = getattr(retrieved[0], "rerank_score", None)
    outcome.top_score = float(top) if top is not None else None
    below_gate = top is not None and float(top) < floor

    def closest() -> list[Passage]:
        return [_passage_from(item, n, lookup) for n, item in enumerate(retrieved[:3], 1)]

    if below_gate:
        outcome.no_more_detail = True
        outcome.message = NO_MORE_DETAIL
        outcome.passages = closest()
        return outcome

    # The pipeline's own near-duplicate filter, applied to what is DISPLAYED so
    # the same text from two documents is not shown twice. Retrieval itself is
    # untouched; this only prunes the list after it.
    retrieved, _ = deduplicate(retrieved, CONFIG.dedupe_threshold)

    factors = extract_factors(f"{question} {strip_citations(section_text)}")
    chosen: list = []
    used_chars = 0
    for item in order_by_tier(retrieved, depth):
        chunk = item.chunk
        if chunk.chunk_id in exclude_chunk_ids:
            continue
        score = getattr(item, "rerank_score", None)
        if score is not None and float(score) < floor:
            continue
        conflict = _scope_conflict(factors, chunk.text)
        if conflict:
            outcome.withheld.append(
                Withheld(chunk.chunk_id, chunk.title, chunk.section, conflict)
            )
            continue
        if len(chosen) >= budget["max_passages"]:
            break
        if chosen and used_chars + len(chunk.text) > budget["max_chars"]:
            continue
        chosen.append(item)
        used_chars += len(chunk.text)

    if not chosen:
        outcome.no_more_detail = True
        outcome.message = NO_MORE_DETAIL
        outcome.passages = closest()
        return outcome

    outcome.passages = [_passage_from(item, n, lookup) for n, item in enumerate(chosen, 1)]
    return outcome


def assert_passages_verbatim(passages: list[Passage], chunks_by_id: dict[str, str]) -> list[str]:
    """Chunk ids whose displayed text differs from the indexed text. Empty = ok."""
    return [p.chunk_id for p in passages if chunks_by_id.get(p.chunk_id) != p.text]


# --------------------------------------------------------------------------
# Optional plain-language summary
# --------------------------------------------------------------------------
SUMMARY_SYSTEM_PROMPT = f"""You rewrite numbered source passages in plain language for a general reader.

RULES
1. Use ONLY the numbered passages. Add no fact, number, name, cause, risk or recommendation that is not stated in them.
2. Keep every number, unit, drug name, gene or biomarker symbol and stage EXACTLY as written in the passage. Do not round, convert, merge or drop any of them.
3. Cite every sentence with the bracketed number of the passage it came from, like [1] or [2][3]. Never cite a number that is not in the list.
4. Report what the documentation states. Do not tell the reader what to do, and do not give medical advice.
5. If a passage states something about one cancer type, stage, biomarker status or treatment history, do not apply it to another.
6. Write 3 to 6 sentences, plain paragraphs, no headings, no bullet lists.
7. Never name a document folder or an internal rule; refer to sources only by their bracketed numbers.
8. If the passages do not support a plain-language summary, reply with exactly: {NO_MORE_DETAIL}"""


def build_summary_prompt(topic: str, passages: list[Passage]) -> str:
    blocks = "\n\n".join(
        f"[{p.number}] {p.title} - {p.section} ({p.tier})\n{p.text}" for p in passages
    )
    return (
        "Rewrite the passages below in plain language, using ONLY them.\n\n"
        f"======================= PASSAGES =======================\n{blocks}\n"
        "===================== END PASSAGES =====================\n\n"
        f"TOPIC: {topic}\n\nCite the bracketed numbers. Keep every number, unit, "
        "drug name, gene symbol and stage exactly as written."
    )


def _blocks_for(passages: list[Passage]) -> list[ContextBlock]:
    return [
        ContextBlock(
            number=p.number,
            chunk_id=p.chunk_id,
            document_id=p.document_id,
            title=p.title,
            section=p.section,
            source_tier=p.tier_key,
            doc_path="",
            text=p.text,
            score=p.score or 0.0,
            source_url=p.url or "",
        )
        for p in passages
    ]


def _failed_checks(report: VerificationReport) -> list[str]:
    return sorted({finding.check for finding in report.blocking})


def leaks_folder_name(text: str) -> bool:
    return any(re.search(rf"\b{re.escape(name)}\b", text) for name in TIER_FOLDER_NAMES)


def summarise(
    outcome: ExplainOutcome,
    *,
    provider: Any,
    topic: str,
    question: str = "",
    verify: Callable[..., VerificationReport] = verify_answer,
) -> ExplainOutcome:
    """Add a verified summary to `outcome`, or record why there is none.

    ONE draft, and on a blocking verifier finding ONE regeneration with the
    specific tokens fed back - the same policy as the main answer. If the
    second draft also fails, there is NO summary: the passages stand alone and
    the caller shows SUMMARY_UNVERIFIED. A sentence is never edited silently.
    """
    from .answer_verifier import regeneration_note

    if not outcome.passages or outcome.no_more_detail:
        return outcome

    blocks = _blocks_for(outcome.passages)
    user_prompt = build_summary_prompt(topic, outcome.passages)

    def draft(prompt: str) -> str | None:
        try:
            outcome.llm_calls += 1
            response = provider.generate(SUMMARY_SYSTEM_PROMPT, prompt)
        except Exception:  # noqa: BLE001 - a provider failure is a state, not a crash
            return None
        if not getattr(response, "ok", False) or not getattr(response, "text", ""):
            return None
        return response.text.strip()

    first = draft(user_prompt)
    if first is None:
        outcome.summary_status = "unavailable"
        outcome.verifier_outcome = "unavailable"
        return outcome

    def check(text: str) -> VerificationReport:
        return verify(text, blocks, question=question or topic,
                      support_floor=CONFIG.verify_support_floor)

    # A refusal sentence from the model is not a summary.
    if first.strip() == NO_MORE_DETAIL:
        outcome.summary_status = "failed"
        outcome.verifier_outcome = "failed"
        outcome.failed_checks = ["no_summary"]
        return outcome

    report = check(first)
    if report.passed and not leaks_folder_name(first):
        outcome.summary, outcome.summary_status, outcome.verifier_outcome = first, "verified", "passed"
        return outcome

    retry_prompt = user_prompt + "\n\n" + regeneration_note(report)
    second = draft(retry_prompt)
    if second is None:
        outcome.summary_status = "unavailable"
        outcome.verifier_outcome = "unavailable"
        outcome.failed_checks = _failed_checks(report)
        return outcome

    report2 = check(second)
    if report2.passed and not leaks_folder_name(second) and second.strip() != NO_MORE_DETAIL:
        outcome.summary, outcome.summary_status, outcome.verifier_outcome = second, "verified", "regenerated"
        return outcome

    outcome.summary_status = "failed"
    outcome.verifier_outcome = "failed"
    outcome.failed_checks = _failed_checks(report2) or _failed_checks(report)
    if not outcome.failed_checks:
        # No verifier finding: the draft was rejected for naming a source
        # folder, or the model answered with its refusal sentence.
        outcome.failed_checks = ["leakage"] if leaks_folder_name(second) else ["no_summary"]
    return outcome
