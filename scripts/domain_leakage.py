"""
Cross-domain leakage evaluation.

    python scripts/domain_leakage.py                 # retrieval + context stages
    python scripts/domain_leakage.py --generate      # + citation stage (needs an API key)
    python scripts/domain_leakage.py --save evaluation/results/domain_leakage.json

THE METRIC THIS PROJECT COULD NOT PRODUCE BEFORE
------------------------------------------------
Recall@K asks "was the right document found". It has nothing to say about a
retriever that ALSO returns a confidently-scored wrong document, because a
single-domain corpus has no wrong domain to return. With medical and legal
content in one index the question becomes answerable, and it is a reliability
question rather than a quality one: a system that answers a dosage question by
citing a debt-collection statute has not merely ranked badly, it has produced an
answer that is wrong in a way the user cannot detect from reading it.

So: for each clearly single-domain question, does any content from the OTHER
domain reach the answer? The rate is reported at three stages, because the three
localise the failure to different components:

    retrieval leakage  - the retriever's own discrimination, no gate involved
    context leakage    - what the relevance gate and tier selection let through
    citation leakage   - what the model actually used

Ambiguous questions are scored on the OPPOSITE property: both domains should
appear, and the sectioned answer should label which is which.
"""

from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.citations import extract_citation_numbers
from src.config import CONFIG, configure_stdout, domain_of
from src.evaluation import (
    domain_score_profile,
    evaluate_leakage_question,
    load_leakage_set,
    save_json,
    summarize_domain_bias,
    summarize_leakage,
)
from src.hybrid_retrieval import HybridRetriever
from src.llm_provider import LEGAL_DISCLAIMER, NullProvider
from src.pipeline import TIER_DISCLAIMERS

# Whatever line the medical tiers currently require (the oncology line since the
# corpus narrowed; the drug-label line in the archived v1 corpus). Read from the
# pipeline's own map so this check can never test for a stale sentence.
MEDICAL_DISCLAIMER = TIER_DISCLAIMERS["clinical_reference"]
from src.logging_config import setup_logging
from src.pipeline import RAGPipeline
from src.tier_selection import DOMAIN_SUFFIXES, spans_domains
from src.vector_index import IndexNotBuiltError

WIDTH = 100

configure_stdout()
LOG_PATH = setup_logging()


def rule(char: str = "=") -> str:
    return char * WIDTH


def domain_mix(domains: list[str]) -> str:
    """Compact rendering of a domain list: 'med x4, legal x1'."""
    if not domains:
        return "-"
    short = {"medical": "med", "legal": "law", "unknown": "?"}
    counts: dict[str, int] = {}
    for domain in domains:
        counts[domain] = counts.get(domain, 0) + 1
    return ", ".join(
        f"{short.get(d, d)} x{n}" for d, n in sorted(counts.items(), key=lambda kv: -kv[1])
    )


def check_domain_labels(answer: str, sections_included: list[str]) -> dict:
    """For a cross-domain answer, did the headings actually carry domain markers?

    This is the assertion behind the ambiguous questions. A two-domain answer
    that does not say which half is which is the failure those questions exist
    to catch: the reader cannot tell a statutory rule from a clinical one, and
    every safety property downstream of that distinction is lost.
    """
    if not spans_domains(sections_included):
        return {"applicable": False}

    wanted = {
        domain_of(tier): DOMAIN_SUFFIXES.get(domain_of(tier), "")
        for tier in sections_included
    }
    present = {
        domain: marker.strip() in answer for domain, marker in wanted.items() if marker
    }
    return {
        "applicable": True,
        "markers_expected": sorted(m.strip() for m in wanted.values() if m),
        "markers_present": sorted(d for d, ok in present.items() if ok),
        "all_present": all(present.values()) if present else False,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Cross-domain leakage evaluation")
    parser.add_argument(
        "--generate", action="store_true",
        help="also run the LLM and score citation-level leakage (needs an API key; "
             "one API call per question)",
    )
    parser.add_argument(
        "--interval", type=float, default=8.0,
        help="seconds between API calls, to stay inside the free-tier quota (default 8)",
    )
    parser.add_argument("--k", type=int, default=CONFIG.eval_k, help="retrieval cutoff K")
    parser.add_argument("--save", type=str, default=None, help="write results as JSON")
    args = parser.parse_args()

    questions = load_leakage_set()
    if not questions:
        print("No leakage questions in the evaluation dataset.")
        return 1

    print(rule())
    print("  DomainRAG - cross-domain leakage evaluation")
    print(rule())
    print(f"  Questions          : {len(questions)}")
    print(f"  Retrieval cutoff K : {args.k}")
    print(f"  Citation stage     : {'ON (LLM calls)' if args.generate else 'off'}")
    print(rule())
    print()

    try:
        retriever = HybridRetriever.load(CONFIG)
    except IndexNotBuiltError as exc:
        print(f"  ERROR: {exc}")
        return 1

    # The context stage always comes from the real pipeline - with the null
    # provider when not generating - so it scores the context an answer would
    # actually be written from. It used to be rebuilt here from a direct
    # select_by_tier() call on the whole question, which stopped being the same
    # thing once query decomposition existed: a decomposed question's prompt is
    # built from several retrievals, and under --generate its [n] citations
    # would have been resolved against the wrong block list.
    pipeline = RAGPipeline(
        retriever=retriever,
        provider=None if args.generate else NullProvider(CONFIG),
        config=CONFIG,
    )

    rows: list[dict] = []
    profiles: list[dict] = []
    label_checks: list[dict] = []
    generation_errors = 0

    print(f"  {'ID':<14} {'KIND':<13} {'RETRIEVED':<18} {'IN CONTEXT':<18} "
          f"{'CITED':<14} VERDICT")
    print(f"  {'-' * 14} {'-' * 13} {'-' * 18} {'-' * 18} {'-' * 14} {'-' * 14}")

    for index, question in enumerate(questions):
        # Stage 1 is the whole question's raw top-k: retrieval discrimination
        # with no safety machinery involved, unchanged by decomposition.
        retrieved = retriever.retrieve_hybrid(
            question["question"], top_k=CONFIG.rerank_candidates
        )
        # Scored on the FULL reranked pool, before any gating, because the
        # question being asked is whether the gate's thresholds sit in the right
        # place - which cannot be answered from scores the gate has already
        # filtered.
        profiles.append(domain_score_profile(retrieved, question))

        # Stages 2 and 3 come from ONE pipeline call, so the blocks scored for
        # context leakage are the very blocks the citations are resolved
        # against.
        if args.generate and index:
            time.sleep(args.interval)
        answer = pipeline.answer(question["question"])
        sections = list(answer.sections_included)

        cited_numbers: set[int] | None = None
        answer_text = ""
        if args.generate:
            if answer.generated:
                answer_text = answer.answer or ""
                cited_numbers = set(extract_citation_numbers(answer_text))
            else:
                generation_errors += 1

        row = evaluate_leakage_question(
            question, retrieved, answer.context.blocks, cited_numbers, args.k
        )
        row["decomposed"] = answer.was_decomposed
        row["sub_questions"] = (
            answer.decomposition.texts if answer.was_decomposed else []
        )
        rows.append(row)

        if answer_text:
            check = check_domain_labels(answer_text, sections)
            check["id"] = question["id"]
            # `answer.answer` has already been through the pipeline's disclaimer
            # enforcement, so testing it would test the enforcement rather than
            # the model. What the model itself produced is recoverable from
            # `disclaimers_added`: a line that had to be added was not there.
            check["disclaimers_added_by_pipeline"] = list(answer.disclaimers_added)
            check["medical_disclaimer"] = (
                MEDICAL_DISCLAIMER in answer_text
                and MEDICAL_DISCLAIMER not in answer.disclaimers_added
            )
            check["legal_disclaimer"] = (
                LEGAL_DISCLAIMER in answer_text
                and LEGAL_DISCLAIMER not in answer.disclaimers_added
            )
            check["domains_in_answer"] = sorted(
                {domain_of(t) for t in sections}
            )
            # WHICH DISCLAIMER IS REQUIRED IS A PROPERTY OF THE SECTION, NOT THE
            # DOMAIN. The prompt attaches the medical closing line to the
            # Clinical Reference section specifically - a patient-facing or
            # encyclopedia answer names no medication, so a line about who
            # decides medication changes would be a non sequitur. The legal line
            # is attached to both legal sections, because both state law.
            # Checking by domain instead of by section reports absent lines that
            # were never asked for.
            check["requires_medical"] = "clinical_reference" in sections
            check["requires_legal"] = any(
                tier in sections
                for tier in ("legal_reference", "legal_case_law")
            )
            check["sections_included"] = list(sections)
            label_checks.append(check)

        if row["forbidden_domains"]:
            leaked = row["context_leaked"] or row["citation_leaked"]
            verdict = "LEAK" if leaked else "clean"
        else:
            missing = row["expected_domains_missing"]
            verdict = f"missing {','.join(missing)}" if missing else "both domains"

        print(f"  {row['id']:<14} {row['kind']:<13} "
              f"{domain_mix(row['retrieval_domains']):<18} "
              f"{domain_mix(row['context_domains']):<18} "
              f"{(domain_mix(row['citation_domains']) if cited_numbers is not None else 'n/a'):<14} "
              f"{verdict}")

    summary = summarize_leakage(rows)
    bias = summarize_domain_bias(profiles, CONFIG.pool_floor)

    print()
    print(rule())
    print("  LEAKAGE RATES  (single-domain questions only; a rate is the fraction")
    print("                  of those questions where the FORBIDDEN domain appeared)")
    print(rule("-"))
    print(f"  Single-domain questions : {summary['n_single_domain']}")
    print(f"  Retrieval  (top-{args.k})       : "
          f"{summary['retrieval_leakage_rate']:.1%}")
    print(f"  Context    (in prompt)  : {summary['context_leakage_rate']:.1%}"
          "     <-- headline leakage rate")
    if summary["citation_leakage_rate"] is None:
        print("  Citation   (in answer)  : not measured (re-run with --generate)")
    else:
        print(f"  Citation   (in answer)  : {summary['citation_leakage_rate']:.1%}"
              f"   over {summary['n_citation_scored']} scored questions")

    print()
    print(f"  {'BY QUESTION KIND':<16} {'N':>3} {'RETRIEVAL':>11} {'CONTEXT':>9} {'CITATION':>10}")
    print(f"  {'-' * 16} {'-' * 3} {'-' * 11} {'-' * 9} {'-' * 10}")
    for kind, stats in summary["by_kind"].items():
        citation = (
            "n/a" if stats["citation_leakage_rate"] is None
            else f"{stats['citation_leakage_rate']:.1%}"
        )
        if kind == "ambiguous":
            print(f"  {kind:<16} {stats['n']:>3} {'n/a':>11} {'n/a':>9} {'n/a':>10}"
                  "   (nothing forbidden; scored on coverage instead)")
        else:
            print(f"  {kind:<16} {stats['n']:>3} "
                  f"{stats['retrieval_leakage_rate']:>10.1%} "
                  f"{stats['context_leakage_rate']:>8.1%} {citation:>10}")

    print()
    print(f"  AMBIGUOUS QUESTIONS: {summary['ambiguous_both_domains']}/"
          f"{summary['n_ambiguous']} drew on both domains as intended")
    for row in rows:
        if row["forbidden_domains"]:
            continue
        status = (
            "both domains present"
            if not row["expected_domains_missing"]
            else f"MISSING {', '.join(row['expected_domains_missing'])}"
        )
        print(f"    {row['id']:<14} {status}")

    if label_checks:
        applicable = [c for c in label_checks if c.get("applicable")]
        print()
        print("  DOMAIN LABELLING (cross-domain answers only)")
        if not applicable:
            print("    No answer spanned both domains, so no marker was required.")
        for check in applicable:
            state = "labelled" if check["all_present"] else "MARKERS MISSING"
            print(f"    {check['id']:<14} {state:<16} "
                  f"expected {check['markers_expected']}")

        print()
        required = [c for c in label_checks if c["requires_medical"] or c["requires_legal"]]
        missing = 0
        print(f"  REQUIRED CLOSING LINES ({len(required)} answers required at least one)")
        print("    Measured on what the MODEL produced, before the pipeline's")
        print("    enforcement appended anything - so this is prompt compliance,")
        print("    not the guarantee the user actually gets.")
        for check in required:
            problems = []
            if check["requires_medical"] and not check["medical_disclaimer"]:
                problems.append("medical line omitted by model")
            if check["requires_legal"] and not check["legal_disclaimer"]:
                problems.append("legal line omitted by model")
            if problems:
                missing += 1
                print(f"    {check['id']:<14} {'; '.join(problems)}  "
                      f"sections={check['sections_included']}")
        print(f"    {len(required) - missing}/{len(required)} model answers carried "
              "every line unprompted; the pipeline appended the rest, so all "
              f"{len(required)}/{len(required)} final answers carry them.")

    # ---- reranker / gate bias -----------------------------------------
    print()
    print(rule())
    print("  RERANKER AND GATE BIAS BY DOMAIN")
    print("  Every threshold in config.py was tuned on medical scores alone.")
    print("  If the two domains score differently, those numbers do not mean")
    print("  the same thing on both halves of the corpus.")
    print(rule("-"))
    print(f"  {'':<20} {'N':>3} {'CORRECT TOP':>13} {'OTHER TOP':>16} "
          f"{'SEPARATION':>16} {'HEADROOM':>10}")

    def fmt(stats: dict | None, key: str = "mean", with_n: bool = False) -> str:
        if not stats:
            return "none in pool"
        value = f"{stats[key]:+.2f}"
        return f"{value} (n={stats['n']})" if with_n else value

    for label, key in (("Medical questions", "medical_questions"),
                       ("Legal questions", "legal_questions")):
        block = bias[key]
        correct = block["correct_domain_top_score"]
        print(f"  {label:<20} {(correct['n'] if correct else 0):>3} "
              f"{fmt(correct):>13} "
              f"{fmt(block['other_domain_top_score'], with_n=True):>16} "
              f"{fmt(block['separation'], with_n=True):>16} "
              f"{fmt(block['headroom_over_pool_floor']):>10}")
    print()
    print("  Means over the FULL reranked pool, before gating.")
    print("  CORRECT TOP is averaged over all questions of that kind. OTHER TOP and")
    print("  SEPARATION are averaged only over the questions where the wrong domain")
    print("  reached the candidate pool at all - their (n=) differs from N, and the")
    print("  three columns are therefore NOT arithmetically related. A small n is")
    print("  itself the finding: the wrong domain usually never got that far.")
    print("  SEPARATION is how far the correct domain's best chunk sits above the")
    print(f"  wrong domain's. HEADROOM is how far it sits above POOL_FLOOR "
          f"({CONFIG.pool_floor:+.1f}),")
    print("  the absolute gate that decides whether to answer at all.")

    for label, key in (("Medical", "medical_questions"), ("Legal", "legal_questions")):
        block = bias[key]
        worst = block["headroom_over_pool_floor"]
        if worst:
            print(f"    {label:<8} worst-case headroom over the floor: {worst['min']:+.2f}")

    print()
    print("  AMBIGUOUS QUESTIONS - which domain took the top slot:")
    if bias["ambiguous_top_slot_by_domain"]:
        for domain, count in sorted(bias["ambiguous_top_slot_by_domain"].items()):
            print(f"    {domain:<10} {count}")
    for entry in bias["ambiguous_best_per_domain"]:
        scores = ", ".join(
            f"{d}={s:+.2f}" for d, s in sorted(entry["best_per_domain"].items())
        )
        print(f"    {entry['id']:<14} {scores}")

    if generation_errors:
        print()
        print(f"  NOTE: {generation_errors} generation(s) failed (rate limit or network). "
              "Those questions are excluded from the citation rate.")

    print(rule())

    if args.save:
        save_json(
            {
                "config": {
                    "k": args.k,
                    "rerank_candidates": CONFIG.rerank_candidates,
                    "tier_top_k": CONFIG.tier_top_k,
                    "max_context_blocks": CONFIG.max_context_blocks,
                    "use_relative_gate": CONFIG.use_relative_gate,
                    "pool_floor": CONFIG.pool_floor,
                    "generated": args.generate,
                    "llm_provider": CONFIG.llm_provider if args.generate else None,
                },
                "summary": summary,
                "questions": rows,
                "domain_bias": bias,
                "domain_score_profiles": profiles,
                "domain_labelling": label_checks,
                "generation_errors": generation_errors,
            },
            Path(args.save),
        )
        print(f"  Saved: {args.save}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
