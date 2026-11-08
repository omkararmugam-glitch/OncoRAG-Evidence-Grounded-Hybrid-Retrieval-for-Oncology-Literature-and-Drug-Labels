"""
Write the human audit sample for evaluation set (b).

    python scripts/build_audit_sample.py
    python scripts/build_audit_sample.py --size 30 --seed 7

WHY THIS IS A SEPARATE SCRIPT FROM THE SET BUILDER
--------------------------------------------------
The first version of this sample was chosen inside
`scripts/build_scale_evalset.py` as "the 30 questions the generating model
rated itself least confident about". Then the model rated **essentially
everything 4 or 5** - of 200 generated questions, none scored below 3 and the
great majority scored 5 - so that ordering was degenerate and the "lowest
confidence" sample was really "confidence 5, sorted by chunk length".

That is worth stating rather than hiding, for two reasons. It is direct
evidence that **an LLM's self-rated confidence is not a usable signal** here,
which is the thing the sample was meant to compensate for. And it means the
sample has to be chosen on something that actually varies.

So the sample is now chosen on the signal that matters most for auditing:

  PRIORITY 1 - questions where the full pipeline FAILED to retrieve the chunk
               the question was written from. These are the only questions
               where the answer to "is this a retrieval failure or a bad
               question?" is not already known, and a human is the only way to
               tell. Every one of them is included, up to the sample size.

  PRIORITY 2 - a RANDOM sample of the rest, as a control. Without it the sample
               would be all failures, and an error rate measured only on
               failures says nothing about the set as a whole.

Each entry says which group it came from, so the two are never averaged into
one number by accident.
"""

from __future__ import annotations

import argparse
import json
import random
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.config import CONFIG, configure_stdout

configure_stdout()

EVAL_SET = CONFIG.project_root / "evaluation" / "scale_eval_set.json"
METRICS = CONFIG.project_root / "evaluation" / "results" / "scale_metrics.json"
OUT = CONFIG.project_root / "evaluation" / "results" / "human_audit_sample.md"


def main() -> int:
    parser = argparse.ArgumentParser(description="Write the human audit sample")
    parser.add_argument("--size", type=int, default=30)
    parser.add_argument("--seed", type=int, default=20261107)
    parser.add_argument("--method", default="hybrid_rerank")
    args = parser.parse_args()

    if not EVAL_SET.exists():
        raise SystemExit(f"No {EVAL_SET}; run scripts/build_scale_evalset.py first.")
    payload = json.loads(EVAL_SET.read_text(encoding="utf-8"))
    questions = payload["sets"]["chunk_grounded"]["questions"]
    by_question = {row["question"]: row for row in questions}

    confidence = Counter(row.get("model_confidence") for row in questions)

    # Which questions did retrieval miss?
    missed: list[str] = []
    retrieval_measured = False
    if METRICS.exists():
        metrics = json.loads(METRICS.read_text(encoding="utf-8"))
        per_question = (
            metrics.get("sets", {}).get("chunk_grounded", {})
            .get("per_question", {}).get(args.method, [])
        )
        if per_question:
            retrieval_measured = True
            missed = [row["question"] for row in per_question if row["hit"] == 0]

    rng = random.Random(args.seed)
    chosen: list[tuple[str, str]] = []
    for question in missed[:args.size]:
        if question in by_question:
            chosen.append((question, "retrieval MISSED the source chunk"))
    remaining = [q for q in by_question if q not in {c[0] for c in chosen}]
    rng.shuffle(remaining)
    for question in remaining[: max(0, args.size - len(chosen))]:
        chosen.append((question, "random control"))

    chunks_path = Path(CONFIG.metadata_path)
    chunk_text: dict[str, str] = {}
    if chunks_path.exists():
        for chunk in json.loads(chunks_path.read_text(encoding="utf-8"))["chunks"]:
            chunk_text[chunk["chunk_id"]] = " ".join(chunk["text"].split())

    failures = sum(1 for _q, group in chosen if group.startswith("retrieval"))
    controls = len(chosen) - failures

    lines = [
        "# Human audit sample for evaluation set (b)",
        "",
        f"**{len(chosen)} questions** out of {len(questions)} generated, chosen "
        f"as described below. Set (b) is **synthetic**: an LLM wrote each "
        f"question from one chunk, and that chunk is then treated as the only "
        f"correct answer.",
        "",
        "## What you are being asked to decide",
        "",
        "For each question, mark it **GOOD** (genuinely answerable from the "
        "chunk shown, and a question someone might plausibly ask) or **BAD** "
        "(not answerable from that chunk, or answerable only with outside "
        "knowledge, or not a real question).",
        "",
        "## How this sample was chosen, and why not by model confidence",
        "",
        "The generating model was asked to rate its own confidence 1-5 that "
        "each question was answerable from its chunk alone. The distribution it "
        "produced was:",
        "",
        "| Self-rated confidence | Questions |",
        "|---|---:|",
    ]
    for score, count in sorted(confidence.items(), key=lambda kv: -(kv[0] or 0)):
        lines.append(f"| {score} | {count} |")
    lines += [
        "",
        "**That signal is unusable**: the model rated almost everything at the "
        "top of the scale, so ordering by it is close to arbitrary. This is "
        "itself a finding - a model's self-assessment is not a substitute for "
        "the human check this file exists for - and it is why the sample is "
        "chosen on something that actually varies:",
        "",
        f"- **{failures} questions where retrieval MISSED** the chunk the "
        f"question was written from, using `{args.method}`. These are the "
        f"informative ones: when the pipeline does not return the source "
        f"chunk, either the question is bad or retrieval is, and only a human "
        f"can say which.",
        f"- **{controls} random controls** from the rest. Without these, an "
        f"error rate measured only on failures would say nothing about the "
        f"set as a whole.",
        "",
    ]
    if not retrieval_measured:
        lines += [
            "> **Note:** `scale_metrics.json` was not available when this file "
            "was written, so no retrieval-failure group could be formed and "
            "the whole sample is a random control. Re-run "
            "`scripts/scale_metrics.py` and then this script to get the "
            "failure group.",
            "",
        ]
    lines += [
        "## How to read the result",
        "",
        "Count the BAD verdicts **separately for the two groups** - averaging "
        "them would mix a deliberately adversarial sample with a "
        "representative one.",
        "",
        "- **The random controls estimate the set's error rate.** If more than "
        "about 2 of the controls are BAD, treat the absolute Recall@K, MRR and "
        "Hit Rate figures for set (b) as unreliable and rely on the "
        "hand-written sets for absolute numbers. The *comparison between "
        "retrieval methods* survives a higher error rate than that, because "
        "every method is scored on the same questions and a mislabelled "
        "question penalises all of them equally.",
        "- **The retrieval failures diagnose the misses.** Each one that is "
        "BAD is a question the evaluation should never have counted, and the "
        "measured hit rate is correspondingly too low. Each one that is GOOD "
        "is a real retrieval failure worth investigating.",
        "",
        "A worked example of the arithmetic: if 8 of 20 failures are BAD, then "
        "8 of the misses were not retrieval's fault, and the hit rate on the "
        "remaining questions is the number to quote.",
        "",
        "## A labelling caveat found while writing this",
        "",
        "The `Cancer type` on each entry is the **document's** label from the "
        "fetch manifest, not the chunk's. A document covering several diseases "
        "gets one label, so a chunk about hepatoblastoma inside *Childhood "
        "Cancer Genomics (PDQ)* can be labelled with whichever cancer type the "
        "document as a whole resolved to. The per-cancer-type breakdowns in "
        "the metrics report inherit that imprecision; it is a reporting label, "
        "and nothing in retrieval reads it.",
        "",
        "---",
        "",
    ]

    for index, (question, group) in enumerate(chosen, start=1):
        row = by_question[question]
        body = chunk_text.get(row["chunk_id"], "(chunk text unavailable)")[:1200]
        lines += [
            f"## {index}. {question}",
            "",
            f"- **Why in this sample:** {group}",
            f"- **Self-rated confidence:** {row.get('model_confidence')}/5",
            f"- **Tier:** `{row['tier']}` | **Document's cancer-type label:** "
            f"`{row.get('cancer_type')}`",
            f"- **Source chunk:** `{row['chunk_id']}` "
            f"({row.get('chunk_tokens')} tokens)",
            f"- **Document:** {row['title']}",
            f"- **Section:** {row['section']}",
            "",
            "**Chunk text:**",
            "",
            "> " + body,
            "",
            "**Verdict (fill in):** GOOD / BAD -",
            "",
            "---",
            "",
        ]

    OUT.write_text("\n".join(lines), encoding="utf-8")
    print(f"  Questions in set (b)        : {len(questions)}")
    print(f"  Self-rated confidence spread: {dict(sorted(confidence.items(), key=lambda kv: -(kv[0] or 0)))}")
    print(f"  Retrieval failures available: {retrieval_measured} "
          f"({len(missed)} missed)")
    print(f"  Sample: {failures} failures + {controls} random controls "
          f"= {len(chosen)}")
    print(f"  Written: {OUT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
