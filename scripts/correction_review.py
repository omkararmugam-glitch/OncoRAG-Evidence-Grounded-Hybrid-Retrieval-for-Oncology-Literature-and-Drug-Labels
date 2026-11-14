"""
Part 5: evaluation/results/correction_review.md - corrected answers in full,
before and after, beside the chunks they cite.

WHY A HUMAN HAS TO READ THESE. The false-correction rate is computed by
comparing protected tokens before and after, which catches a dropped dose and
cannot catch a changed MEANING: "the study reports improved survival" rewritten
as "survival improves" keeps every number and loses the attribution that made
it safe. No token-level check sees that, so the only way to know whether the
loop is quietly making answers worse is to read them.

The document therefore puts the mechanical evidence first - which repair ran,
which tokens the verifier could not find, whether a supported value moved -
and then the full before and after text, and then the cited chunks. A verdict
line comes last and is left blank, because the generator will not write one.
Verdicts live in `evaluation/correction_review_verdicts.json`, by hand, and an
answer with none prints "not yet reviewed" and is counted as unreviewed.

Ordered worst-first: answers where a repair was REJECTED come first, then
withheld, then regenerated, then the citation fixes. A reviewer who reads ten
of these should meet the most doubtful ten.
"""

from __future__ import annotations

import argparse
import difflib
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.config import CONFIG  # noqa: E402

RESULTS = CONFIG.project_root / "evaluation" / "results"
VERDICTS = CONFIG.project_root / "evaluation" / "correction_review_verdicts.json"

VERDICT_VALUES = (
    "good_correction",        # the repair improved the answer
    "no_change_needed",       # the original was fine; the finding was a false alarm
    "false_correction",       # a correct claim was changed or removed
    "meaning_changed",        # tokens kept, attribution or hedging lost
    "withheld_correctly",     # the section genuinely could not be supported
    "withheld_too_eagerly",   # the section was supportable and got dropped
    "unclear",
)

# Worst first: a rejected repair is the row most likely to show a problem.
_PRIORITY = {
    "rejected": 0,
    "withheld": 1,
    "partially_withheld": 2,
    "regenerated": 3,
    "re_retrieved": 4,
    "citation_fix": 5,
    "other": 6,
}


def priority(row: dict) -> int:
    if any(not c["succeeded"] for c in row["corrections"]):
        return _PRIORITY["rejected"]
    if row["outcome"] == "withheld":
        return _PRIORITY["withheld"]
    if row["outcome"] == "partially_withheld":
        return _PRIORITY["partially_withheld"]
    repairs = {c["repair"] for c in row["corrections"]}
    for key in ("regenerated", "re_retrieved", "citation_fix"):
        if key in repairs:
            return _PRIORITY[key]
    return _PRIORITY["other"]


def load_verdicts(path: Path = VERDICTS) -> dict[str, dict]:
    if not path.exists():
        return {}
    payload = json.loads(path.read_text(encoding="utf-8"))
    return {entry["id"]: entry for entry in payload.get("verdicts", [])}


def diff_lines(before: str, after: str, limit: int = 60) -> list[str]:
    """A unified diff, so a reviewer sees what moved without reading twice."""
    diff = list(difflib.unified_diff(
        before.splitlines(), after.splitlines(),
        fromfile="before", tofile="after", lineterm="", n=1,
    ))
    return diff[:limit]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", default=str(RESULTS / "self_correction_ab.json"))
    parser.add_argument("--verdicts", default=str(VERDICTS))
    parser.add_argument("--out", default=str(RESULTS / "correction_review.md"))
    parser.add_argument("--count", type=int, default=30,
                        help="Part 5 asks for at least 30")
    args = parser.parse_args()

    source = Path(args.source)
    if not source.exists():
        raise SystemExit(f"{source} not found; run scripts/self_correction_ab.py")
    payload = json.loads(source.read_text(encoding="utf-8"))

    changed = [
        row for row in payload["after"]
        if row["before_text"] != row["after_text"] or row["corrections"]
    ]
    changed.sort(key=lambda row: (priority(row), row["id"]))
    chosen = changed[: args.count]
    verdicts = load_verdicts(Path(args.verdicts))
    reviewed = sum(1 for row in chosen if row["id"] in verdicts)

    lines: list[str] = [
        "# Correction review: before and after, beside the cited chunks",
        "",
        f"{len(chosen)} of {len(changed)} answers the loop touched. "
        f"**{reviewed} carry a recorded verdict**; the rest are printed for "
        "review and counted as unreviewed.",
        "",
        "**Why this needs a human.** The false-correction rate compares "
        "protected tokens before and after, which catches a dropped dose and "
        "cannot catch a changed MEANING: \"the study reports improved "
        "survival\" rewritten as \"survival improves\" keeps every number and "
        "loses the attribution that made it safe. No token-level check sees "
        "that.",
        "",
        "Ordered worst-first: answers where a repair was REJECTED, then "
        "withheld, then regenerated, then the citation fixes. Ten read from "
        "the top are the ten most likely to show a problem.",
        "",
        "Verdict values: " + ", ".join(f"`{v}`" for v in VERDICT_VALUES) + ".",
        "",
        "---",
        "",
    ]

    for index, row in enumerate(chosen, 1):
        lines.append(f"## {index}. `{row['id']}` - {row['group']} - "
                     f"outcome `{row['outcome']}`")
        lines.append("")
        lines.append(f"**Question.** {row['question']}")
        lines.append("")
        if row.get("expected_behaviour"):
            lines.append(f"*Expected behaviour: {row['expected_behaviour']}*")
            lines.append("")

        lines.append("### Evidence")
        lines.append("")
        lines.append(f"- Rounds used: {row['rounds_used']}; LLM calls: "
                     f"{row['llm_calls']}; re-retrieval: {row['retrieval_used']}")
        lines.append(f"- Blocking findings after correction: {row['blocking']}")
        if row["false_corrections"]:
            lines.append(f"- **Supported values lost: {row['false_corrections']}**")
        else:
            lines.append("- Supported values lost: none")
        if row["protected_token_violations"]:
            lines.append(
                "- A repair was **rejected** for dropping: "
                f"{row['protected_token_violations']}"
            )
        lines.append("")
        lines.append("| Section | Check | Repair | Succeeded | Detail |")
        lines.append("|---|---|---|---|---|")
        for correction in row["corrections"]:
            lines.append(
                f"| {correction['section'] or '(opening)'} | "
                f"{correction['failed_check']} | `{correction['repair']}` | "
                f"{correction['succeeded']} | {correction['detail'][:90]} |"
            )
        lines.append("")

        diff = diff_lines(row["before_text"], row["after_text"])
        if diff:
            lines.append("### What changed")
            lines.append("")
            lines.append("```diff")
            lines.extend(diff)
            lines.append("```")
            lines.append("")

        lines.append("### Before, unedited")
        lines.append("")
        for line in row["before_text"].splitlines():
            lines.append("> " + line if line.strip() else ">")
        lines.append("")
        lines.append("### After, unedited")
        lines.append("")
        for line in row["after_text"].splitlines():
            lines.append("> " + line if line.strip() else ">")
        lines.append("")

        lines.append(f"### Cited chunks ({len(row['cited_blocks'])})")
        lines.append("")
        for chunk in row["cited_blocks"]:
            lines.append(f"**[{chunk['number']}]** `{chunk['chunk_id']}` - "
                         f"{chunk['title']} / {chunk['section']}")
            lines.append("")
            lines.append("```")
            lines.append(chunk["text"][:1800])
            lines.append("```")
            lines.append("")

        verdict = verdicts.get(row["id"])
        if verdict:
            lines.append(f"**VERDICT: `{verdict['verdict']}`** - "
                         f"{verdict.get('note', '')}")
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
    tally = ["## Verdict tally", "", "| Verdict | Answers |", "|---|---|"]
    for key, count in sorted(counts.items(), key=lambda kv: -kv[1]):
        tally.append(f"| `{key}` | {count} |")
    tally.append("")
    lines = lines[:9] + tally + lines[9:]

    Path(args.out).write_text(
        "\n".join(lines) + "\n", encoding="utf-8")
    print(f"wrote {args.out}")
    print(f"  {len(chosen)} answers ({len(changed)} touched by the loop), "
          f"{reviewed} with a recorded verdict")
    for key, count in sorted(counts.items(), key=lambda kv: -kv[1]):
        print(f"    {key:24s} {count}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
