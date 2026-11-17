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

TASK 44 (v1.1 fixes), all display-time and all after retrieval:

  * a passage with fewer than 12 content words once provenance lines are removed
    (a `::0` header chunk) is DROPPED, kept whole in `dropped` with the reason;
  * near-duplicates (more than 60% word overlap) of a shown passage or of the
    answer's own cited chunks are dropped the same way;
  * the topic query is built from the section's own evidence (cited titles,
    headings, drug / cancer type / stage / biomarker), never the user's wording;
  * Medium prefers patient and background sources, Large prefers clinical
    reference, research and trial records, and a Large passage whose parent
    section is under 600 words shows the whole section;
  * Large lists every document for a named drug (a metadata lookup);
  * summaries cite M1 / L1 only and every sentence must have a supporting span.
"""

from __future__ import annotations

import hashlib
import re
from collections import OrderedDict
from dataclasses import dataclass, field
from typing import Any, Callable, Literal

from .answer_verifier import (
    _STOPWORDS,
    TIER_DISPLAY_LABELS,
    TIER_FOLDER_NAMES,
    VerificationReport,
    drugs_in,
    verify_answer,
)
from .corpus_sources import cancer_keys_in
from .clinical_factors import conflicting_value, extract_factors
from .config import CONFIG
from .context_builder import ContextBlock, deduplicate
from .source_labels import source_label

Depth = Literal["medium", "large"]

# Bump when the summary prompt below changes. It is part of the cache key.
EXPLAIN_PROMPT_VERSION = "explain-2"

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
    "large": {"top_k": 30, "max_passages": 8, "max_chars": 24000},
}

# Display-time quality rules (task 44, items 1 and 4).
MIN_CONTENT_WORDS = 12
DUPLICATE_OVERLAP = 0.60
FULL_SECTION_MAX_WORDS = 600
MEDIUM_MIN_CONTENT_PASSAGES = 3

# A short chunk under one of these clinical headings is a real answer ("None.", "Not
# applicable"), so the 12-word minimum does not apply to it. It still needs at least one
# content word: a chunk that is only provenance lines stays dropped as header-only.
SHORT_OK_HEADING = re.compile(
    r"contraindication|warning|interaction|boxed", re.IGNORECASE)

# Lines or phrases that describe where a chunk came from rather than what it says.
PROVENANCE_PHRASES = (
    "Source:", "Trimmed to", "Curated excerpt", "This is what a drug label states",
    "Labeler", "Label effective date", "Active moiety",
)
_PROV_START = re.compile(r"^\W*(?:" + "|".join(re.escape(x) for x in PROVENANCE_PHRASES) + r")", re.IGNORECASE)
_PROV_INLINE = re.compile("|".join(re.escape(x) for x in PROVENANCE_PHRASES), re.IGNORECASE)

# Section roles and headings Large prefers.
LARGE_PREFERRED_SECTION = re.compile(
    r"indication|contraindication|dosage|dose|stag|biomarker|result|eligib", re.IGNORECASE)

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
    """One retrieved chunk (or one whole section), shown exactly as indexed."""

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
    label: str = ""                      # M1 / L1: never collides with the answer's [1]
    source_type: str | None = None       # fda_label, pdq, ... from document metadata
    source_label: str = ""               # "FDA drug label", "NCI PDQ", ...
    why: str = ""                        # one line, built from metadata, not generated
    title_issues: list[str] = field(default_factory=list)
    chunk_ids: list[str] = field(default_factory=list)   # more than one when a whole section is shown
    whole_section: bool = False


@dataclass
class Withheld:
    chunk_id: str
    title: str
    section: str
    reason: str
    document_id: str = ""


@dataclass
class Dropped:
    """A retrieved passage that was NOT shown, kept whole so nothing is hidden."""

    chunk_id: str
    title: str
    section: str
    text: str
    reason_code: str       # header_only | duplicate_of_shown | duplicate_of_answer | below_gate | near_duplicate
    reason: str
    source_label: str = ""
    document_id: str = ""


@dataclass
class DrugDocument:
    document_id: str
    title: str
    source_label: str
    shown: bool = False
    in_answer: bool = False
    dropped_reason: str | None = None


@dataclass
class DrugCoverage:
    drug: str
    documents: list[DrugDocument] = field(default_factory=list)
    total: int = 0


@dataclass
class QueryParts:
    query: str = ""
    titles: list[str] = field(default_factory=list)
    headings: list[str] = field(default_factory=list)
    factors: list[str] = field(default_factory=list)
    drugs: list[str] = field(default_factory=list)


@dataclass
class SupportCheck:
    sentence: str
    supported: bool
    cited: list[str] = field(default_factory=list)
    passage: str | None = None
    substring: str | None = None
    why: str = ""


@dataclass
class ExplainOutcome:
    depth: str
    passages: list[Passage] = field(default_factory=list)
    withheld: list[Withheld] = field(default_factory=list)
    dropped: list[Dropped] = field(default_factory=list)
    drug_coverage: list[DrugCoverage] = field(default_factory=list)
    query_parts: QueryParts = field(default_factory=QueryParts)
    no_more_detail: bool = False
    message: str | None = None
    query: str = ""
    summary: str | None = None
    summary_status: str = "not_requested"   # not_requested|verified|failed|unavailable
    verifier_outcome: str = "not_run"       # not_run|passed|regenerated|failed|unavailable
    failed_checks: list[str] = field(default_factory=list)
    support: list[SupportCheck] = field(default_factory=list)
    first_draft_support: list[SupportCheck] = field(default_factory=list)   # before any regeneration
    llm_calls: int = 0
    top_score: float | None = None


# --------------------------------------------------------------------------
# Reading time and the cache key
# --------------------------------------------------------------------------
def strip_provenance(text: str) -> str:
    """`text` without the lines that say where it came from.

    Removes lines that start with "> " and lines that begin with a provenance phrase
    (Source:, Trimmed to, Curated excerpt, This is what a drug label states, Labeler,
    Label effective date, Active moiety); a phrase inside a line is removed on its own.
    """
    kept = []
    for line in text.split("\n"):
        if line.lstrip().startswith(">") or _PROV_START.match(line):
            continue
        kept.append(_PROV_INLINE.sub(" ", line))
    return "\n".join(kept)


def content_word_count(text: str) -> int:
    """Words a reader actually reads: tokens with a letter or digit, after provenance."""
    return sum(1 for token in re.findall(r"\S+", strip_provenance(text)) if re.search(r"[A-Za-z0-9]", token))


def topic_words(text: str) -> set[str]:
    return {
        w.lower() for w in re.findall(r"[A-Za-z][A-Za-z0-9'\u2019-]*", strip_provenance(text))
        if w.lower() not in _STOPWORDS and len(w) > 2
    }


def overlap_ratio(candidate: set[str], other: set[str]) -> float:
    """Share of the SMALLER word set found in the other: 1.0 when one contains the other."""
    smaller = min(len(candidate), len(other))
    return len(candidate & other) / smaller if smaller else 0.0


def reading_time_seconds(text: str) -> int:
    """Reading time on content words only, never on provenance lines."""
    words = content_word_count(text)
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
# Titles
# --------------------------------------------------------------------------
def title_issues(title: str) -> list[str]:
    """Reasons a STORED title looks incomplete. The title itself is never changed.

    `unclosed_bracket`  - cut off inside a parenthesis or bracket;
    `repeats_its_own_name` - the same run of two or more words occurs twice, as in
                          "Ogivri (Trastuzumab-Dkst) Kit Ogivri (Trastuzumab-Dkst) Injection".
    """
    issues: list[str] = []
    if title.count("(") > title.count(")") or title.count("[") > title.count("]"):
        issues.append("unclosed_bracket")
    words = [w for w in re.findall(r"[a-z0-9]+", title.lower())]
    found = False
    for n in range(min(8, len(words) // 2), 1, -1):
        seen: dict[tuple[str, ...], int] = {}
        for i in range(len(words) - n + 1):
            gram = tuple(words[i:i + n])
            if all(w in _STOPWORDS for w in gram):
                continue
            if gram in seen and i - seen[gram] >= n:
                found = True
                break
            seen.setdefault(gram, i)
        if found:
            break
    if not found and re.search(r"\b([A-Za-z][\w-]+)\s*\(\s*\1\s*\)", title, re.IGNORECASE):
        found = True          # "Carmustine (Carmustine) Kit": the parenthesis repeats the word before it
    if found:
        issues.append("repeats_its_own_name")
    return issues


# --------------------------------------------------------------------------
# Topic query
# --------------------------------------------------------------------------
_GENERIC_HEADINGS = {"introduction", "overview", "general information", "description", "background"}
_TIER_HEADING_RE = re.compile(r"^(clinical reference|patient information|what the research literature|registered clinical trials|"
                              r"overview \(wikipedia\)|practical example|sources?)\b", re.IGNORECASE)


def strip_citations(text: str) -> str:
    return re.sub(r"\s+", " ", _CITATION_RE.sub("", text)).strip()


def _unique(items: list[str], limit: int) -> list[str]:
    seen: set[str] = set()
    out: list[str] = []
    for item in items:
        key = item.strip().lower()
        if key and key not in seen:
            seen.add(key)
            out.append(item.strip())
        if len(out) >= limit:
            break
    return out


def topic_query(*, question: str = "", section_text: str = "", term: str = "",
                cited: list[dict[str, str]] | None = None) -> QueryParts:
    """The expansion query, built from the SECTION'S OWN EVIDENCE.

    For a term: a plain "what is X" question. For a section: the stored titles and
    section headings of the chunks the section cited, plus the named factors (drug,
    cancer type, stage, biomarker, treatment history) taken from a fixed lexicon.
    The user's own wording and the section's own sentences are NOT copied, so a
    question phrased as "what does the label state" cannot steer retrieval toward
    provenance header chunks that happen to contain "label". Deterministic, no model.
    """
    if term.strip():
        return QueryParts(query=f"What is {term.strip()}? Definition and meaning of {term.strip()}.")
    cited = cited or []
    titles = _unique([c.get("title", "") for c in cited], 4)
    headings = _unique(
        [c.get("section", "") for c in cited
         if c.get("section", "").strip().lower() not in _GENERIC_HEADINGS
         and not _TIER_HEADING_RE.match(c.get("section", "").strip())],
        4,
    )
    evidence_text = " ".join(titles) + " " + strip_citations(section_text) + " " + question
    factors = extract_factors(evidence_text)
    factor_phrases = _unique([f.query_phrase for f in factors], 6)
    drugs = _unique(drugs_in(evidence_text), 4)
    pieces = titles + drugs + factor_phrases + headings
    return QueryParts(query=". ".join(pieces)[:900], titles=titles, headings=headings,
                      factors=factor_phrases, drugs=drugs)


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
    """Stable sort: preferred tiers first, retrieval order kept within groups.

    Large also prefers the section kinds a clinician reads for (indications,
    contraindications, dosage, staging, biomarkers, results, eligibility). Both are
    PREFERENCES applied to what retrieval already returned.
    """
    preferred = PREFERRED_TIERS[depth]

    def key(item: Any) -> tuple[int, int]:
        chunk = item.chunk
        tier_rank = 0 if chunk.source_tier in preferred else 1
        role_rank = 1
        if depth == "large":
            probe = f"{getattr(chunk, 'section_role', '')} {chunk.section}"
            role_rank = 0 if LARGE_PREFERRED_SECTION.search(probe) else 1
        return (tier_rank, role_rank)

    return sorted(items, key=key)


def display_tier(tier_key: str) -> str:
    return TIER_DISPLAY_LABELS.get(tier_key, "source document")


def merge_section(texts: list[str]) -> str:
    """Join the chunks of one section into one text, dropping overlapped words.

    Adjacent chunks sometimes repeat a few words at the join; where the tail of one
    equals the head of the next, those words are written once. The merge works on the
    TEXT, not on a word list, so every line break, list marker and table row inside a
    chunk is kept exactly as stored; chunks are separated by one blank line.
    """
    merged = ""
    for text in texts:
        if not merged:
            merged = text
            continue
        head = list(re.finditer(r"\S+", text))
        tail = merged.split()
        words = [m.group(0) for m in head]
        overlap = 0
        for size in range(min(len(tail), len(words), 80), 0, -1):
            if tail[-size:] == words[:size]:
                overlap = size
                break
        rest = text[head[overlap - 1].end():] if overlap else text
        merged = merged.rstrip("\n") + "\n\n" + rest.lstrip(" \t\n")
    return merged


def _why(passage_title: str, passage_section: str, text: str, parts: QueryParts) -> str:
    """One line from metadata: which named topic this passage matches, and where."""
    haystack = f"{passage_title} {text}".lower()
    topics = [t for t in (parts.drugs + parts.factors) if t.lower() in haystack]
    where = f"section: {passage_section}" if passage_section else "section not recorded"
    if topics:
        return f"Matches {', '.join(topics[:3])}; {where}"
    if parts.titles:
        return f"Retrieved for the topic of {parts.titles[0]}; {where}"
    return f"Retrieved for this section's topic; {where}"


def _passage_from(item: Any, number: int, lookup: Callable[[str], dict[str, str | None]],
                  depth: str, parts: QueryParts) -> Passage:
    chunk = item.chunk
    meta = lookup(chunk.document_id) or {}
    score = getattr(item, "rerank_score", None)
    stype = meta.get("source_type")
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
        label=("M" if depth == "medium" else "L") + str(number),
        source_type=stype,
        source_label=source_label(stype, chunk.document_id, chunk.source_tier),
        why=_why(chunk.title, chunk.section, chunk.text, parts),
        title_issues=title_issues(chunk.title),
        chunk_ids=[chunk.chunk_id],
    )


def _dropped_from(item: Any, code: str, reason: str, lookup: Callable[[str], dict[str, str | None]]) -> Dropped:
    chunk = item.chunk
    meta = lookup(chunk.document_id) or {}
    return Dropped(chunk.chunk_id, chunk.title, chunk.section, chunk.text, code, reason,
                   source_label(meta.get("source_type"), chunk.document_id, chunk.source_tier), chunk.document_id)


def select_passages(
    retrieved: list,
    *,
    depth: str,
    question: str,
    section_text: str,
    exclude_chunk_ids: set[str],
    lookup: Callable[[str], dict[str, str | None]],
    pool_floor: float | None = None,
    answer_chunk_texts: dict[str, str] | None = None,
    section_chunks: Callable[[str, str], list[Any]] | None = None,
    query_parts: QueryParts | None = None,
    section_cancers: set[str] | None = None,
    document_cancers: Callable[[str], set[str]] | None = None,
) -> ExplainOutcome:
    """Apply the gate, the quality filter, scope, tier preference and the budget.

    Order of rules for every retrieved chunk: already cited -> below the gate ->
    fewer than 12 content words -> a different value of a named factor (WITHHELD,
    listed separately) -> more than 60% word overlap with a shown passage or one of
    the answer's own cited chunks. Anything dropped is kept whole in `outcome.dropped`.
    """
    floor = CONFIG.pool_floor if pool_floor is None else pool_floor
    budget = BUDGETS[depth]
    parts = query_parts or QueryParts()
    outcome = ExplainOutcome(depth=depth, query_parts=parts, query=parts.query)
    answer_texts = answer_chunk_texts or {}

    def finish_empty() -> ExplainOutcome:
        outcome.no_more_detail = True
        outcome.message = NO_MORE_DETAIL
        return outcome

    if not retrieved:
        return finish_empty()

    top = getattr(retrieved[0], "rerank_score", None)
    outcome.top_score = float(top) if top is not None else None
    if top is not None and float(top) < floor:
        for item in retrieved[:3]:
            outcome.dropped.append(_dropped_from(
                item, "below_gate", f"best relevance score {float(top):.2f} is below the gate ({floor})", lookup))
        return finish_empty()

    # The pipeline's own near-duplicate filter (retrieval itself is untouched).
    before = retrieved
    retrieved, _count = deduplicate(retrieved, CONFIG.dedupe_threshold)
    kept_ids = {i.chunk.chunk_id for i in retrieved}
    for item in before:
        if item.chunk.chunk_id not in kept_ids:
            outcome.dropped.append(_dropped_from(item, "near_duplicate", "near-identical text to a passage kept above it", lookup))

    factors = extract_factors(f"{question} {strip_citations(section_text)}")
    answer_sets = [(cid, topic_words(text)) for cid, text in answer_texts.items()]
    shown_sets: list[tuple[str, set[str]]] = []
    qualified: list = []
    for item in order_by_tier(retrieved, depth):
        chunk = item.chunk
        if chunk.chunk_id in exclude_chunk_ids:
            continue                                  # already in the answer: not repeated, not "dropped"
        score = getattr(item, "rerank_score", None)
        if score is not None and float(score) < floor:
            outcome.dropped.append(_dropped_from(item, "below_gate", f"relevance score {float(score):.2f} is below the gate ({floor})", lookup))
            continue
        words = content_word_count(chunk.text)
        short_ok = words >= 1 and bool(SHORT_OK_HEADING.search(chunk.section or ""))
        if words < MIN_CONTENT_WORDS and not short_ok:
            outcome.dropped.append(_dropped_from(
                item, "header_only",
                f"{words} content words once source and provenance lines are removed (minimum {MIN_CONTENT_WORDS})", lookup))
            continue
        conflict = _scope_conflict(factors, chunk.text)
        if not conflict and section_cancers and document_cancers is not None:
            # The cancer type is a named factor too. A document is withheld only when NONE of
            # its titles, section headings or indications, and nothing in this passage, names
            # a cancer type the section is about (a multi-indication label or a general page
            # that mentions the type is kept). A document naming no cancer type is not withheld.
            named = set(document_cancers(chunk.document_id)) | cancer_keys_in(chunk.title, chunk.section, chunk.text)
            if named and not (named & section_cancers):
                conflict = (f"names only {' and '.join(sorted(named))} cancer in its title, headings and indications, "
                            f"while this section is about {' and '.join(sorted(section_cancers))}")
        if conflict:
            outcome.withheld.append(Withheld(chunk.chunk_id, chunk.title, chunk.section, conflict, chunk.document_id))
            continue
        mine = topic_words(chunk.text)
        dup = next(((cid, r) for cid, other in answer_sets if (r := overlap_ratio(mine, other)) > DUPLICATE_OVERLAP), None)
        if dup:
            outcome.dropped.append(_dropped_from(
                item, "duplicate_of_answer",
                f"{round(dup[1] * 100)}% word overlap with a passage the answer already cites ({dup[0]})", lookup))
            continue
        dup = next(((cid, r) for cid, other in shown_sets if (r := overlap_ratio(mine, other)) > DUPLICATE_OVERLAP), None)
        if dup:
            outcome.dropped.append(_dropped_from(
                item, "duplicate_of_shown", f"{round(dup[1] * 100)}% word overlap with {dup[0]}, which is shown", lookup))
            continue
        qualified.append(item)
        shown_sets.append((chunk.chunk_id, mine))

    # ---- the depth's source preference and budget
    preferred = PREFERRED_TIERS[depth]
    chosen: list = []
    used_chars = 0

    def take(items: list, limit: int) -> None:
        nonlocal used_chars
        for item in items:
            if len(chosen) >= limit:
                break
            if chosen and used_chars + len(item.chunk.text) > budget["max_chars"]:
                continue
            chosen.append(item)
            used_chars += len(item.chunk.text)

    in_preferred = [i for i in qualified if i.chunk.source_tier in preferred]
    elsewhere = [i for i in qualified if i.chunk.source_tier not in preferred]
    take(in_preferred, budget["max_passages"])
    if depth == "medium" and len(chosen) < MEDIUM_MIN_CONTENT_PASSAGES:
        take(elsewhere, MEDIUM_MIN_CONTENT_PASSAGES)          # only to reach 3 content passages
    elif depth == "large":
        take(elsewhere, budget["max_passages"])               # Large may fill from other tiers

    if not chosen:
        return finish_empty()

    # ---- group by document, then build passages (whole section when small enough, Large only)
    order: list[str] = []
    for item in chosen:
        if item.chunk.document_id not in order:
            order.append(item.chunk.document_id)
    chosen.sort(key=lambda it: order.index(it.chunk.document_id))

    passages: list[Passage] = []
    seen_sections: set[tuple[str, str]] = set()
    for item in chosen:
        passage = _passage_from(item, len(passages) + 1, lookup, depth, parts)
        if depth == "large" and section_chunks is not None:
            key = (item.chunk.document_id, item.chunk.section)
            if key in seen_sections:
                continue
            seen_sections.add(key)
            # A chunk that is only provenance lines is not part of the section a reader reads.
            siblings = [c for c in section_chunks(item.chunk.document_id, item.chunk.section)
                        if content_word_count(c.text) > 0]
            if siblings and len(siblings) > 1:
                merged = merge_section([s.text for s in siblings])
                if content_word_count(merged) < FULL_SECTION_MAX_WORDS:
                    passage.text = merged
                    passage.chunk_ids = [s.chunk_id for s in siblings]
                    passage.whole_section = True
        passages.append(passage)
    outcome.passages = passages
    return outcome


def assert_passages_verbatim(passages: list[Passage], chunks_by_id: dict[str, str]) -> list[str]:
    """Chunk ids whose displayed text differs from the indexed text. Empty = ok.

    A whole-section passage must equal `merge_section` of its own chunks, in order.
    """
    bad = []
    for p in passages:
        if p.whole_section:
            expected = merge_section([chunks_by_id.get(cid, "") for cid in p.chunk_ids])
        else:
            expected = chunks_by_id.get(p.chunk_id)
        if expected != p.text:
            bad.append(p.chunk_id)
    return bad


# --------------------------------------------------------------------------
# Same-drug coverage (Large): a metadata lookup, retrieval is not involved
# --------------------------------------------------------------------------
def drug_coverage(
    drugs: list[str],
    *,
    documents_for_drug: Callable[[str], list[dict[str, str]]],
    outcome: ExplainOutcome,
    answer_document_ids: set[str],
    limit: int = 60,
) -> list[DrugCoverage]:
    """Every corpus document whose active moiety or title contains the drug, marked
    as shown here, cited in the original answer, or dropped (with the reason)."""
    shown_docs = {p.document_id for p in outcome.passages}
    dropped_reason: dict[str, str] = {}
    for d in outcome.dropped:
        dropped_reason.setdefault(d.document_id or d.chunk_id.split("::")[0], f"{d.reason_code}: {d.reason}")
    for w in outcome.withheld:
        dropped_reason.setdefault(w.document_id or w.chunk_id.split("::")[0], f"withheld: {w.reason}")
    out: list[DrugCoverage] = []
    for drug in drugs:
        docs = documents_for_drug(drug)
        rows = [
            DrugDocument(
                document_id=d["document_id"], title=d["title"], source_label=d["source_label"],
                shown=d["document_id"] in shown_docs, in_answer=d["document_id"] in answer_document_ids,
                dropped_reason=dropped_reason.get(d["document_id"]) if d["document_id"] not in shown_docs else None,
            )
            for d in docs[:limit]
        ]
        out.append(DrugCoverage(drug=drug, documents=rows, total=len(docs)))
    return out


# --------------------------------------------------------------------------
# Sentence-to-passage support
# --------------------------------------------------------------------------
SUPPORT_OVERLAP = 0.60
SUPPORT_WINDOW = 3          # a summary sentence may merge up to three consecutive passage sentences
_SUMMARY_CITE = re.compile(r"\[([ML]?\d+)\]")


def _entities(text: str) -> set[str]:
    from .answer_verifier import drugs_in as _drugs, quantities as _q, stages_in as _st, symbols as _sy

    return ({re.sub(r"\s+", "", t).lower() for t in _q(text)} | {d.lower() for d in _drugs(text)}
            | set(_sy(text)) | {s.lower() for s in _st(text)})


def split_summary_sentences(text: str) -> list[str]:
    return [s.strip() for s in re.split(r"(?<=[.!?])(?:\s*\[[ML]?\d+\])*\s+(?=[A-Z0-9\[])", re.sub(r"\s+", " ", text)) if s.strip()]


def support_for_sentence(sentence: str, passages: list[Passage]) -> SupportCheck:
    """Is there a span of the passage this sentence cites that contains its claim?

    The span is up to three consecutive sentences of one cited passage. FOUND needs at
    least 60% of the sentence's content words in the span AND every number, drug, gene
    symbol and stage the sentence names to appear in it. Mechanical, so it can be re-run.
    """
    labels = _SUMMARY_CITE.findall(sentence)
    bare = _SUMMARY_CITE.sub("", sentence).strip()
    if not labels:
        return SupportCheck(sentence, False, [], None, None, "cites no passage")
    by_label = {p.label: p for p in passages} | {str(p.number): p for p in passages}
    need_words, need_entities = topic_words(bare), _entities(bare)
    best: tuple[float, str, str] | None = None
    for label in labels:
        p = by_label.get(label)
        if p is None:
            continue
        parts = [s.strip() for s in re.split(r"(?<=[.!?])\s+|\n+", p.text) if s.strip()]
        for size in range(1, SUPPORT_WINDOW + 1):
            for i in range(0, max(1, len(parts) - size + 1)):
                span = " ".join(parts[i:i + size])
                overlap = len(need_words & topic_words(span)) / (len(need_words) or 1)
                ok_entities = need_entities <= _entities(span)
                score = overlap if ok_entities else overlap - 1.0
                if best is None or score > best[0]:
                    best = (score, span, p.label)
    if best is None:
        return SupportCheck(sentence, False, labels, None, None, "cites a passage that is not in the list")
    score, span, label = best
    if score >= SUPPORT_OVERLAP:
        return SupportCheck(sentence, True, labels, label, span, "")
    missing = sorted(need_entities - _entities(span))
    why = f"best overlap {max(score, 0):.2f}" + (f"; not in that span: {missing}" if missing else "")
    return SupportCheck(sentence, False, labels, label, span, why)


def check_summary_support(summary: str, passages: list[Passage]) -> list[SupportCheck]:
    return [support_for_sentence(s, passages) for s in split_summary_sentences(summary)]


# --------------------------------------------------------------------------
# Optional plain-language summary
# --------------------------------------------------------------------------
SUMMARY_SYSTEM_PROMPT = f"""You rewrite labelled source passages in plain language for a general reader.

RULES
1. Use ONLY the labelled passages. Add no fact, number, name, cause, risk or recommendation that is not stated in them.
2. Keep every number, unit, drug name, gene or biomarker symbol and stage EXACTLY as written in the passage. Do not round, convert, merge or drop any of them.
3. End every sentence with the bracketed label of the passage it came from, exactly as written in the list, like [M1] or [L2][L3]. Never cite a label that is not in the list, and never use a bare number.
4. Every sentence must state something that one cited passage states. Do not combine facts from different passages in one sentence.
5. Report what the documentation states. Do not tell the reader what to do, and do not give medical advice.
6. If a passage states something about one cancer type, stage, biomarker status or treatment history, do not apply it to another.
7. Write 3 to 6 sentences, plain paragraphs, no headings, no bullet lists.
8. Never name a document folder or an internal rule; refer to sources only by their bracketed labels.
9. If the passages do not support a plain-language summary, reply with exactly: {NO_MORE_DETAIL}"""


def build_summary_prompt(topic: str, passages: list[Passage]) -> str:
    blocks = "\n\n".join(
        f"[{p.label}] {p.title} - {p.section} ({p.source_label or p.tier})\n{p.text}" for p in passages
    )
    return (
        "Rewrite the passages below in plain language, using ONLY them.\n\n"
        f"======================= PASSAGES =======================\n{blocks}\n"
        "===================== END PASSAGES =====================\n\n"
        f"TOPIC: {topic}\n\nCite the bracketed labels. Keep every number, unit, "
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


def _normalise_labels(text: str, passages: list[Passage]) -> str:
    """A bare `[2]` becomes `[M2]`/`[L2]`, so the stored summary only ever carries labels."""
    prefix = passages[0].label[0] if passages else "M"
    return re.sub(r"\[(\d+)\]", lambda m: f"[{prefix}{m.group(1)}]", text)


def _numeric_for_verifier(text: str) -> str:
    """The verifier reads `[n]`; the summary carries `[M1]`. Same passage, two spellings."""
    return re.sub(r"\[[ML](\d+)\]", r"[\1]", text)


def summarise(
    outcome: ExplainOutcome,
    *,
    provider: Any,
    topic: str,
    question: str = "",
    verify: Callable[..., VerificationReport] = verify_answer,
) -> ExplainOutcome:
    """Add a verified summary to `outcome`, or record why there is none.

    ONE draft, and on a blocking verifier finding or an unsupported sentence ONE
    regeneration with the specific problems fed back. A summary is shown only if
    the existing verifier passes AND every sentence cites a passage that contains
    its claim (`support_for_sentence`). A sentence is never edited silently.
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
        return _normalise_labels(response.text.strip(), outcome.passages)

    def judge(text: str) -> tuple[VerificationReport, list[SupportCheck]]:
        report = verify(_numeric_for_verifier(text), blocks, question=question or topic,
                        support_floor=CONFIG.verify_support_floor)
        return report, check_summary_support(text, outcome.passages)

    first = draft(user_prompt)
    if first is None:
        outcome.summary_status = "unavailable"
        outcome.verifier_outcome = "unavailable"
        return outcome

    # A refusal sentence from the model is not a summary.
    if first.strip() == NO_MORE_DETAIL:
        outcome.summary_status = "failed"
        outcome.verifier_outcome = "failed"
        outcome.failed_checks = ["no_summary"]
        return outcome

    report, support = judge(first)
    outcome.first_draft_support = support
    if report.passed and all(c.supported for c in support) and not leaks_folder_name(first):
        outcome.summary, outcome.summary_status, outcome.verifier_outcome = first, "verified", "passed"
        outcome.support = support
        return outcome

    unsupported = [c for c in support if not c.supported]
    note = regeneration_note(report) if report.blocking else ""
    if unsupported:
        note += "\n\nThese sentences are not supported by a single cited passage; rewrite each so it states only what ONE passage states, and cite that passage:\n" + \
                "\n".join(f"- {c.sentence} ({c.why})" for c in unsupported[:6])
    second = draft(user_prompt + "\n\n" + note)
    if second is None:
        outcome.summary_status = "unavailable"
        outcome.verifier_outcome = "unavailable"
        outcome.failed_checks = _failed_checks(report) + (["unsupported_sentence"] if unsupported else [])
        return outcome

    report2, support2 = judge(second)
    if (report2.passed and all(c.supported for c in support2) and not leaks_folder_name(second)
            and second.strip() != NO_MORE_DETAIL):
        outcome.summary, outcome.summary_status, outcome.verifier_outcome = second, "verified", "regenerated"
        outcome.support = support2
        return outcome

    outcome.summary_status = "failed"
    outcome.verifier_outcome = "failed"
    outcome.support = support2
    outcome.failed_checks = _failed_checks(report2) or _failed_checks(report)
    if any(not c.supported for c in support2) and "unsupported_sentence" not in outcome.failed_checks:
        outcome.failed_checks.append("unsupported_sentence")
    if not outcome.failed_checks:
        outcome.failed_checks = ["leakage"] if leaks_folder_name(second) else ["no_summary"]
    return outcome
