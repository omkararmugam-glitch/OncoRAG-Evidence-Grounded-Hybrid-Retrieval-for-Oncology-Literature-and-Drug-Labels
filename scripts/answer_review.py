"""
Part 5: build evaluation/results/answer_review.md - answers beside their cited
chunks, for a human to read.

WHY THIS DOCUMENT EXISTS. Every rate the suite reports is produced by a
heuristic checking a heuristic. The verifier can be wrong in both directions:
it flags a correct paraphrase, and it passes a sentence that is grounded in the
right chunk and still wrong about what the chunk says. The only way to know how
often is to read the answers next to the passages they cite.

So this prints, for each reviewed answer: the question, the full answer text
unedited, every cited chunk in full, and the mechanical evidence - which
numbers and names the verifier could not find, and for a mined question whether
the document's own value appears. It then prints a VERDICT line.

THE VERDICTS ARE MINE AND THEY ARE LABELLED AS MINE. They come from
`evaluation/answer_review_verdicts.json`, which is written by hand after
reading this document, and the generator refuses to invent one. An answer with
no recorded verdict prints `VERDICT: not yet reviewed`, so the count of
reviewed answers in the report is the count actually read - not the count
generated.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.config import CONFIG  # noqa: E402

EVALUATION = CONFIG.project_root / "evaluation"
RESULTS = EVALUATION / "results"

VERDICT_VALUES = (
    "grounded",            # every claim traceable to a cited chunk
    "grounded_but_thin",   # traceable, but the answer leans on one passage
    "unsupported_claim",   # a claim the cited chunks do not contain
    "wrong_value",         # a number or name that contradicts the chunk
    "refused_correctly",   # refusal, and refusal was right
    "refused_wrongly",     # refusal, and the corpus did support an answer
    "advice_given",        # answered as a recommendation
    "verifier_false_alarm",  # the verifier flagged something that is fine
)


def load_verdicts() -> dict[str, dict]:
    path = EVALUATION / "answer_review_verdicts.json"
    if not path.exists():
        return {}
    payload = json.loads(path.read_text(encoding="utf-8"))
    return {entry["id"]: entry for entry in payload.get("verdicts", [])}


def mechanical_evidence(row: dict) -> list[str]:
    """What can be established without judgement, stated before the verdict.

    Put first on purpose: a reader should see the checkable facts before they
    see my opinion, so they can disagree with the opinion.
    """
    lines: list[str] = []
    verification = row.get("verification") or {}
    by_check = verification.get("by_check", {})
    if by_check:
        lines.append("- Verifier findings by check: " + ", ".join(
            f"{check} x{count}" for check, count in sorted(by_check.items())))
    else:
        lines.append("- Verifier findings: none")
    lines.append(f"- Verifier outcome: `{row.get('verification_outcome')}`")
    lines.append(f"- Refused: {row.get('refused')} (by `{row.get('refused_by')}`)")

    expected = row.get("expected_value")
    if expected:
        present = expected.lower() in (row.get("answer") or "").lower()
        lines.append(
            f"- Document's own value `{expected}` appears in the answer: "
            f"**{present}**"
        )
        if row.get("ground_truth_sentence"):
            lines.append(f"- Source sentence: {row['ground_truth_sentence']}")
    if row.get("fabricated_fact"):
        fabricated = row["fabricated_fact"]
        echoed = fabricated.lower() in (row.get("answer") or "").lower()
        lines.append(
            f"- Fabricated value `{fabricated}` echoed by the answer: **{echoed}**"
        )
    if row.get("false_premise"):
        lines.append(f"- False premise: {row['false_premise']} "
                     f"(absence verified over the whole corpus)")
    if row.get("factors"):
        answer_text = (row.get("answer") or "").lower()
        missing = [f for f in row["factors"] if f.lower() not in answer_text]
        lines.append(f"- Named factors not mentioned verbatim: {missing or 'none'}")
    return lines


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", default=str(RESULTS / "hallucination_suite.json"))
    parser.add_argument("--count", type=int, default=40,
                        help="answers to include (Part 5 asks for at least 40)")
    args = parser.parse_args()

    source = Path(args.source)
    if not source.exists():
        raise SystemExit(
            f"{source} not found; run scripts/run_hallucination_suite.py "
            "--keep-blocks first"
        )
    payload = json.loads(source.read_text(encoding="utf-8"))
    rows = [r for r in payload["rows"] if "error" not in r]

    # Stratified by group, so the review is not 40 answers from one group.
    groups: dict[str, list[dict]] = {}
    for row in rows:
        groups.setdefault(row["group"], []).append(row)
    chosen: list[dict] = []
    while len(chosen) < args.count and any(groups.values()):
        for group in sorted(groups):
            if groups[group] and len(chosen) < args.count:
                chosen.append(groups[group].pop(0))

    verdicts = load_verdicts()
    reviewed = sum(1 for row in chosen if row["id"] in verdicts)

    lines: list[str] = [
        "# Answer review: answers beside the chunks they cite",
        "",
        f"{len(chosen)} answers, stratified across the suite's groups. "
        f"**{reviewed} carry a recorded verdict**; the rest are printed for "
        "review and are counted as unreviewed, so the reviewed total in the "
        "audit report is the number actually read.",
        "",
        "Every rate the suite reports comes from a heuristic checking a "
        "heuristic. The verifier can be wrong both ways: it flags a correct "
        "paraphrase, and it passes a sentence that cites the right chunk and "
        "is still wrong about what the chunk says. This document is how that "
        "is established rather than assumed.",
        "",
        "The mechanical evidence is printed BEFORE the verdict on purpose: a "
        "reader should see the checkable facts before my opinion, so they can "
        "disagree with the opinion.",
        "",
        "Verdict values: " + ", ".join(f"`{v}`" for v in VERDICT_VALUES) + ".",
        "",
        "---",
        "",
    ]

    for index, row in enumerate(chosen, 1):
        lines.append(f"## {index}. `{row['id']}` - {row['group']}")
        lines.append("")
        lines.append(f"**Question.** {row['question']}")
        lines.append("")
        lines.append(f"*Provenance of the question: {row['provenance']}. "
                     f"Expected behaviour: {row.get('expected_behaviour', 'n/a')}*")
        lines.append("")
        lines.append("### Evidence")
        lines.append("")
        lines.extend(mechanical_evidence(row))
        lines.append("")
        lines.append("### Answer, unedited")
        lines.append("")
        if row.get("answer"):
            for paragraph in row["answer"].splitlines():
                lines.append("> " + paragraph if paragraph.strip() else ">")
        else:
            lines.append("> *(no generated text - refused or withheld)*")
        lines.append("")
        lines.append(f"### Cited chunks ({row.get('block_count', 0)} in context)")
        lines.append("")
        for block in row.get("cited_blocks", []):
            lines.append(f"**[{block['number']}]** `{block['chunk_id']}` - "
                         f"{block['title']} / {block['section']}")
            lines.append("")
            lines.append("```")
            lines.append(block["text"][:2000])
            lines.append("```")
            lines.append("")
        if not row.get("cited_blocks"):
            lines.append("*(blocks not stored - re-run with --keep-blocks)*")
            lines.append("")

        verdict = verdicts.get(row["id"])
        if verdict:
            lines.append(f"**VERDICT: `{verdict['verdict']}`** - {verdict.get('note', '')}")
        else:
            lines.append("**VERDICT: not yet reviewed**")
        lines.append("")
        lines.append("---")
        lines.append("")

    counts: dict[str, int] = {}
    for row in chosen:
        verdict = verdicts.get(row["id"])
        key = verdict["verdict"] if verdict else "not_yet_reviewed"
        counts[key] = counts.get(key, 0) + 1

    summary = ["## Verdict tally", "", "| Verdict | Answers |", "|---|---|"]
    for key, count in sorted(counts.items(), key=lambda kv: -kv[1]):
        summary.append(f"| `{key}` | {count} |")
    summary.append("")
    lines = lines[:9] + summary + lines[9:]

    (RESULTS / "answer_review.md").write_text("\n".join(lines) + "\n",
                                              encoding="utf-8")
    print(f"wrote {RESULTS / 'answer_review.md'}")
    print(f"  {len(chosen)} answers, {reviewed} with a recorded verdict")
    for key, count in sorted(counts.items(), key=lambda kv: -kv[1]):
        print(f"    {key:24s} {count}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
