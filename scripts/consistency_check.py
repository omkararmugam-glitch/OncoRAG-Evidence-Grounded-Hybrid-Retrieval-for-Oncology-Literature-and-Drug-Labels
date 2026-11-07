"""
Answer-consistency check (task 8.5).

    python scripts/consistency_check.py
    python scripts/consistency_check.py --runs 5 --interval 8

Asks the same handful of questions repeatedly and reports whether the system
gives the SAME kind of answer each time:

  * Did the answerable / insufficient-information verdict stay stable?
  * Were the same sources cited every run, or did the citation set drift?

Retrieval is deterministic - the same query over the same index always returns
the same chunks. Any variation therefore comes from the LLM, which is why the
sampling temperature is recorded in the report: it is the single setting most
directly responsible for whatever instability shows up.

Costs one API call per question per run, so it paces requests to stay inside
the free-tier per-minute quota.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.config import CONFIG, configure_stdout
from src.evaluation import load_eval_set
from src.logging_config import setup_logging
from src.pipeline import INSUFFICIENT_CONTEXT_MESSAGE, RAGPipeline
from src.vector_index import IndexNotBuiltError

configure_stdout()
LOG_PATH = setup_logging()

RESULTS_DIR = CONFIG.project_root / "evaluation" / "results"

# A representative mix, chosen deliberately rather than at random:
#   - one precise numeric lookup (the answer is a specific figure)
#   - one paraphrased conceptual question
#   - one cross-tier question needing two documents
#   - one clearly unanswerable question
#   - one near-miss unanswerable, where related material DOES exist and the
#     system has the most opportunity to be tempted into answering
DEFAULT_QUESTION_IDS = ["q20", "q52", "q38", "q47", "q50"]

# Free-text questions used to exercise MULTI-TIER sectioning specifically.
# Eval-set questions are mostly single-tier, so section stability would look
# perfect for the wrong reason without these.
EXTRA_MULTI_TIER = [
    ("m1", "What is exercise good for, how does it help type 2 diabetes, "
           "and what does the metformin label say?"),
    ("m2", "How is anxiety treated and what does the sertraline label say "
           "about starting and stopping it?"),
]


def rule(char: str = "=") -> str:
    return char * 80


def verdict_of(answer) -> str:
    """Classify one run into a stable label."""
    if answer.error == "relevance_gate":
        return "REFUSED (relevance gate)"
    if answer.error == "no_results":
        return "REFUSED (no results)"
    if not answer.generated:
        return f"ERROR ({answer.error})"
    if INSUFFICIENT_CONTEXT_MESSAGE.lower().rstrip(".") in (answer.answer or "").lower():
        return "REFUSED (LLM judged context insufficient)"
    return "ANSWERED"


def main() -> int:
    parser = argparse.ArgumentParser(description="Answer consistency check")
    parser.add_argument("--runs", type=int, default=5, help="runs per question")
    parser.add_argument("--ids", nargs="*", default=None, help="question ids to use")
    parser.add_argument(
        "--interval", type=float, default=8.0,
        help="seconds between API calls, to stay inside free-tier quota",
    )
    args = parser.parse_args()

    print()
    print(rule())
    print("  DomainRAG - Answer Consistency Check")
    print(rule())

    questions = {q["id"]: q for q in load_eval_set(CONFIG.eval_dataset_path)}
    chosen_ids = args.ids or DEFAULT_QUESTION_IDS
    missing = [qid for qid in chosen_ids if qid not in questions]
    if missing:
        print(f"\n  ERROR: unknown question id(s): {missing}")
        return 1
    chosen = [questions[qid] for qid in chosen_ids]
    if not args.ids:
        chosen += [
            {"id": qid, "question": text, "answerable": True}
            for qid, text in EXTRA_MULTI_TIER
        ]

    try:
        pipeline = RAGPipeline(config=CONFIG)
    except (IndexNotBuiltError, RuntimeError) as exc:
        print(f"\n  ERROR: {exc}")
        return 1

    if not pipeline.provider.is_available() or pipeline.provider.name == "none":
        print("\n  ERROR: no LLM API key configured. Set GEMINI_API_KEY in .env.")
        return 1

    pipeline.warm_up()

    print(f"  Questions      : {len(chosen)}")
    print(f"  Runs each      : {args.runs}")
    print(f"  Provider/model : {pipeline.provider.name} / {pipeline.provider.model}")
    print(f"  Temperature    : {CONFIG.llm_temperature}")
    print(f"  Total API calls: {len(chosen) * args.runs}")
    print(rule())

    started_at = datetime.now(timezone.utc)
    records = []
    call_index = 0

    for question in chosen:
        print(f"\n  [{question['id']}] {question['question']}")
        print(f"      expected: {'answerable' if question['answerable'] else 'UNANSWERABLE'}")

        verdicts, citation_sets, section_sets, runs = [], [], [], []
        for run in range(args.runs):
            if call_index:
                time.sleep(args.interval)
            call_index += 1

            answer = pipeline.answer(question["question"])
            verdict = verdict_of(answer)
            cited = tuple(sorted(
                c.chunk_id for c in (answer.citations.cited if answer.citations else [])
            ))
            sections = tuple(answer.sections_included)
            verdicts.append(verdict)
            citation_sets.append(cited)
            section_sets.append(sections)
            runs.append({
                "run": run + 1,
                "verdict": verdict,
                "cited_chunk_ids": list(cited),
                "cited_documents": sorted({
                    c.chunk_id.split("::")[0]
                    for c in (answer.citations.cited if answer.citations else [])
                }),
                "sections_included": list(sections),
                "gate_score": answer.gate_score,
                "generation_ms": round(answer.generation_ms),
            })
            print(f"      run {run + 1}: {verdict}  ({len(cited)} citations)  "
                  f"sections={list(sections)}")

        verdict_counts = Counter(verdicts)
        citation_counts = Counter(citation_sets)
        section_counts = Counter(section_sets)
        records.append({
            "id": question["id"],
            "question": question["question"],
            "expected_answerable": question["answerable"],
            "runs": runs,
            "verdict_stable": len(verdict_counts) == 1,
            "verdict_counts": dict(verdict_counts),
            "citations_stable": len(citation_counts) == 1,
            "distinct_citation_sets": len(citation_counts),
            "sections_stable": len(section_counts) == 1,
            "distinct_section_sets": len(section_counts),
            "section_counts": {"|".join(k) or "(none)": v
                               for k, v in section_counts.items()},
            "n_runs": args.runs,
        })

    # ------------------------------------------------------------------ report
    print()
    print(rule())
    print("  SUMMARY")
    print(rule())
    for record in records:
        v = "stable" if record["verdict_stable"] else "UNSTABLE"
        c = "same every run" if record["citations_stable"] else (
            f"{record['distinct_citation_sets']} different sets"
        )
        sec = "stable" if record["sections_stable"] else (
            f"UNSTABLE ({record['distinct_section_sets']} variants)"
        )
        print(f"  {record['id']}: verdict {v:<8}  sections {sec:<22} sources: {c}")

    payload = {
        "generated_at": started_at.isoformat(),
        "runs_per_question": args.runs,
        "provider": pipeline.provider.name,
        "model": pipeline.provider.model,
        "temperature": CONFIG.llm_temperature,
        "context_ordering": CONFIG.context_ordering,
        "relevance_threshold": CONFIG.relevance_threshold,
        "questions": records,
    }
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    (RESULTS_DIR / "consistency_report.json").write_text(
        json.dumps(payload, indent=2), encoding="utf-8"
    )
    md_path = write_report(payload, RESULTS_DIR / "consistency_report.md")

    print()
    print(f"  Report : {md_path}")
    print(rule())
    print()
    return 0


def write_report(data: dict, path: Path) -> Path:
    """Plain-language report - prose over statistics, as the brief asks."""
    lines: list[str] = []
    add = lines.append

    add("# Answer Consistency Report")
    add("")
    add(f"Generated: {data['generated_at']}")
    add("")
    add(f"- Model: `{data['model']}` (provider: {data['provider']})")
    add(f"- **Temperature: {data['temperature']}** - the setting most directly "
        "responsible for run-to-run variation")
    add(f"- Runs per question: {data['runs_per_question']}")
    add(f"- Context ordering: `{data['context_ordering']}`")
    add(f"- Relevance threshold: {data['relevance_threshold']}")
    add("")
    add("Retrieval is deterministic - the same query over the same index returns "
        "the same chunks every time. So any variation below comes from the "
        "language model, not the retriever.")
    add("")

    unstable_verdict = [q for q in data["questions"] if not q["verdict_stable"]]
    unstable_sources = [q for q in data["questions"] if not q["citations_stable"]]
    unstable_sections = [q for q in data["questions"]
                         if not q.get("sections_stable", True)]

    add("## Headline")
    add("")
    if not unstable_verdict:
        add(f"**Every question returned the same verdict in all "
            f"{data['runs_per_question']} runs.** The answerable / "
            "insufficient-information decision never flipped.")
    else:
        add(f"**{len(unstable_verdict)} of {len(data['questions'])} questions "
            "changed their verdict between runs** - the answerable / "
            "insufficient-information decision was not stable.")
    add("")
    if not unstable_sources:
        add("**Every question cited exactly the same sources in every run.**")
    else:
        add(f"**{len(unstable_sources)} of {len(data['questions'])} questions "
            "cited a different set of sources on at least one run.**")
    add("")

    if not unstable_sections:
        add("**Every question produced the same sections_included in every run.** "
            "Multi-tier sectioning did not introduce new run-to-run variation.")
    else:
        add(f"**{len(unstable_sections)} of {len(data['questions'])} questions "
            "produced DIFFERENT sections_included between runs** - a tier "
            "appeared in some runs and not others for the same question. "
            "Sectioning has introduced new instability.")
    add("")

    add("## Question by question")
    add("")
    for q in data["questions"]:
        expected = "answerable" if q["expected_answerable"] else "UNANSWERABLE"
        add(f"### `{q['id']}` — {q['question']}")
        add("")
        add(f"Expected: **{expected}**")
        add("")
        if q["verdict_stable"]:
            verdict = next(iter(q["verdict_counts"]))
            add(f"- Verdict: **{verdict}** in all {q['n_runs']} runs.")
        else:
            parts = ", ".join(f"{v} ({n}/{q['n_runs']})"
                              for v, n in q["verdict_counts"].items())
            add(f"- Verdict **varied**: {parts}")

        if q.get("sections_stable", True):
            only = next(iter(q.get("section_counts", {"(none)": 1})))
            add(f"- Sections: **{only}** in all {q['n_runs']} runs.")
        else:
            add(f"- Sections: **UNSTABLE** across runs: {q['section_counts']}")

        if q["citations_stable"]:
            add(f"- Sources: identical in all {q['n_runs']} runs.")
        else:
            add(f"- Sources: **returned different sources in "
                f"{q['distinct_citation_sets']} distinct combinations across "
                f"{q['n_runs']} runs.**")
            for run in q["runs"]:
                docs = ", ".join(run["cited_documents"]) or "none"
                add(f"    - run {run['run']}: {docs}")
        add("")

    add("## Reading this")
    add("")
    add(f"At temperature {data['temperature']} the model is close to greedy "
        "decoding, so stability here is expected and a flip would be a genuine "
        "warning sign. Raising temperature would make the verdict and the cited "
        "set drift; this is an extraction task, not a creative one, so a low "
        "temperature is the right default.")
    add("")
    add("Citation *sets* can differ slightly even when the verdict is stable and "
        "the answer is correct: the retrieved chunks are identical every run, "
        "but the model chooses how many of them to lean on. A changed verdict "
        "is serious; one extra or missing citation on the same documents is not.")

    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


if __name__ == "__main__":
    raise SystemExit(main())
