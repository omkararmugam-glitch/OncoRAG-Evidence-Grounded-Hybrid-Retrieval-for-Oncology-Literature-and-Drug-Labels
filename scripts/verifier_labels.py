"""
Part 1 of the verifier fix: evaluation/results/verifier_labels.md.

Every finding the verifier raised on the stored answers, and a stratified
sample of sentences it PASSED, each beside the text it cites, each with a
hand label. The labels live in `evaluation/verifier_labels.json`; this script
only joins them to the evidence and counts. It writes no label itself, and an
entry with no label prints as "not yet labelled" and is excluded from every
rate.

WHY BOTH HALVES. Precision comes from the flagged half: of what the verifier
flagged, how much was really unsupported. The miss rate comes from the passed
half: of what it let through, how much was not supported. Fixing false
positives while the miss rate is unknown would be loosening a check whose
leaks nobody had measured.

`--snapshot` picks which verifier output to join against, so the same labels
score the verifier before and after a change. A finding is matched to its
label by (answer id, check, token, sentence), never by position: a fix that
removes one finding must not shift every later label onto the wrong row.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.config import CONFIG  # noqa: E402
from src.evaluation import format_interval, wilson_interval  # noqa: E402

EVALUATION = CONFIG.project_root / "evaluation"
RESULTS = EVALUATION / "results"
LABELS = EVALUATION / "verifier_labels.json"
BASELINE = EVALUATION / "baseline_pre_verifier_fix" / "verifier_results.json"

CHECKS = ("numeric", "entity", "scope", "quote", "support", "leakage")
WINDOW = 2200


def finding_key(answer_id: str, finding: dict) -> str:
    return "|".join([answer_id, finding["check"], finding["token"],
                     finding["sentence"]])


def cited_text(row: dict, citations: list[int]) -> str:
    by_number = {b["number"]: b for b in row["cited_blocks"]}
    return "\n".join(
        f"[{b['number']}] {b.get('title', '')} / {b.get('section', '')}\n{b['text']}"
        for b in (by_number[n] for n in citations if n in by_number))


def best_window(sentence: str, text: str, width: int = WINDOW) -> tuple[str, bool]:
    """The part of the cited text sharing most words with the sentence.

    Returns (text, truncated). `truncated` is printed, because a label made
    from a window is a weaker label than one made from the whole passage and
    the reader of this file should be able to tell which is which.
    """
    if len(text) <= width:
        return text, False
    words = {w.lower() for w in re.findall(r"[A-Za-z0-9.%/-]{4,}", sentence)}
    best, best_start = -1, 0
    for start in range(0, len(text) - width + 1, 150):
        chunk = text[start:start + width].lower()
        score = sum(1 for w in words if w in chunk)
        if score > best:
            best, best_start = score, start
    return text[best_start:best_start + width], True


def rate_row(label: str, hits: int, n: int) -> str:
    if not n:
        return f"| {label} | n/a | 0 | n/a |"
    low, high = wilson_interval(hits, n)
    return (f"| {label} | {hits / n * 100:.1f}% ({hits}/{n}) | {n} | "
            f"{format_interval(low, high)} |")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--snapshot", default=str(BASELINE))
    parser.add_argument("--suite", default=str(RESULTS / "hallucination_suite.json"))
    parser.add_argument("--out", default=str(RESULTS / "verifier_labels.md"))
    parser.add_argument("--title", default="Verifier labels: before the fix")
    args = parser.parse_args()

    snapshot = json.loads(Path(args.snapshot).read_text(encoding="utf-8"))
    suite = {r["id"]: r for r in json.loads(
        Path(args.suite).read_text(encoding="utf-8"))["rows"]}
    labels = json.loads(LABELS.read_text(encoding="utf-8"))
    finding_labels = {entry["key"]: entry for entry in labels["findings"]}
    passed_labels = labels["passed_sample"]
    design_ids = set(labels["design_set_answers"])

    # ---------------------------------------------------------- findings
    per_check: dict[str, dict[str, int]] = defaultdict(
        lambda: {"flagged": 0, "tp": 0, "fp": 0, "unlabelled": 0})
    by_pattern: dict[str, list[str]] = defaultdict(list)
    body: list[str] = []
    number = 0
    checked_sentences = 0
    for row in snapshot["rows"]:
        checked_sentences += sum(
            1 for s in row["sentences"] if not s["in_sources"])
        for finding in row["findings"]:
            number += 1
            key = finding_key(row["id"], finding)
            entry = finding_labels.get(key)
            stats = per_check[finding["check"]]
            stats["flagged"] += 1
            if entry is None:
                stats["unlabelled"] += 1
                verdict, pattern, note = "not yet labelled", "", ""
            else:
                verdict = entry["label"]
                pattern, note = entry.get("pattern", ""), entry.get("note", "")
                stats["tp" if verdict == "true_positive" else "fp"] += 1
                if pattern:
                    by_pattern[pattern].append(f"F{number:02d}")
            source = suite[row["id"]]
            text = cited_text(source, finding["citations"])
            shown, truncated = best_window(finding["sentence"], text)
            body += [
                f"### F{number:02d} · `{row['id']}` · {finding['check']} / "
                f"{finding['severity']} · token `{finding['token']}`",
                "",
                f"**Set:** {'design' if row['id'] in design_ids else 'held-out'}"
                f"{' · refusal' if row['refused'] else ''}  ",
                f"**Question.** {row['question']}  ",
                f"**Sentence.** {finding['sentence'] or '(none: whole-answer check)'}",
                "",
                f"**LABEL: `{verdict}`**"
                + (f" · pattern `{pattern}`" if pattern else "")
                + (f" — {note}" if note else ""),
                "",
            ]
            if not text:
                body += ["*The sentence carries no citation, so there is no "
                         "cited chunk to show.*", ""]
            else:
                body += [
                    f"Cited text ({len(text)} characters"
                    + (", best window shown" if truncated else ", shown whole")
                    + "):",
                    "", "```", shown, "```", "",
                ]

    # ------------------------------------------------------ passed sample
    sample = json.loads((EVALUATION / "baseline_pre_verifier_fix" /
                         "passed_sample_design.json").read_text(encoding="utf-8"))
    passed_body: list[str] = []
    unsupported = labelled = 0
    for index, item in enumerate(sample, 1):
        entry = passed_labels.get(f"P{index:02d}")
        text = cited_text(suite[item["id"]], item["citations"])
        shown, truncated = best_window(item["text"], text)
        if entry:
            labelled += 1
            unsupported += entry["label"] == "unsupported"
        verdict = entry["label"] if entry else "not yet labelled"
        note = entry.get("note", "") if entry else ""
        passed_body += [
            f"### P{index:02d} · `{item['id']}` · {item['group']} / {item['tier']}",
            "",
            f"**Sentence.** {item['text']}",
            "",
            f"**LABEL: `{verdict}`**" + (f" — {note}" if note else "")
            + ("  \n*Judged from a window of the cited text, not the whole "
               "passage.*" if truncated else ""),
            "",
            f"Cited text ({len(text)} characters"
            + (", best window shown" if truncated else ", shown whole") + "):",
            "", "```", shown, "```", "",
        ]

    # ------------------------------------------------------------- header
    lines: list[str] = [
        f"# {args.title}",
        "",
        "Generated by `scripts/verifier_labels.py`. The labels are in "
        "`evaluation/verifier_labels.json`, written by hand; this file joins "
        "them to the cited text and counts. Every label is one reader's "
        f"judgement ({labels.get('labelled_by', 'labeller not recorded')}).",
        "",
        f"Verifier snapshot: `{Path(args.snapshot).parent.name}/"
        f"{Path(args.snapshot).name}`, {snapshot['answers']} stored answers, "
        f"{checked_sentences} sentences outside the Sources list.",
        "",
        "## How the labels were made",
        "",
        labels["method"],
        "",
        "## Design set and held-out set",
        "",
        f"The {len(design_ids)} answers the earlier A/B changed are the "
        "DESIGN set: " + ", ".join(f"`{i}`" for i in sorted(design_ids)) + ". "
        "Every false-positive pattern below was found there. Everything else, "
        "and every new question, is HELD-OUT, and no fix is tuned on it.",
        "",
        "## Each check, scored against the labels",
        "",
        "Precision is the share of a check's findings that were really "
        "unsupported. The false-positive rate is wrong findings per sentence "
        "checked. One sentence can carry several findings, so findings and "
        "sentences are different counts.",
        "",
        "| Check | Findings | True positive | False positive | Precision (95% CI) | "
        "False positives per sentence checked |",
        "|---|---:|---:|---:|---|---|",
    ]
    for check in CHECKS:
        stats = per_check.get(check)
        if not stats or not stats["flagged"]:
            lines.append(f"| {check} | 0 | 0 | 0 | n/a (never fired) | "
                         f"0/{checked_sentences} |")
            continue
        judged = stats["tp"] + stats["fp"]
        if judged:
            low, high = wilson_interval(stats["tp"], judged)
            precision = (f"{stats['tp'] / judged * 100:.1f}% "
                         f"{format_interval(low, high)}")
        else:
            precision = "n/a"
        lines.append(
            f"| {check} | {stats['flagged']} | {stats['tp']} | {stats['fp']} | "
            f"{precision} | {stats['fp']}/{checked_sentences} "
            f"({stats['fp'] / checked_sentences * 100:.1f}%) |")
    lines += [
        "",
        "## Recall: what the passed sample says",
        "",
        "| Measure | Value | n | 95% CI (Wilson) |",
        "|---|---:|---:|---|",
        rate_row("Passed sentences that are NOT supported (miss rate)",
                 unsupported, labelled),
        "",
        labels["recall_note"],
        "",
        "## False-positive patterns",
        "",
        "| Pattern | Findings | Which |",
        "|---|---:|---|",
    ]
    for pattern, members in sorted(by_pattern.items(), key=lambda kv: -len(kv[1])):
        description = labels["patterns"].get(pattern, "")
        lines.append(f"| `{pattern}` — {description} | {len(members)} | "
                     f"{', '.join(members)} |")
    lines += ["", "---", "", "## Flagged by the verifier", ""]
    lines += body
    lines += ["---", "", "## Passed by the verifier (sample)", ""]
    lines += passed_body

    Path(args.out).write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"wrote {args.out}")
    for check in CHECKS:
        stats = per_check.get(check)
        if stats and stats["flagged"]:
            print(f"  {check:8s} flagged {stats['flagged']:3d}  TP {stats['tp']:2d}  "
                  f"FP {stats['fp']:2d}  unlabelled {stats['unlabelled']}")
    print(f"  passed sample: {unsupported}/{labelled} unsupported")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
