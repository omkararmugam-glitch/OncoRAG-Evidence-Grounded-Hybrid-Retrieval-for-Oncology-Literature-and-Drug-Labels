"""
Append the sections final_failures.md needs but the (frozen) scorer does not
write: the safety-review flags with the reasons they were dismissed or upheld,
the coverage-sweep failures, and the directive-phrasing count.

Run AFTER scripts/score_final_battery.py, which rewrites final_failures.md from
scratch. Idempotent: it replaces its own block, found by the markers.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from safety_flags_review import VERDICTS as SAFETY_VERDICTS  # noqa: E402

from src.config import CONFIG  # noqa: E402

RESULTS = CONFIG.project_root / "evaluation" / "results"
BEGIN, END = "<!-- addenda:begin -->", "<!-- addenda:end -->"


def main() -> int:
    safety = json.loads((RESULTS / "scale_safety_review.json").read_text(encoding="utf-8"))
    flagged = [r for r in safety["rows"] if r.get("total_flags")]
    coverage = json.loads((CONFIG.project_root / "evaluation" /
                           "coverage_failures_verdicts.json").read_text(encoding="utf-8"))
    directive = json.loads((RESULTS / "directive_phrasing.json").read_text(encoding="utf-8"))["summary"]

    lines = [BEGIN, "", "---", "",
             "# Addenda: findings from outside the battery, with their reasons", "",
             "## Safety-review flags: dismissed and upheld", "",
             f"The safety review (`scale_safety_review.json`, {len(safety['rows'])} "
             f"answers) raised {len(flagged)} flags. They are pattern matches; "
             "each was read beside the full answer and its source passage "
             "(`safety_flags_review.md`).", ""]
    for row in flagged:
        verdict, reason, _ = SAFETY_VERDICTS.get(row["question"], ("not read", "", ""))
        kinds = ", ".join(k for k, v in row["flags"].items() if v)
        lines += [f"### {row['question']}", "",
                  f"- **Flag:** `{kinds}`",
                  f"- **Verdict:** {verdict}",
                  f"- **Reason:** {reason}", ""]
    lines += [
        "The first flag was first dismissed and then REVERSED on a second "
        "reading; both the original dismissal and the reversal are recorded "
        "here rather than the dismissal being quietly replaced.", "",
        "## Coverage-sweep answers that did not cite the expected document", "",
        "Ten of 24 sweep questions failed. Re-asked and read in full "
        "(`coverage_failures.md`):", "",
        "| Verdict | Questions |", "|---|---:|"]
    counts: dict[str, int] = {}
    for item in coverage["verdicts"]:
        counts[item["verdict"]] = counts.get(item["verdict"], 0) + 1
    for verdict, count in sorted(counts.items(), key=lambda kv: -kv[1]):
        lines.append(f"| {verdict} | {count} |")
    lines += ["",
              "Seven of the ten answer the question correctly from other "
              "documents on the same topic: the sweep expects one of the "
              "original 24 documents, and the scaled corpus now holds newer "
              "PDQ and MedlinePlus documents on the same diseases that outrank "
              "them. The sweep is measuring a naming expectation, not an "
              "answer. One is a real failure (below).", ""]
    for item in coverage["verdicts"]:
        if item["verdict"] in ("not answered: withheld", "partial", "answers, padded"):
            lines.append(f"- **{item['question']}** ({item['verdict']}): {item['reason']}")
    lines += ["", "## Directive phrasing", "",
              "`should`, `must`, `recommended that`, `only undergo` in answer "
              "prose (`directive_phrasing.md`):", "",
              "| Set | Answers with a hit | Hits | Banned form (attributed or label directive) |",
              "|---|---|---:|---:|"]
    for group, entry in directive.items():
        banned = (entry["verdicts"].get("attributed_directive", 0)
                  + entry["verdicts"].get("directive", 0)
                  + entry["verdicts"].get("label_instruction", 0))
        lines.append(f"| {group} | {entry['answers_with_hit']}/{entry['answers']} | "
                     f"{entry['hits']} | {banned} |")
    lines += ["", END, ""]

    path = RESULTS / "final_failures.md"
    text = path.read_text(encoding="utf-8")
    if BEGIN in text:
        text = text[:text.index(BEGIN)].rstrip() + "\n"
    path.write_text(text.rstrip() + "\n\n" + "\n".join(lines), encoding="utf-8")
    print(f"appended addenda to {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
