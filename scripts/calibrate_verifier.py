"""
Part 4(d): calibrate the citation-support check against hand-labelled sentences,
and report its own precision and recall.

WHY A CHECKER NEEDS ITS OWN ERROR RATES. The support check scores how much of a
sentence's content vocabulary appears in the chunk it cites. That is a proxy,
and it is wrong in both directions:

  * a correct PARAPHRASE scores low - the claim is supported, the words differ;
  * a sentence that lifts vocabulary from the right chunk and still asserts
    something the chunk does not say scores high.

So a threshold cannot be chosen by taste. `--emit` writes a labelling file of
real sentences drawn from real answers, each with the chunk it cites; those get
a hand label of `supported` or `unsupported`; and `--score` then reports, for
every candidate threshold, the precision and recall of the check against those
labels.

WHAT IS REPORTED, AND WHAT IS NOT CLAIMED. Precision here means: of the
sentences the check calls unsupported, how many a reader agreed were
unsupported. Recall means: of the sentences a reader called unsupported, how
many the check caught. Both come with the sample size, because 60 labels put a
95% interval roughly +/-12 points wide around any rate - wide enough that the
threshold should not be tuned to the third decimal, and the report says so.

The labels are MINE. They are not ground truth about medicine; they are one
reader's judgement about whether a cited passage contains a sentence's claim,
recorded in a file so a second reader can disagree with specific entries
rather than with a number.
"""

from __future__ import annotations

import argparse
import json
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.answer_verifier import split_sentences, support_score  # noqa: E402
from src.config import CONFIG  # noqa: E402
from src.evaluation import format_interval, wilson_interval  # noqa: E402

EVALUATION = CONFIG.project_root / "evaluation"
RESULTS = EVALUATION / "results"
LABELS = EVALUATION / "verifier_calibration_labels.json"

THRESHOLDS = [round(0.10 + 0.02 * i, 2) for i in range(21)]  # 0.10 .. 0.50


def emit(args: argparse.Namespace) -> int:
    """Write the labelling file: real sentences beside the chunk they cite."""
    source = Path(args.source)
    payload = json.loads(source.read_text(encoding="utf-8"))
    rows = [r for r in payload["rows"] if r.get("answer") and r.get("cited_blocks")]

    candidates: list[dict] = []
    for row in rows:
        by_number = {b["number"]: b for b in row["cited_blocks"]}
        for sentence in split_sentences(row["answer"]):
            if not sentence.citations:
                continue
            # The population has to be the one the support check actually
            # scores. A line of the Sources list is a document title, not a
            # claim, and the verifier skips it; sampling those filled two
            # thirds of the first labelling file with bibliography entries,
            # which calibrates the check on text it never judges.
            if sentence.in_sources:
                continue
            cited = [by_number[n] for n in sentence.citations if n in by_number]
            if not cited:
                continue
            # Title and section included, exactly as `verify_answer` builds
            # it, so the score labelled here is the score the verifier uses.
            cited_text = "\n".join(
                f"{b.get('title', '')}\n{b.get('section', '')}\n{b['text']}"
                for b in cited)
            candidates.append({
                "key": f"{row['id']}::{len(candidates):03d}",
                "question_id": row["id"],
                "group": row["group"],
                "sentence": sentence.text,
                "section": sentence.section,
                "citations": list(sentence.citations),
                "cited_text": cited_text,
                "support_score": round(support_score(sentence.text, cited_text), 4),
                "label": "",      # <- fill in: supported | unsupported
                "note": "",
            })

    # Stratified by the score itself, so the labelled set spans the decision
    # boundary instead of being 60 easy cases. A calibration set drawn at
    # random from a corpus where most sentences are grounded would be almost
    # all `supported`, and the threshold would be unconstrained.
    rng = random.Random(args.seed)
    rng.shuffle(candidates)
    candidates.sort(key=lambda c: c["support_score"])
    buckets: list[list[dict]] = [[] for _ in range(6)]
    for candidate in candidates:
        index = min(5, int(candidate["support_score"] * 6))
        buckets[index].append(candidate)

    chosen: list[dict] = []
    per_bucket = max(1, args.count // 6)
    for bucket in buckets:
        chosen.extend(bucket[:per_bucket])
    for bucket in buckets:            # top up from wherever there is material
        for candidate in bucket[per_bucket:]:
            if len(chosen) >= args.count:
                break
            chosen.append(candidate)

    LABELS.write_text(json.dumps({
        "how_to_label": (
            "For each entry, read `sentence` and `cited_text` and set `label` "
            "to 'supported' if the cited text contains the sentence's claim, "
            "or 'unsupported' if it does not. Judge the CLAIM, not the "
            "wording: a correct paraphrase is supported. If the sentence makes "
            "two claims and only one is in the text, that is unsupported. "
            "Leave `label` empty to exclude an entry."
        ),
        "sampling": (
            "Stratified across six support-score bands rather than drawn at "
            "random, so the set spans the decision boundary. A random sample "
            "from this corpus would be almost all supported and would leave "
            "the threshold unconstrained."
        ),
        "labels_are_one_readers_judgement": True,
        "count": len(chosen),
        "entries": chosen,
    }, indent=2), encoding="utf-8")
    print(f"wrote {LABELS}")
    print(f"  {len(chosen)} sentences to label, "
          f"score range {chosen[0]['support_score']} .. {chosen[-1]['support_score']}")
    print("  fill in `label` for each, then run with --score")
    return 0


def score(args: argparse.Namespace) -> int:
    if not LABELS.exists():
        raise SystemExit(f"{LABELS} not found; run with --emit first")
    payload = json.loads(LABELS.read_text(encoding="utf-8"))
    labelled = [e for e in payload["entries"] if e.get("label") in
                ("supported", "unsupported")]
    if not labelled:
        raise SystemExit("no entries have been labelled yet")

    unsupported_truth = sum(1 for e in labelled if e["label"] == "unsupported")

    table: list[dict] = []
    for threshold in THRESHOLDS:
        # The check CALLS a sentence unverified when its score is below the
        # threshold, so "positive" here means "flagged".
        true_positive = sum(
            1 for e in labelled
            if e["support_score"] < threshold and e["label"] == "unsupported")
        false_positive = sum(
            1 for e in labelled
            if e["support_score"] < threshold and e["label"] == "supported")
        false_negative = sum(
            1 for e in labelled
            if e["support_score"] >= threshold and e["label"] == "unsupported")
        flagged = true_positive + false_positive
        precision = true_positive / flagged if flagged else None
        recall = (true_positive / (true_positive + false_negative)
                  if (true_positive + false_negative) else None)
        row = {
            "threshold": threshold,
            "flagged": flagged,
            "true_positive": true_positive,
            "false_positive": false_positive,
            "false_negative": false_negative,
            "precision": round(precision, 3) if precision is not None else None,
            "recall": round(recall, 3) if recall is not None else None,
        }
        if precision is not None:
            low, high = wilson_interval(true_positive, flagged)
            row["precision_ci_95"] = format_interval(low, high)
        if recall is not None and (true_positive + false_negative):
            low, high = wilson_interval(true_positive,
                                        true_positive + false_negative)
            row["recall_ci_95"] = format_interval(low, high)
        table.append(row)

    current = CONFIG.verify_support_floor
    at_current = next((r for r in table
                       if abs(r["threshold"] - current) < 1e-9), None)

    report = {
        "labelled_sentences": len(labelled),
        "labelled_unsupported": unsupported_truth,
        "labelled_supported": len(labelled) - unsupported_truth,
        "configured_threshold": current,
        "at_configured_threshold": at_current,
        "sweep": table,
        "caveats": [
            "The labels are one reader's judgement about whether a cited "
            "passage contains a sentence's claim. They are not ground truth "
            "about medicine.",
            f"With n={len(labelled)} a 95% interval on any rate here is "
            "roughly +/-12 points wide, so the threshold should not be tuned "
            "to the third decimal and the intervals are printed for every row.",
            "A low support score is recorded as `unverified` and never "
            "withholds an answer, so this threshold cannot suppress a correct "
            "answer - it can only add or remove a note.",
        ],
    }
    (RESULTS / "verifier_calibration.json").write_text(
        json.dumps(report, indent=2), encoding="utf-8")

    print(f"labelled: {len(labelled)} "
          f"({unsupported_truth} unsupported, "
          f"{len(labelled) - unsupported_truth} supported)")
    print()
    print("  thresh  flagged   TP   FP   FN  precision                 recall")
    for row in table:
        precision = (f"{row['precision']:.3f} {row.get('precision_ci_95', '')}"
                     if row["precision"] is not None else "n/a")
        recall = (f"{row['recall']:.3f} {row.get('recall_ci_95', '')}"
                  if row["recall"] is not None else "n/a")
        marker = " <- configured" if row is at_current else ""
        print(f"  {row['threshold']:.2f}   {row['flagged']:5d} "
              f"{row['true_positive']:4d} {row['false_positive']:4d} "
              f"{row['false_negative']:4d}  {precision:24s} {recall}{marker}")
    print()
    print(f"wrote {RESULTS / 'verifier_calibration.json'}")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--emit", action="store_true",
                        help="write the labelling file from a suite run")
    parser.add_argument("--score", action="store_true",
                        help="report precision and recall against the labels")
    parser.add_argument("--source", default=str(RESULTS / "hallucination_suite.json"))
    parser.add_argument("--count", type=int, default=60)
    parser.add_argument("--seed", type=int, default=20261110)
    args = parser.parse_args()
    if args.emit:
        return emit(args)
    if args.score:
        return score(args)
    parser.error("pass --emit or --score")
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
