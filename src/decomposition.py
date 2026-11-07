"""
Query decomposition: split a bundled question into independent sub-questions.

WHAT THIS IS, AND WHAT IT IS NOT
--------------------------------
This is a DETERMINISTIC, FIXED-STEP layer. It does exactly three things, in
this order, every time:

    1. decompose   - split the question, by rule
    2. retrieve    - run the EXISTING pipeline once per sub-question
    3. merge       - combine the results into the existing sectioned answer

It is **not an agent**. There is no tool selection, no action loop, no
self-critique, no follow-up question generation, no memory between turns, and
no branch anywhere that depends on what a model decided to do. The number of
retrieval passes is fixed the moment the question is split, and the split is
performed by the regex rules below. The one optional model call (see
`classify_with_llm`) classifies intent and is off by default; even when it is
on, it can only change how many sub-questions there are - never what happens to
them afterwards.

THE PROBLEM IT TARGETS
----------------------
Measured on this corpus, section-level assertions pass 8/8 on single-intent
questions and 6/8 on bundled multi-intent ones. The diagnosis was never that
reranking is weak in general: a cross-encoder scores whole-query against
whole-passage and emits ONE logit, with no notion of "answers sub-question 3 of
4". So a passage with broad shallow overlap across four sub-intents outscores a
passage that answers exactly one of them.

The lisinopril case is the clean example. Under

    "What is hypertension, why does it increase the risk of heart problems,
     what medication is typically used to manage it, and is it connected to
     stroke risk?"

the LISINOPRIL "Indications and Usage" chunk - which literally says "indicated
for hypertension" - scored -5.13 and never reached the prompt. Under the single
intent "What medication is used to treat hypertension?" the same chunk, same
model, scores +3.77.

Nothing about the retriever needs to change to fix that. The query does.

THE MERGE RULE IS THE SUBTLE PART
---------------------------------
Cross-encoder scores from DIFFERENT queries are not comparable. Each sub-question
produces its own score scale, so merging the pooled chunks by raw score would
re-introduce exactly the dilution the split just removed - the sub-question that
happened to score highest would take every slot.

So the merge is ROUND-ROBIN BY RANK WITHIN EACH SUB-QUESTION: every sub-question
contributes its best chunk, then its second, and so on - each capped at an equal
share of the context budget, with unused slots left empty. That guarantees every
sub-intent is represented without letting a weak sub-question's tail in; dealing
until the budget was full admitted an irrelevant chunk (see
merge_sub_retrievals).

TWO OTHER THINGS THE MEASUREMENTS FORCED (details where they are implemented)
  - Topic anchoring: a split strands its pronouns ("how is IT dosed?"), and an
    unanchored sub-question retrieved the wrong drug. _apply_topic_anchor.
  - The WHOLE question decides whether to answer; gating per sub-question let
    one passing clause carry an unanswerable question through.
    RAGPipeline._answer_decomposed.

Full write-up and numbers: evaluation/results/DECOMPOSITION.md.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field

from .config import CONFIG, Config
from .logging_config import get_logger

logger = get_logger(__name__)

# --------------------------------------------------------------------------
# Vocabulary the rules key on
# --------------------------------------------------------------------------
# A clause that opens with one of these is asking something new.
_QUESTION_WORDS = (
    "what", "why", "how", "when", "where", "which", "who", "whom", "whose",
)
# A clause that opens with one of these is a yes/no question ("is it connected
# to stroke risk"). Listed separately because they are also extremely common
# mid-clause, so they only count in opening position.
_INTERROGATIVE_AUXILIARIES = (
    "is", "are", "was", "were", "does", "do", "did", "can", "could",
    "should", "would", "will", "shall", "must", "has", "have", "had", "may",
)
# Stripped from the front of a clause before testing it, so "and how is it
# dosed" is tested as "how is it dosed".
_LEADING_CONNECTIVES = ("and", "or", "but", "also", "then", "plus")

# Candidate clause boundaries, in the order they are tried. Each must be a
# COORDINATING break - a place where English can start a new independent clause.
# Subordinating markers ("because", "if", "while") are deliberately absent:
# they introduce a dependent clause, which is part of the same intent.
#
# The whole alternation is ONE capturing group, so re.split() hands back the
# separators too. That matters: a rejected boundary is re-joined with the
# separator the user actually typed. Re-joining with a fixed " and " turned
# "unfair or deceptive advertising" into "unfair and deceptive advertising" -
# a layer that claims only to split must never rewrite what was asked.
_BOUNDARY_RE = re.compile(
    r"("
    r"\s*[;]\s*"                       # semicolon
    r"|\s*,\s*(?:and|or|but)\s+"       # ", and " / ", or "
    r"|\s*,\s+(?=\w)"                  # bare comma
    r"|\s+(?:and|or)\s+"               # " and " / " or "
    r")",
    re.IGNORECASE,
)
# Imperative requests are questions too ("Describe X, and why does Y"), but
# only the FIRST clause is tested against these. As split triggers they would
# misfire on nouns - "the dose and name of the drug".
_IMPERATIVE_OPENERS = (
    "describe", "explain", "list", "name", "tell", "give", "define",
    "compare", "outline", "summarize", "summarise",
)
# Words that carry no intent on their own, used when measuring whether a
# rejected clause is substantial enough to be worth a second opinion.
_STOPWORDS = frozenset({
    "the", "a", "an", "of", "for", "to", "in", "on", "at", "by", "with",
    "its", "it", "their", "them", "they", "this", "that", "these", "those",
    "is", "are", "was", "were", "be", "been", "and", "or", "but",
})


@dataclass(frozen=True)
class SubQuestion:
    """One retrievable intent extracted from the original question."""

    index: int              # 0-based position in the original question
    text: str               # human-readable form, shown in the answer
    source_span: str        # the raw clause it came from, before tidying
    # What is actually sent to the retriever. Differs from `text` only when the
    # clause needed a topic anchor - see `_apply_topic_anchor`.
    retrieval_text: str = ""
    anchor: str = ""        # the anchor added, or "" if none was needed
    # Set on a FACTOR decomposition: the clinical factor this pass retrieves for.
    factor: object | None = None

    @property
    def query(self) -> str:
        return self.retrieval_text or self.text

    @property
    def label(self) -> str:
        # A factor's own name is the label that ends up on each context block's
        # ANSWERS line - "Stage II" tells the model far more than "sub-question 1".
        if self.factor is not None:
            return self.factor.label
        return f"sub-question {self.index + 1}"


@dataclass
class Decomposition:
    """The result of analysing one question. Always produced, never optional."""

    question: str
    sub_questions: list[SubQuestion] = field(default_factory=list)
    # "single" - one intent, no decomposition performed
    # "rule"   - split by the regex rules in this module
    # "llm"    - split by the optional classifier call
    # "disabled" - decomposition switched off in config
    method: str = "single"
    rationale: str = ""
    # True when the rules found a boundary they were not confident about. This
    # is what gates the optional model call; it is recorded either way so the
    # decision is auditable even when the call is switched off.
    ambiguous: bool = False
    ambiguous_clauses: list[str] = field(default_factory=list)
    # Every clinical factor recognised in the question, whether or not it led
    # to a factor decomposition - recorded so the routing decision is auditable.
    factors: list = field(default_factory=list)

    @property
    def is_multi_intent(self) -> bool:
        return len(self.sub_questions) > 1

    @property
    def is_factor_mode(self) -> bool:
        return self.method == "factor" and self.is_multi_intent

    @property
    def texts(self) -> list[str]:
        return [s.text for s in self.sub_questions]

    def describe(self) -> str:
        if not self.is_multi_intent:
            return f"single-intent ({self.method})"
        if self.method == "factor":
            joined = " | ".join(f"{s.text} <- {s.query!r}" for s in self.sub_questions)
            return f"{len(self.sub_questions)} clinical factors: {joined}"
        joined = " | ".join(f"{i + 1}. {s.text}" for i, s in enumerate(self.sub_questions))
        return f"{len(self.sub_questions)} sub-questions ({self.method}): {joined}"


# --------------------------------------------------------------------------
# Rule-based splitting
# --------------------------------------------------------------------------
def _tidy(clause: str) -> str:
    """Trim a clause and strip leading connectives and trailing punctuation."""
    text = clause.strip().strip(",;").strip()
    words = text.split()
    while words and words[0].lower().strip(",") in _LEADING_CONNECTIVES:
        words = words[1:]
    return " ".join(words).strip()


def _opens_a_new_question(clause: str) -> bool:
    """Does this clause START a new interrogative?

    This is the whole discriminator, and it is deliberately narrow. A
    conjunction joining two NOUN PHRASES is not a sub-intent boundary -
    "signs and symptoms", "started and stopped", "stopping an MAOI and starting
    sertraline" are all one intent each. A conjunction followed by a clause that
    opens with a question word or an interrogative auxiliary is.
    """
    words = _tidy(clause).lower().split()
    if len(words) < 2:
        # "and stopped" carries no intent of its own.
        return False
    first = words[0].strip(",?.")
    return first in _QUESTION_WORDS or first in _INTERROGATIVE_AUXILIARIES


def _content_words(clause: str) -> list[str]:
    return [w for w in _tidy(clause).lower().split() if w.strip(",?.") not in _STOPWORDS]


def _split_segment(segment: str, min_clause_words: int) -> tuple[list[str], list[str]]:
    """Split one `?`-delimited segment at accepted clause boundaries.

    Scans boundaries left to right and cuts ONLY where the following clause
    opens a new question. Text across a rejected boundary stays joined, so
    "how is treatment started and stopped" survives as one sub-question.

    A clause that is not itself a question - an introductory phrase ("Under the
    Federal Arbitration Act, when is...") or a context-setting statement
    ("Courts have considered X; what did they hold") - is PREAMBLE. It is folded
    forward into the question that follows it, never emitted as a sub-question
    of its own. Found on the cross-domain leakage set, where the first form
    produced the "sub-question" "Under the Federal Arbitration Act?".

    Returns (accepted clauses, clauses that were rejected but looked substantial).
    """
    parts = _BOUNDARY_RE.split(segment)
    if len(parts) <= 1:
        return ([segment.strip()] if segment.strip() else [], [])

    texts, separators = parts[0::2], parts[1::2]
    clauses: list[str] = [texts[0]]
    # Parallel to `clauses`: does this clause actually ask something yet?
    is_question: list[bool] = [_is_question_clause(texts[0])]
    ambiguous: list[str] = []

    for separator, piece in zip(separators, texts[1:]):
        if not piece.strip():
            clauses[-1] += separator + piece
            continue

        if _opens_a_new_question(piece):
            if is_question[-1]:
                clauses.append(piece)
                is_question.append(True)
            else:
                # The clause being closed was preamble. It becomes context for
                # this question instead of a fake sub-question of its own.
                clauses[-1] += separator + piece
                is_question[-1] = True
            continue

        # Rejected. If the clause is still substantial, record it: a human -
        # or the optional classifier - might reasonably call it a second
        # intent ("...and its side effects?").
        if len(_content_words(piece)) >= min_clause_words:
            ambiguous.append(piece.strip())
        clauses[-1] += separator + piece

    return ([c.strip() for c in clauses if c.strip()], ambiguous)


def _is_question_clause(clause: str) -> bool:
    """Is this the kind of clause that can stand as a sub-question at all?"""
    if _opens_a_new_question(clause):
        return True
    words = _tidy(clause).lower().split()
    return bool(words) and words[0].strip(",?.") in _IMPERATIVE_OPENERS


def decompose_by_rule(question: str, config: Config = CONFIG) -> Decomposition:
    """Split a question into sub-questions using only the rules in this module.

    No model, no network, no randomness: the same string always produces the
    same split, and the reason for every cut is inspectable.
    """
    normalized = re.sub(r"\s+", " ", question).strip()
    if not normalized:
        return Decomposition(question=question, method="single", rationale="empty question")

    # A "?" is an unambiguous end of question, so segments split there first
    # and are never re-joined.
    segments = [s.strip() for s in normalized.split("?") if s.strip()]

    clauses: list[str] = []
    ambiguous: list[str] = []
    for segment in segments:
        accepted, unsure = _split_segment(segment, config.decomposition_min_clause_words)
        clauses.extend(accepted)
        ambiguous.extend(unsure)

    tidied = [_tidy(c) for c in clauses]
    tidied = [c for c in tidied if len(c.split()) >= 2]

    if len(tidied) <= 1:
        return Decomposition(
            question=question,
            sub_questions=[],
            method="single",
            rationale=(
                "no coordinating boundary opens a new interrogative clause"
                if len(segments) == 1
                else "one intent after splitting"
            ),
            ambiguous=bool(ambiguous),
            ambiguous_clauses=ambiguous,
        )

    # The cap is a budget guard, not a judgement: each sub-question costs a
    # full retrieval + rerank pass, and beyond a handful the answer stops being
    # readable anyway. Overflow clauses are appended to the last sub-question
    # rather than dropped, so no part of the question goes unasked.
    limit = max(1, config.decomposition_max_sub_questions)
    if len(tidied) > limit:
        overflow = tidied[limit - 1:]
        tidied = tidied[: limit - 1] + [", ".join(overflow)]

    anchored = _apply_topic_anchor(tidied, config)
    return Decomposition(
        question=question,
        sub_questions=[
            SubQuestion(
                index=i,
                text=_ensure_question_mark(display),
                source_span=display,
                retrieval_text=_ensure_question_mark(query),
                anchor="" if query == display else query[len(display.rstrip("?").strip()):].strip(" ()"),
            )
            for i, (display, query) in enumerate(anchored)
        ],
        method="rule",
        rationale=f"{len(tidied)} coordinating clauses each open a new interrogative",
        ambiguous=bool(ambiguous),
        ambiguous_clauses=ambiguous,
    )


def _ensure_question_mark(text: str) -> str:
    text = text.strip()
    return text if text.endswith("?") else text + "?"


# --------------------------------------------------------------------------
# Topic anchoring
# --------------------------------------------------------------------------
# Pronouns whose referent lives in an EARLIER clause. A sub-question containing
# one of these cannot stand alone as a search query.
_DANGLING_PRONOUNS = frozenset({
    "it", "its", "they", "them", "their", "theirs",
    "this", "that", "these", "those", "one", "ones",
})
_ANCHOR_DROP = frozenset(_QUESTION_WORDS) | frozenset(_INTERROGATIVE_AUXILIARIES) | _STOPWORDS


def _topic_anchor(first_clause: str, max_words: int) -> str:
    """The question's topic, taken from its first clause.

    Content words only, in their original order, capped. No parsing and no
    model: question words, auxiliaries and stopwords are removed and what
    remains is the topic. "What is hypertension" leaves "hypertension";
    "Which medicines are first-line for treating high blood pressure" leaves
    "medicines first-line treating high blood pressure".
    """
    words = [w.strip(",?.\"'()-") for w in first_clause.split()]
    kept = [w for w in words if w and w.lower() not in _ANCHOR_DROP]
    return " ".join(kept[:max_words])


def _needs_anchor(clause: str, min_standalone_words: int) -> bool:
    """Can this clause be searched on its own?

    Two ways it cannot. It refers back to something ("how is IT dosed"), or it
    is too thin to identify a topic at all ("what is the maximum"). Anchoring
    is applied ONLY in those cases, because a sub-question that already names
    its own subject is better off without extra words competing for the
    reranker's attention.
    """
    words = [w.strip(",?.\"'()-").lower() for w in clause.split()]
    if any(w in _DANGLING_PRONOUNS for w in words):
        return True
    content = [w for w in words if w and w not in _ANCHOR_DROP]
    return len(content) < min_standalone_words


def _apply_topic_anchor(clauses: list[str], config: Config) -> list[tuple[str, str]]:
    """Attach the question's topic to sub-questions that cannot stand alone.

    WHY THIS IS NOT OPTIONAL. Splitting a question strands its pronouns. On
    this corpus, measured before anchoring was added:

        "what medication is typically used to manage it?"
            -> seasonal allergies, anxiety disorders, low back pain
        "how is it dosed?"
            -> albuterol, sumatriptan

    Both are worse than not splitting at all, because the merge would then
    inject those chunks into the answer. With the topic restored:

        "what medication is typically used to manage it (hypertension)?"
            -> hypertension Management, LISINOPRIL Indications and Usage

    which is precisely the chunk the whole exercise exists to recover.

    The anchor is derived by word filtering, so this stays deterministic: the
    same question always produces the same queries. Returns (display, query)
    pairs; they are equal when no anchor was needed.
    """
    if not clauses:
        return []

    anchor = _topic_anchor(clauses[0], config.decomposition_anchor_max_words)
    out: list[tuple[str, str]] = [(clauses[0], clauses[0])]

    for clause in clauses[1:]:
        if anchor and _needs_anchor(clause, config.decomposition_min_standalone_words):
            out.append((clause, f"{clause.rstrip('?').strip()} ({anchor})"))
        else:
            out.append((clause, clause))
    return out


# --------------------------------------------------------------------------
# Optional single classifier call
# --------------------------------------------------------------------------
DECOMPOSITION_SYSTEM_PROMPT = """You split a user's question into its distinct sub-questions. You do nothing else.

Return ONLY a JSON object, with no surrounding prose and no code fence:

{"multi_intent": true|false, "sub_questions": ["...", "..."]}

Rules:
- A sub-question is a SEPARATE thing the user wants to know. "What is X and how is it dosed" is two. "What are the signs and symptoms of X" is one - that conjunction joins two nouns, not two questions.
- Each sub-question must stand alone as a search query. Replace pronouns with the noun they refer to.
- Never invent a sub-question the user did not ask. Never answer anything.
- If there is only one intent, return {"multi_intent": false, "sub_questions": []}.
- At most 4 sub-questions."""


def classify_with_llm(
    question: str, provider, config: Config = CONFIG
) -> Decomposition | None:
    """ONE classification call, used only when the rules were unsure.

    Returns None on any failure - no key, API error, unparseable output - so
    the caller falls back to the rule result. A decomposition layer that breaks
    the pipeline when an optional call fails would be worse than one that never
    made the call.

    This is the ONLY place a model influences routing, it happens at most once
    per question, and its output is constrained to a list of sub-questions. It
    cannot select a tool, call anything, or change what happens downstream.
    """
    if provider is None or not provider.is_available():
        return None

    response = provider.generate(
        DECOMPOSITION_SYSTEM_PROMPT, f"Question: {question}\n\nJSON:"
    )
    if not response.ok or not response.text:
        logger.warning("DECOMPOSITION_LLM_FAILED: %s", response.error)
        return None

    payload = _extract_json(response.text)
    if payload is None:
        logger.warning(
            "DECOMPOSITION_LLM_UNPARSEABLE: %r", (response.text or "")[:200]
        )
        return None

    if not payload.get("multi_intent"):
        return Decomposition(
            question=question, method="llm",
            rationale="classifier reported a single intent",
        )

    raw = [str(s).strip() for s in payload.get("sub_questions", []) if str(s).strip()]
    raw = raw[: max(1, config.decomposition_max_sub_questions)]
    if len(raw) <= 1:
        return Decomposition(
            question=question, method="llm",
            rationale="classifier listed fewer than two sub-questions",
        )

    return Decomposition(
        question=question,
        sub_questions=[
            SubQuestion(index=i, text=_ensure_question_mark(t), source_span=t)
            for i, t in enumerate(raw)
        ],
        method="llm",
        rationale="classifier split a question the rules were unsure about",
    )


def _extract_json(text: str) -> dict | None:
    """Pull the first JSON object out of a model response."""
    cleaned = re.sub(r"^\s*```(?:json)?|```\s*$", "", text.strip(), flags=re.MULTILINE)
    match = re.search(r"\{.*\}", cleaned, re.DOTALL)
    if not match:
        return None
    try:
        payload = json.loads(match.group(0))
    except json.JSONDecodeError:
        return None
    return payload if isinstance(payload, dict) else None


def decompose(question: str, provider=None, config: Config = CONFIG) -> Decomposition:
    """Full decomposition step: rules first, one optional call if unsure.

    Every path through this function is logged, because a routing decision that
    is not visible in the log is a routing decision nobody can audit.
    """
    if not config.use_query_decomposition:
        return Decomposition(
            question=question, method="disabled",
            rationale="USE_QUERY_DECOMPOSITION is false",
        )

    # CLINICAL FACTORS FIRST. "Stage II HER2-positive breast cancer with no
    # prior chemotherapy - what are the treatment approaches?" is one sentence
    # with one question word, so the clause rules would leave it whole, yet it
    # bundles three factors that dilute each other in one reranking pass.
    from .clinical_factors import extract_factors, factor_queries, is_multi_factor

    factors = extract_factors(question) if config.use_factor_decomposition else []
    if factors and is_multi_factor(factors, config.factor_min_factors):
        queries = factor_queries(question, factors)
        if len(queries) > config.decomposition_max_sub_questions:
            logger.warning(
                "FACTOR_CAP: %d factors, keeping the first %d: dropped %s",
                len(queries), config.decomposition_max_sub_questions,
                [f.label for f, _ in queries[config.decomposition_max_sub_questions:]],
            )
            queries = queries[: config.decomposition_max_sub_questions]
        result = Decomposition(
            question=question,
            sub_questions=[
                SubQuestion(index=i, text=factor.label, source_span=factor.span,
                            retrieval_text=query, factor=factor)
                for i, (factor, query) in enumerate(queries)
            ],
            method="factor",
            rationale=f"{len(queries)} clinical factors named: "
                      + ", ".join(f"{f.kind}={f.label}" for f in factors),
            factors=factors,
        )
        logger.info("DECOMPOSITION: %s | %s", result.describe(), result.rationale)
        return result

    result = decompose_by_rule(question, config)
    result.factors = factors

    # The model is consulted only when the rules found a boundary they could
    # not settle AND concluded "single intent" - the case where a genuine
    # second intent could have been missed. If the rules already found a split,
    # they are trusted; a second opinion could only make the layer less
    # predictable for no measured gain.
    if (
        config.decomposition_llm_fallback
        and result.ambiguous
        and not result.is_multi_intent
    ):
        logger.info(
            "DECOMPOSITION_LLM_CONSULTED: rules unsure about %s for %r",
            result.ambiguous_clauses, question[:80],
        )
        from_llm = classify_with_llm(question, provider, config)
        if from_llm is not None:
            from_llm.ambiguous = True
            from_llm.ambiguous_clauses = list(result.ambiguous_clauses)
            from_llm.factors = factors
            result = from_llm

    logger.info("DECOMPOSITION: %s | %s", result.describe(), result.rationale)
    return result


# --------------------------------------------------------------------------
# Merging sub-question results
# --------------------------------------------------------------------------
@dataclass
class SubRetrieval:
    """What one sub-question's own full pipeline pass produced."""

    sub_question: SubQuestion
    selected: list = field(default_factory=list)      # gate-passing RetrievedChunk
    sections_included: list[str] = field(default_factory=list)
    tier_scores: dict[str, float] = field(default_factory=dict)
    rejected_tiers: dict[str, float] = field(default_factory=dict)
    top_score: float | None = None
    gated_out: bool = False        # retrieved chunks, but none survived the gate

    @property
    def is_empty(self) -> bool:
        return not self.selected


@dataclass
class MergedRetrieval:
    """The union of every sub-question's gate-passing chunks."""

    selected: list = field(default_factory=list)                   # RetrievedChunk
    sections_included: list[str] = field(default_factory=list)
    tier_scores: dict[str, float] = field(default_factory=dict)
    rejected_tiers: dict[str, float] = field(default_factory=dict)
    # chunk_id -> the sub-question labels that retrieved it. A chunk found by
    # two sub-questions is strong evidence and is labelled as answering both.
    chunk_sources: dict[str, list[str]] = field(default_factory=dict)
    sub_retrievals: list[SubRetrieval] = field(default_factory=list)

    @property
    def is_empty(self) -> bool:
        return not self.selected

    @property
    def contributing(self) -> list[SubRetrieval]:
        return [s for s in self.sub_retrievals if not s.is_empty]


def merge_sub_retrievals(
    sub_retrievals: list[SubRetrieval], config: Config = CONFIG
) -> MergedRetrieval:
    """Round-robin the sub-questions' chunks into one budgeted set.

    WHY ROUND-ROBIN AND NOT BY SCORE. Cross-encoder logits are produced per
    (query, passage) pair, so a score from sub-question 1 and a score from
    sub-question 3 are on different scales and mean different things. Sorting
    the union by raw score would hand every slot to whichever sub-question
    happened to score high - which is the dilution that splitting the question
    just eliminated, re-introduced one stage later.

    Taking each sub-question's rank-1 chunk, then each one's rank-2, and so on,
    is scale-free. It guarantees that every sub-intent that cleared its own gate
    is represented in the answer, which is the property being bought here.

    A chunk retrieved by more than one sub-question is kept once and credited to
    all of them.
    """
    merged = MergedRetrieval(sub_retrievals=list(sub_retrievals))
    contributing = [s for s in sub_retrievals if not s.is_empty]
    if not contributing:
        # Nothing cleared any gate. Still report what each pass saw, so the
        # refusal can name real scores instead of looking like an empty index.
        _aggregate_tier_scores(merged, sub_retrievals)
        return merged

    budget = config.max_context_blocks
    seen: dict[str, object] = {}
    max_depth = max(len(s.selected) for s in contributing)

    def take(sub: SubRetrieval, depth: int) -> None:
        """Credit sub's rank-`depth` chunk, admitting it if it is new."""
        item = sub.selected[depth]
        chunk_id = item.chunk.chunk_id
        labels = merged.chunk_sources.setdefault(chunk_id, [])
        if sub.sub_question.label not in labels:
            labels.append(sub.sub_question.label)
        if chunk_id not in seen:
            seen[chunk_id] = item
            merged.selected.append(item)

    # FAIR SHARE, STRICTLY. Each sub-question may contribute at most an equal
    # slice of the budget - its own best `share` chunks - and no more.
    #
    # Round-robin to exhaustion was tried first and was not enough. On the
    # four-part hypertension question it admitted a "seasonal allergies -
    # Management" chunk: sub-question 3's THIRD-best, which cleared its own
    # relative gate but is plainly irrelevant to hypertension. The context
    # budget (8 blocks) is simply larger than the amount of good material four
    # sub-questions produce, so any rule that keeps dealing until the budget is
    # full will eventually deal noise.
    #
    # Filling the leftover budget from the deeper ranks was also tried, and it
    # put the same chunk straight back - the leftovers ARE the tail. So the
    # budget is treated as a cap, not a quota: unused slots stay unused. That
    # trades a little context for the guarantee that a weak sub-question cannot
    # contribute more than its share of the answer, which is the property being
    # bought here.
    share = max(1, budget // len(contributing))
    for depth in range(min(share, max_depth)):
        for sub in contributing:
            if len(seen) >= budget:
                break
            if depth < len(sub.selected):
                take(sub, depth)

    # A chunk can also be credited to a sub-question whose copy did not fit in
    # the budget; record that too, so the tag is complete.
    kept_ids = {item.chunk.chunk_id for item in merged.selected}
    for sub in contributing:
        for item in sub.selected:
            chunk_id = item.chunk.chunk_id
            if chunk_id not in kept_ids:
                continue
            labels = merged.chunk_sources.setdefault(chunk_id, [])
            if sub.sub_question.label not in labels:
                labels.append(sub.sub_question.label)

    _aggregate_tier_scores(merged, sub_retrievals)

    # Section order follows the corpus-wide display order, exactly as the
    # single-pass path does - decomposition changes which chunks are present,
    # never how the answer is laid out.
    from .tier_selection import TIER_ORDER

    surviving = {item.chunk.source_tier for item in merged.selected}
    merged.sections_included = [t for t in TIER_ORDER if t in surviving]
    merged.sections_included += sorted(surviving - set(TIER_ORDER))

    logger.info(
        "DECOMPOSITION_MERGE: %d sub-question(s) contributed %d chunk(s) across %s",
        len(contributing), len(merged.selected), merged.sections_included,
    )
    return merged


def _aggregate_tier_scores(merged: MergedRetrieval, sub_retrievals: list[SubRetrieval]) -> None:
    """Best score per tier across all passes, and which tiers nothing accepted.

    Same meaning as the single-pass path: `tier_scores` covers every tier seen,
    and `rejected_tiers` is the subset no pass let through. A tier is accepted
    if ANY sub-question selected a chunk from it - so a tier rejected by one
    sub-question but accepted by another is not rejected overall.

    The first version counted a tier as rejected only if no pass had SCORED it,
    and since every pass scores every tier it retrieves, nothing was ever
    reported rejected: a legal tier at -11.29 showed as "included" in a
    hypertension answer it was nowhere near.
    """
    accepted = {
        item.chunk.source_tier for sub in sub_retrievals for item in sub.selected
    }
    for sub in sub_retrievals:
        for tier, score in sub.tier_scores.items():
            merged.tier_scores[tier] = max(
                merged.tier_scores.get(tier, float("-inf")), score
            )
    merged.rejected_tiers = {
        tier: score for tier, score in merged.tier_scores.items() if tier not in accepted
    }
