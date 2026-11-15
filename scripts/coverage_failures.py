"""
The coverage-sweep answers that did not cite the expected document, in full.

The sweep records only whether the expected document was cited. It does not
keep the answer or what WAS cited, so "did not cite the expected document"
cannot be told apart from "answered the question from another document",
which is not a failure of anything except the sweep's expectation.

This re-asks each failing question through the system as shipped and saves
the full answer, every cited chunk's text, and whether the expected document
was in the context and was cited. Generation is not deterministic, so a
question can cite the expected document here although it did not in the
sweep; that is reported per question, not hidden.

Verdicts on whether the cited documents answer the question are made by
reading and live in evaluation/coverage_failures_verdicts.json.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.config import CONFIG  # noqa: E402

EVALUATION = CONFIG.project_root / "evaluation"
RESULTS = EVALUATION / "results"
OUT = RESULTS / "coverage_failures.json"
VERDICTS = EVALUATION / "coverage_failures_verdicts.json"


def document_of(chunk_id: str) -> str:
    return chunk_id.split("::", 1)[0]


def draft_findings(answer, blocks) -> list[dict]:
    """The verifier's blocking findings on a withheld draft, if there is one."""
    if not answer.withheld_answer:
        return []
    from src.answer_verifier import verify_answer

    report = verify_answer(answer.withheld_answer, blocks,
                           question=answer.question,
                           support_floor=CONFIG.verify_support_floor)
    return [{"check": f.check, "token": f.token, "sentence": f.sentence[:300],
             "severity": f.severity}
            for f in report.findings if f.severity != "unverified"]


def run(args: argparse.Namespace) -> int:
    sweep = json.loads((RESULTS / "coverage_sweep.json").read_text(encoding="utf-8"))
    failing = [r for r in sweep["rows"] if str(r["pass"]) != "True"]
    done = {}
    if OUT.exists():
        done = {r["question"]: r for r in
                json.loads(OUT.read_text(encoding="utf-8"))["rows"]}

    from src.pipeline import RAGPipeline

    pipeline = RAGPipeline()
    pipeline.warm_up()
    for index, row in enumerate(failing, 1):
        if row["question"] in done:
            continue
        answer = pipeline.answer(row["question"])
        error = str(answer.error or "")
        if "RESOURCE_EXHAUSTED" in error or "429" in error:
            print(f"STOPPED at question {index}: rate limited. Re-run to resume.",
                  flush=True)
            break
        blocks = list(answer.context.blocks) if answer.context else []
        text = answer.answer or ""
        cited = sorted({int(n) for n in re.findall(r"\[(\d+)\]", text)}
                       & {b.number for b in blocks})
        expected = row["document"]
        done[row["question"]] = {
            "question": row["question"],
            "expected_document": expected,
            "expected_tier": row["tier"],
            "sweep_failure_stage": row["failure_stage"],
            "answer": text,
            "verification_outcome": answer.verification_outcome,
            "refused_by": answer.refused_by,
            "withheld_draft": answer.withheld_answer,
            "expected_in_context": any(
                document_of(b.chunk_id) == expected for b in blocks),
            "expected_cited_this_run": any(
                document_of(b.chunk_id) == expected and b.number in cited
                for b in blocks),
            "documents_cited": sorted({document_of(b.chunk_id)
                                       for b in blocks if b.number in cited}),
            "cited_chunks": [
                {"number": b.number, "chunk_id": b.chunk_id, "title": b.title,
                 "section": b.section, "source_tier": b.source_tier,
                 "text": b.text}
                for b in blocks if b.number in cited],
            "context_documents": sorted({document_of(b.chunk_id) for b in blocks}),
            # A withheld answer carries no citations, so `cited_chunks` is
            # empty for it. The context blocks and what the verifier found in
            # the withheld draft are kept so the withholding can be read.
            "context_blocks": [
                {"number": b.number, "chunk_id": b.chunk_id, "title": b.title,
                 "section": b.section, "source_tier": b.source_tier,
                 "text": b.text} for b in blocks],
            "draft_findings": draft_findings(answer, blocks),
        }
        OUT.write_text(json.dumps({"rows": list(done.values())}, indent=2,
                                  ensure_ascii=False), encoding="utf-8")
        print(f"  [{index}/{len(failing)}] cited expected: "
              f"{done[row['question']]['expected_cited_this_run']} :: "
              f"{row['question'][:70]}", flush=True)
        time.sleep(args.delay)
    return 0


def report() -> int:
    rows = json.loads(OUT.read_text(encoding="utf-8"))["rows"]
    verdicts = {}
    if VERDICTS.exists():
        verdicts = {v["question"]: v for v in json.loads(
            VERDICTS.read_text(encoding="utf-8"))["verdicts"]}
    lines = [
        "# Coverage sweep: the answers that did not cite the expected document",
        "",
        "Generated by `scripts/coverage_failures.py`. The sweep marks a "
        "question failed when its answer does not cite one named document. "
        "It keeps neither the answer nor what was cited, so each failing "
        "question was asked again through the system as shipped and is shown "
        "here whole. Generation is not deterministic: the 'cited this run' "
        "column is this re-run, not the sweep's.",
        "",
        "The verdict column answers a different question from the sweep's: "
        "do the documents the answer DID cite answer the question? Hand-read; "
        "one reader's judgement.",
        "",
        "| # | Question | Expected document | In context | Cited this run | "
        "Verdict |",
        "|---|---|---|---|---|---|",
    ]
    for index, row in enumerate(rows, 1):
        verdict = verdicts.get(row["question"], {})
        lines.append(
            f"| {index} | {row['question']} | `{row['expected_document']}` | "
            f"{'yes' if row['expected_in_context'] else 'no'} | "
            f"{'yes' if row['expected_cited_this_run'] else 'no'} | "
            f"{verdict.get('verdict', 'not yet read')} |")
    lines.append("")
    for index, row in enumerate(rows, 1):
        verdict = verdicts.get(row["question"], {})
        lines += [
            "---", "",
            f"## {index}. {row['question']}", "",
            f"**Expected by the sweep:** `{row['expected_document']}` "
            f"({row['expected_tier']}). Sweep result: {row['sweep_failure_stage']}.",
            "",
            f"**Verifier:** {row['verification_outcome']}. "
            f"**Documents cited this run:** "
            + (", ".join(f"`{d}`" for d in row["documents_cited"]) or "none") + ".",
            "",
            f"**Verdict:** {verdict.get('verdict', 'not yet read')}"
            + (f" — {verdict['reason']}" if verdict.get("reason") else ""),
            "", "**Answer, unedited:**", "",
        ]
        for line in (row["answer"] or "(empty)").splitlines():
            lines.append("> " + line if line.strip() else ">")
        shown = row["cited_chunks"]
        label = "Cited chunks"
        if not shown and row.get("withheld_draft"):
            cited = {int(n) for n in re.findall(r"\[(\d+)\]", row["withheld_draft"])}
            shown = [b for b in row.get("context_blocks", []) if b["number"] in cited]
            label = "Chunks the withheld draft cites"
            lines += ["", "**The draft the verifier withheld (not shown to the reader):**", ""]
            for line in row["withheld_draft"].splitlines():
                lines.append("> " + line if line.strip() else ">")
            lines += ["", "**Verifier findings on that draft:** "
                      + (json.dumps(row.get("draft_findings", []), ensure_ascii=False)
                         or "none")]
        lines += ["", f"**{label} ({len(shown)}):**", ""]
        for block in shown:
            lines += [f"**[{block['number']}]** `{block['chunk_id']}` — "
                      f"{block['title']} / {block['section']}", "", "```",
                      block["text"], "```", ""]
    out = RESULTS / "coverage_failures.md"
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"wrote {out} ({len(rows)} questions, {len(verdicts)} with a verdict)")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--delay", type=float, default=7.0)
    parser.add_argument("--report", action="store_true",
                        help="write coverage_failures.md from the saved run")
    args = parser.parse_args()
    return report() if args.report else run(args)


if __name__ == "__main__":
    raise SystemExit(main())
