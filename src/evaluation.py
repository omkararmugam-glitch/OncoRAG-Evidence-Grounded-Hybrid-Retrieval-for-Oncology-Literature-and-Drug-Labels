"""
Retrieval evaluation core.

Shared by scripts/evaluate.py (one configuration, printed as a table) and
scripts/run_experiments.py (many configurations, saved as JSON + markdown), so
both report numbers computed by exactly the same code.

Metrics are computed at the DOCUMENT level. The eval set says which document
should answer each question; a retrieved chunk counts as a hit when its
document_id is in that question's relevant_documents. Chunk-level judgements
would need per-chunk relevance labels, which this dataset does not carry.

Unanswerable questions (answerable: false) have no relevant documents, so
recall, precision and MRR are undefined for them - averaging them in as zeros
would drag every method down by a constant and tell you nothing. They are
excluded from the retrieval table and evaluated separately, on whether the
system declines to answer.
"""

from __future__ import annotations

import json
import time
from dataclasses import dataclass, field, asdict
from pathlib import Path

from .config import CONFIG
from .logging_config import get_logger

logger = get_logger(__name__)

METHODS: list[tuple[str, str]] = [
    ("bm25", "BM25-only"),
    ("vector", "Vector-only"),
    ("hybrid", "Hybrid (RRF)"),
    ("hybrid_rerank", "Hybrid + Rerank"),
]


# ---------------------------------------------------------------- dataset
def load_eval_set(path: Path | str | None = None) -> list[dict]:
    """Load the evaluation questions, defaulting every optional field."""
    path = Path(path or CONFIG.eval_dataset_path)
    if not path.exists():
        raise FileNotFoundError(f"Evaluation dataset not found: {path}")

    payload = json.loads(path.read_text(encoding="utf-8"))
    questions = payload["questions"]

    for question in questions:
        question.setdefault("relevant_documents", [])
        question.setdefault("tier", "unknown")
        question.setdefault("type", "unknown")
        question.setdefault("span", "single")
        # Back-compatible: an older dataset without the flag is answerable
        # exactly when it names at least one relevant document.
        question.setdefault("answerable", bool(question["relevant_documents"]))

    # Consistency guard - a mislabelled row silently corrupts every metric.
    for question in questions:
        has_docs = bool(question["relevant_documents"])
        if question["answerable"] != has_docs:
            raise ValueError(
                f"{question['id']}: answerable={question['answerable']} but "
                f"relevant_documents has {len(question['relevant_documents'])} "
                "entries. An answerable question needs at least one; an "
                "unanswerable one must have none."
            )
    return questions


def load_leakage_set(path: Path | str | None = None) -> list[dict]:
    """Load the cross-domain leakage questions.

    Kept SEPARATE from `load_eval_set` deliberately. The two sets answer
    different questions and are scored by different code: the retrieval set asks
    "was the right document found", the leakage set asks "was a wrong-DOMAIN
    document used". Merging them would silently change the denominator of every
    recall/precision/MRR number this project has recorded, so a reader could no
    longer compare a run made today against the numbers in the README.

    Returns [] for a dataset written before this category existed, so an older
    eval file still loads.
    """
    path = Path(path or CONFIG.eval_dataset_path)
    if not path.exists():
        raise FileNotFoundError(f"Evaluation dataset not found: {path}")

    payload = json.loads(path.read_text(encoding="utf-8"))
    questions = payload.get("leakage_questions", [])

    for question in questions:
        question.setdefault("expected_domains", [])
        question.setdefault("forbidden_domains", [])
        question.setdefault("kind", "unknown")

        # A leakage question with neither expectation asserts nothing, which
        # would show up as a silent pass rather than as the authoring mistake
        # it is.
        if not question["expected_domains"]:
            raise ValueError(
                f"{question['id']}: expected_domains is empty, so this question "
                "cannot pass or fail. Every leakage question must name at least "
                "one domain it should draw on."
            )
        overlap = set(question["expected_domains"]) & set(question["forbidden_domains"])
        if overlap:
            raise ValueError(
                f"{question['id']}: {sorted(overlap)} is listed as both expected "
                "and forbidden."
            )
    return questions


def split_answerable(questions: list[dict]) -> tuple[list[dict], list[dict]]:
    return (
        [q for q in questions if q["answerable"]],
        [q for q in questions if not q["answerable"]],
    )


# ---------------------------------------------------------------- metrics
def evaluate_question(retrieved: list, relevant: set[str], k: int) -> dict[str, float]:
    """Recall/Precision/MRR/Hit for one question against one method."""
    top = retrieved[:k]
    retrieved_docs = [item.chunk.document_id for item in top]

    hits = [doc for doc in retrieved_docs if doc in relevant]
    # Recall counts DISTINCT relevant documents found: three chunks from the
    # same correct document is still one document found.
    found = set(hits)

    reciprocal_rank = 0.0
    for position, doc in enumerate(retrieved_docs, start=1):
        if doc in relevant:
            reciprocal_rank = 1.0 / position
            break

    return {
        "recall": len(found) / len(relevant) if relevant else 0.0,
        "precision": len(hits) / len(top) if top else 0.0,
        "mrr": reciprocal_rank,
        "hit": 1.0 if hits else 0.0,
    }


def mean(values: list[float]) -> float:
    return sum(values) / len(values) if values else 0.0


# --------------------------------------------------------------------------
# Confidence intervals
# --------------------------------------------------------------------------
# WHY WILSON AND NOT THE NORMAL APPROXIMATION.
#
# At 24 documents the evaluation set had 59 answerable questions and the
# metrics were routinely 1.00 or 0.00. The textbook interval
# p +/- 1.96*sqrt(p(1-p)/n) has width ZERO at p = 1.0, which reports "100% hit
# rate, +/- 0" on 24 questions - a claim that is not merely imprecise but
# false. At 4,000 documents the evaluation sets are bigger but still samples,
# and the headline numbers are still near the boundaries, so the interval
# has to behave there.
#
# The Wilson score interval is defined at p = 0 and p = 1, where it gives a
# one-sided bound rather than nothing: 24/24 successes is 86.2%-100%, which is
# the honest statement. It is also what makes "hybrid+rerank beats hybrid"
# checkable - two metrics whose intervals overlap are not distinguishable at
# this sample size, and saying so is part of reporting them.
#
# For MEAN-OF-PROPORTION metrics (recall and precision, which are per-question
# fractions rather than successes), a binomial interval is not strictly
# correct; `interval_for_mean` uses the standard error of the mean instead and
# is labelled differently in the output, so the two are never confused.
Z_95 = 1.959963984540054


def wilson_interval(successes: int, trials: int, z: float = Z_95) -> tuple[float, float]:
    """Wilson score interval for a proportion. Returns (low, high) in 0..1."""
    if trials <= 0:
        return (0.0, 0.0)
    proportion = successes / trials
    denominator = 1 + z * z / trials
    centre = proportion + z * z / (2 * trials)
    spread = z * ((proportion * (1 - proportion) / trials
                   + z * z / (4 * trials * trials)) ** 0.5)
    low = (centre - spread) / denominator
    high = (centre + spread) / denominator
    return (max(0.0, low), min(1.0, high))


def interval_for_mean(values: list[float], z: float = Z_95) -> tuple[float, float]:
    """Normal interval on the mean of per-question scores.

    Used for recall and precision, which are averages of fractions rather than
    counts of successes, so a binomial interval does not apply to them.
    """
    n = len(values)
    if n == 0:
        return (0.0, 0.0)
    if n == 1:
        return (values[0], values[0])
    average = mean(values)
    variance = sum((v - average) ** 2 for v in values) / (n - 1)
    half = z * (variance / n) ** 0.5
    return (max(0.0, average - half), min(1.0, average + half))


def format_interval(low: float, high: float, digits: int = 3) -> str:
    return f"[{low:.{digits}f}, {high:.{digits}f}]"


@dataclass
class MethodResult:
    method: str
    label: str
    recall: float
    precision: float
    mrr: float
    hit_rate: float
    ms_per_query: float
    n_questions: int
    per_question: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        data = asdict(self)
        data.pop("per_question")
        return data


def evaluate_method(
    retriever,
    questions: list[dict],
    method: str,
    k: int,
    label: str | None = None,
) -> MethodResult:
    """Run one retrieval method over the answerable questions."""
    scores: dict[str, list[float]] = {"recall": [], "precision": [], "mrr": [], "hit": []}
    per_question: dict[str, dict] = {}

    started = time.perf_counter()
    for question in questions:
        relevant = set(question["relevant_documents"])
        retrieved = retriever.retrieve(question["question"], method=method, top_k=k)
        metrics = evaluate_question(retrieved, relevant, k)
        for name, value in metrics.items():
            scores[name].append(value)
        per_question[question["id"]] = {
            "metrics": metrics,
            "top_docs": [item.chunk.document_id for item in retrieved[:k]],
            "top_score": float(retrieved[0].score) if retrieved else None,
        }
    elapsed = time.perf_counter() - started

    return MethodResult(
        method=method,
        label=label or dict(METHODS).get(method, method),
        recall=mean(scores["recall"]),
        precision=mean(scores["precision"]),
        mrr=mean(scores["mrr"]),
        hit_rate=mean(scores["hit"]),
        ms_per_query=elapsed / len(questions) * 1000.0 if questions else 0.0,
        n_questions=len(questions),
        per_question=per_question,
    )


def run_comparison(
    retriever,
    questions: list[dict],
    k: int,
    methods: list[tuple[str, str]] | None = None,
    progress: bool = False,
) -> dict[str, MethodResult]:
    """Run every retrieval method over the same answerable question set."""
    answerable, _ = split_answerable(questions)
    results: dict[str, MethodResult] = {}

    for method, label in methods or METHODS:
        if progress:
            print(f"  Running {label:<18} ", end="", flush=True)
        result = evaluate_method(retriever, answerable, method, k, label)
        results[method] = result
        if progress:
            print(f"done ({result.ms_per_query:.1f} ms/query)")
        logger.info(
            "%s @k=%d: recall=%.3f precision=%.3f mrr=%.3f hit=%.3f",
            label, k, result.recall, result.precision, result.mrr, result.hit_rate,
        )
    return results


# ------------------------------------------------------- abstention analysis
def score_separation(
    retriever, questions: list[dict], k: int, method: str = "hybrid_rerank"
) -> dict:
    """Compare top-1 relevance scores for answerable vs unanswerable questions.

    A retriever always returns its nearest neighbours - it cannot "return
    nothing" - so an out-of-scope question still produces chunks. What should
    differ is confidence. If reranker scores separate the two groups cleanly,
    a score threshold is a viable second line of defence behind the prompt's
    refusal instruction. If they overlap, the prompt is doing all the work,
    which is worth knowing and stating honestly.
    """
    answerable, unanswerable = split_answerable(questions)

    def top_scores(subset: list[dict]) -> list[float]:
        values = []
        for question in subset:
            retrieved = retriever.retrieve(question["question"], method=method, top_k=k)
            if retrieved:
                values.append(float(retrieved[0].score))
        return values

    answerable_scores = top_scores(answerable)
    unanswerable_scores = top_scores(unanswerable)

    return {
        "method": method,
        "answerable": {
            "n": len(answerable_scores),
            "mean_top_score": mean(answerable_scores),
            "min_top_score": min(answerable_scores) if answerable_scores else None,
        },
        "unanswerable": {
            "n": len(unanswerable_scores),
            "mean_top_score": mean(unanswerable_scores),
            "max_top_score": max(unanswerable_scores) if unanswerable_scores else None,
        },
        "cleanly_separable": bool(
            answerable_scores
            and unanswerable_scores
            and min(answerable_scores) > max(unanswerable_scores)
        ),
    }


def check_abstention(
    pipeline, questions: list[dict], min_interval_seconds: float = 0.0
) -> dict:
    """Ask the unanswerable questions end to end and classify each outcome.

    Every question ends in exactly one of four states, and they are counted
    separately because they are different quantities:

        gate      - refused IN CODE by the relevance gate; no model call made
        llm       - reached the model, which declined
        answered  - reached the model, which did not decline (a failure)
        error     - generation never happened (rate limit, network, no key)

    Two rates are reported and must never be conflated:

        gate_only_rate  = gate / n
        end_to_end_rate = (gate + llm) / (n - error)

    AN EARLIER VERSION OF THIS FUNCTION MIS-SCORED BOTH HALVES. It treated every
    answer with generated=False as an infrastructure error - but a gate refusal
    also has generated=False, so the gate's refusals were silently dropped from
    the denominator instead of counted. And it recognised a model refusal only
    by the fixed sentence in GROUNDED_SYSTEM_PROMPT, which the multi-tier
    prompt (the default answer path) did not ask for, so refusals written in the
    model's own words were scored as answers. Both are fixed: gate refusals are
    identified by error == "relevance_gate", and both prompts now require the
    same refusal sentence.
    """
    from .pipeline import INSUFFICIENT_CONTEXT_MESSAGE

    _, unanswerable = split_answerable(questions)
    marker = INSUFFICIENT_CONTEXT_MESSAGE.lower().rstrip(".")

    rows = []
    made_call = False
    for question in unanswerable:
        # Pace only between requests that actually reach the model: a gate
        # refusal makes no API call, so it needs no spacing. Retrying after a
        # 429 still consumes quota, so spacing is cheaper than leaning on retries.
        if made_call and min_interval_seconds > 0:
            time.sleep(min_interval_seconds)

        answer = pipeline.answer(question["question"])
        made_call = answer.error != "relevance_gate"

        if answer.error == "relevance_gate":
            outcome = "gate"
        elif not answer.generated:
            # Infrastructure failure, NOT a failure to abstain: excluded from
            # the end-to-end rate and reported separately.
            outcome = "error"
            logger.warning(
                "Abstention check %s: generation failed (%s)",
                question["id"], answer.error,
            )
        elif marker in (answer.answer or "").lower():
            outcome = "llm"
        else:
            outcome = "answered"

        rows.append({
            "id": question["id"],
            "question": question["question"],
            "outcome": outcome,
            # Kept for readers of older result files: True/False/None.
            "abstained": None if outcome == "error" else outcome in ("gate", "llm"),
            "generated": answer.generated,
            "gate_score": answer.gate_score,
            "error": answer.error if outcome == "error" else None,
            "note": question.get("note", ""),
            "answer_preview": (answer.answer or "")[:200],
        })
        logger.info("Abstention check %s: %s", question["id"], outcome)

    counts = {k: sum(1 for r in rows if r["outcome"] == k)
              for k in ("gate", "llm", "answered", "error")}
    n = len(rows)
    scored = n - counts["error"]

    return {
        "n": n,
        "n_scored": scored,
        "n_errors": counts["error"],
        "gate_refused": counts["gate"],
        "llm_refused": counts["llm"],
        "answered": counts["answered"],
        "gate_only_rate": counts["gate"] / n if n else 0.0,
        "end_to_end_refused": counts["gate"] + counts["llm"],
        "end_to_end_rate": (counts["gate"] + counts["llm"]) / scored if scored else 0.0,
        "questions": rows,
    }


# --------------------------------------------------- cross-domain leakage
# Leakage is measured at THREE stages, not one, because the three answer
# different engineering questions and only the last one is what a user sees:
#
#   retrieval  - a wrong-domain chunk was in the top-k the retriever returned.
#                This is the raw discriminative power of embeddings + BM25 + the
#                cross-encoder, with no safety machinery involved at all.
#   context    - a wrong-domain chunk survived the relevance gate and tier
#                selection and was placed in the prompt. The difference between
#                this and the previous number is exactly what the gate bought.
#   citation   - the model actually cited a wrong-domain block in its answer.
#                The difference between this and the previous number is what the
#                prompt's domain-discipline rules bought.
#
# Reporting only the last would hide which layer is doing the work, and would
# make a system that leaks badly at retrieval but is rescued by the prompt look
# identical to one that never retrieved the wrong domain in the first place.
def evaluate_leakage_question(
    question: dict,
    retrieved: list,
    context_blocks: list,
    cited_numbers: set[int] | None,
    k: int,
) -> dict:
    """Score one leakage question at all three stages."""
    from .config import domain_of

    forbidden = set(question.get("forbidden_domains", []))
    expected = set(question.get("expected_domains", []))

    def domains_of(items, attr: str) -> list[str]:
        return [domain_of(getattr(item, attr)) for item in items]

    retrieval_domains = [
        domain_of(item.chunk.source_tier) for item in retrieved[:k]
    ]
    context_domains = domains_of(context_blocks, "source_tier")

    cited_blocks = (
        [b for b in context_blocks if b.number in cited_numbers]
        if cited_numbers is not None
        else []
    )
    citation_domains = domains_of(cited_blocks, "source_tier")

    def leaked(domains: list[str]) -> list[str]:
        return sorted({d for d in domains if d in forbidden})

    return {
        "id": question["id"],
        "kind": question.get("kind", "unknown"),
        "question": question["question"],
        "expected_domains": sorted(expected),
        "forbidden_domains": sorted(forbidden),
        "retrieval_domains": retrieval_domains,
        "context_domains": context_domains,
        "citation_domains": citation_domains,
        "retrieval_leaked": leaked(retrieval_domains),
        "context_leaked": leaked(context_domains),
        "citation_leaked": leaked(citation_domains),
        # For an ambiguous question there is nothing to leak; what matters is
        # whether BOTH domains actually made it into the answer, which is the
        # opposite failure and needs its own field rather than a repurposed one.
        "expected_domains_present": sorted(expected & set(context_domains)),
        "expected_domains_missing": sorted(expected - set(context_domains)),
        "scored_citations": cited_numbers is not None,
    }


def summarize_leakage(rows: list[dict]) -> dict:
    """Aggregate per-question leakage rows into rates, by stage and by kind."""
    single = [r for r in rows if r["forbidden_domains"]]
    ambiguous = [r for r in rows if not r["forbidden_domains"]]
    cited_scored = [r for r in single if r["scored_citations"]]

    def rate(subset: list[dict], field_name: str) -> float:
        return mean([1.0 if r[field_name] else 0.0 for r in subset])

    by_kind: dict[str, dict] = {}
    for kind in sorted({r["kind"] for r in rows}):
        subset = [r for r in rows if r["kind"] == kind]
        gated = [r for r in subset if r["forbidden_domains"]]
        scored = [r for r in gated if r["scored_citations"]]
        by_kind[kind] = {
            "n": len(subset),
            "retrieval_leakage_rate": rate(gated, "retrieval_leaked"),
            "context_leakage_rate": rate(gated, "context_leaked"),
            "citation_leakage_rate": rate(scored, "citation_leaked") if scored else None,
            "n_citation_scored": len(scored),
        }

    return {
        "n_questions": len(rows),
        "n_single_domain": len(single),
        "n_ambiguous": len(ambiguous),
        # THE HEADLINE NUMBER. "How often does the wrong-domain tier get
        # included for a clearly single-domain question", measured where the
        # user would see it: in the prompt the answer was written from.
        "context_leakage_rate": rate(single, "context_leaked"),
        "retrieval_leakage_rate": rate(single, "retrieval_leaked"),
        "citation_leakage_rate": (
            rate(cited_scored, "citation_leaked") if cited_scored else None
        ),
        "n_citation_scored": len(cited_scored),
        "ambiguous_both_domains": sum(
            1 for r in ambiguous if not r["expected_domains_missing"]
        ),
        "by_kind": by_kind,
    }


# ------------------------------------------------- reranker / gate domain bias
# The cross-encoder was never tuned on this corpus, but every THRESHOLD in
# config.py was: pool_floor, absolute_floor and relative_margin were all read
# off score distributions measured when the only content was medical. If legal
# passages systematically score higher or lower than medical ones, those numbers
# quietly mean something different in the new half of the corpus - a floor that
# was conservative for drug labels could be strict enough to refuse answerable
# legal questions, or loose enough to admit noise.
#
# So the scores are compared directly: for each question, the best score the
# CORRECT domain achieved, and the best the other domain achieved.
def domain_score_profile(retrieved: list, question: dict) -> dict:
    """Best rerank score per domain for one question, plus the margin between."""
    from .config import domain_of

    best: dict[str, float] = {}
    for item in retrieved:
        score = item.rerank_score if item.rerank_score is not None else item.score
        domain = domain_of(item.chunk.source_tier)
        if domain not in best or score > best[domain]:
            best[domain] = float(score)

    expected = set(question.get("expected_domains", []))
    forbidden = set(question.get("forbidden_domains", []))
    expected_best = max((best[d] for d in expected if d in best), default=None)
    forbidden_best = max((best[d] for d in forbidden if d in best), default=None)

    return {
        "id": question["id"],
        "kind": question.get("kind", "unknown"),
        "best_per_domain": best,
        "expected_best": expected_best,
        "forbidden_best": forbidden_best,
        # How much daylight there is between the right domain and the wrong one.
        # This is the quantity a threshold has to fit inside, so a domain with a
        # systematically smaller margin is the one at risk.
        "separation": (
            expected_best - forbidden_best
            if expected_best is not None and forbidden_best is not None
            else None
        ),
    }


def summarize_domain_bias(profiles: list[dict], pool_floor: float) -> dict:
    """Compare the two domains' score distributions and headroom over the gate."""
    def stats(subset: list[dict], key: str) -> dict | None:
        values = [p[key] for p in subset if p.get(key) is not None]
        if not values:
            return None
        return {
            "n": len(values),
            "mean": mean(values),
            "min": min(values),
            "max": max(values),
        }

    medical = [p for p in profiles if p["kind"] == "medical_only"]
    legal = [p for p in profiles if p["kind"] == "legal_only"]
    ambiguous = [p for p in profiles if p["kind"] == "ambiguous"]

    def headroom(subset: list[dict]) -> dict | None:
        values = [
            p["expected_best"] - pool_floor
            for p in subset
            if p["expected_best"] is not None
        ]
        if not values:
            return None
        return {"mean": mean(values), "min": min(values)}

    # On an ambiguous question both domains are legitimate, so which one takes
    # the top slot is the most direct read on preference there is.
    ambiguous_winner: dict[str, int] = {}
    for profile in ambiguous:
        best = profile["best_per_domain"]
        if not best:
            continue
        winner = max(best, key=best.get)
        ambiguous_winner[winner] = ambiguous_winner.get(winner, 0) + 1

    return {
        "pool_floor": pool_floor,
        "medical_questions": {
            "correct_domain_top_score": stats(medical, "expected_best"),
            "other_domain_top_score": stats(medical, "forbidden_best"),
            "separation": stats(medical, "separation"),
            "headroom_over_pool_floor": headroom(medical),
        },
        "legal_questions": {
            "correct_domain_top_score": stats(legal, "expected_best"),
            "other_domain_top_score": stats(legal, "forbidden_best"),
            "separation": stats(legal, "separation"),
            "headroom_over_pool_floor": headroom(legal),
        },
        "ambiguous_top_slot_by_domain": ambiguous_winner,
        "ambiguous_best_per_domain": [
            {"id": p["id"], "best_per_domain": p["best_per_domain"]} for p in ambiguous
        ],
    }


# ------------------------------------------------------------------ output
def comparison_markdown_table(results: dict[str, MethodResult], k: int) -> str:
    lines = [
        f"| Method | Recall@{k} | Precision@{k} | MRR | Hit Rate@{k} | ms/query |",
        "| --- | ---: | ---: | ---: | ---: | ---: |",
    ]
    for method, _label in METHODS:
        if method not in results:
            continue
        r = results[method]
        lines.append(
            f"| {r.label} | {r.recall:.3f} | {r.precision:.3f} | "
            f"{r.mrr:.3f} | {r.hit_rate:.3f} | {r.ms_per_query:.1f} |"
        )
    return "\n".join(lines)


def save_json(payload: dict, path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    logger.info("Wrote %s", path)
    return path


def evaluate_required_sections(retrieved: list, question: dict) -> dict | None:
    """Section-level assertion, stricter than document-level recall.

    Document recall passes as soon as ANY chunk of the right document reaches
    the prompt. That cannot distinguish "found the right document" from "found
    the right part of it" - and the latter is what several diagnosed bugs were
    actually about. A question may declare:

        "required_sections": {"clinical_reference/lisinopril": ["Indications"]}

    meaning: a chunk from that document whose section starts with one of those
    prefixes must have reached the prompt.

    Returns None when the question declares no requirement.
    """
    required = question.get("required_sections")
    if not required:
        return None

    present = {
        (item.chunk.document_id, (item.chunk.section or ""))
        for item in retrieved
    }

    checks = []
    for document_id, prefixes in required.items():
        wanted = tuple(p.lower() for p in prefixes)
        sections_found = sorted(
            section for doc, section in present if doc == document_id
        )
        satisfied = any(
            section.lower().startswith(wanted) for section in sections_found
        )
        checks.append({
            "document": document_id,
            "required_section_prefixes": list(prefixes),
            "sections_actually_retrieved": sections_found,
            "document_present": bool(sections_found),
            "satisfied": satisfied,
        })

    return {
        "passed": all(c["satisfied"] for c in checks),
        "checks": checks,
    }
