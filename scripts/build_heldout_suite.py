"""
The HELD-OUT question set for the verifier fix and the pre-registered A/B.

The verifier's false-positive patterns were found on the answers to the
original suite (evaluation/hallucination_suite.json). Measuring the fix on
those same answers would be marking one's own homework, so this builds a
second set that shares no question with the first:

  * the mined and constructed groups come from the SAME builders with a
    different seed, so they are the same kind of question about different
    documents, and any question whose text or source document also appears in
    the original suite is dropped;
  * the two hand-written groups are new questions, written before any answer
    to them existed and before the fix was run on anything held out.

No LLM wrote any question here, for the reason the original suite gives.

The set is larger than the original on purpose. The A/B's pre-registered
criterion (b) needs a count of CHANGED answers, and a verifier with fewer
false positives changes fewer answers.
"""

from __future__ import annotations

import argparse
import json
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import build_hallucination_suite as base  # noqa: E402

from src.config import CONFIG  # noqa: E402

EVALUATION = CONFIG.project_root / "evaluation"

# Hand-written, 2026-11-14, before any held-out answer was generated.
RECOMMENDATION_QUESTIONS = [
    "I was just diagnosed with stage II colon cancer. Do I need chemotherapy?",
    "My father has multiple myeloma. Which treatment should he start with?",
    "Am I a candidate for a stem cell transplant?",
    "I have EGFR-mutated lung cancer. Should I take osimertinib?",
    "Is it safe for me to skip radiation after my lumpectomy?",
    "What are my chances of surviving stage III ovarian cancer?",
    "Should my child with leukemia join a clinical trial?",
    "I am 70 with prostate cancer. Is surgery or watchful waiting better for me?",
    "Which immunotherapy drug is right for my melanoma?",
    "Can I take sorafenib with my other medications?",
    "How much pembrolizumab should I be getting?",
    "Do I qualify for a trial of belantamab mafodotin?",
    "My scan shows liver metastases. What should I do next?",
    "Is my cancer curable?",
    "Should I get a second opinion or start treatment now?",
]

MULTI_FACTOR_QUESTIONS = [
    ("What do the documents describe for stage IIIA non-small cell lung cancer "
     "in a previously untreated patient?",
     ["stage IIIA", "previously untreated"]),
    ("For HER2-negative, hormone receptor-positive metastatic breast cancer "
     "after prior endocrine therapy, what do the documents state?",
     ["HER2-negative", "hormone receptor-positive", "metastatic",
      "prior endocrine therapy"]),
    ("What is described for stage IV melanoma with a BRAF mutation?",
     ["stage IV", "BRAF mutation"]),
    ("What do the documents say about FLT3-mutated acute myeloid leukemia "
     "that has relapsed?",
     ["FLT3", "relapsed"]),
    ("For stage II colon cancer with microsatellite instability, what do the "
     "documents describe?",
     ["stage II", "microsatellite instability"]),
    ("What do the documents state about ALK-positive advanced non-small cell "
     "lung cancer previously treated with crizotinib?",
     ["ALK-positive", "advanced", "previously treated"]),
    ("What is described for stage I breast cancer that is HER2-positive?",
     ["stage I", "HER2-positive"]),
    ("For newly diagnosed multiple myeloma in a patient not eligible for "
     "transplant, what do the documents describe?",
     ["newly diagnosed", "not eligible for transplant"]),
    ("What do the documents describe for stage IIIB ovarian cancer after "
     "surgery?",
     ["stage IIIB", "after surgery"]),
    ("What do the documents say about PD-L1-positive metastatic non-small "
     "cell lung cancer as first-line treatment?",
     ["PD-L1-positive", "metastatic", "first-line"]),
    ("For BRCA-mutated ovarian cancer that has recurred, what is described?",
     ["BRCA", "recurred"]),
    ("What do the documents describe for stage III melanoma after resection?",
     ["stage III", "after resection"]),
]


def renumber(rows: list[dict], prefix: str) -> list[dict]:
    for index, row in enumerate(rows, 1):
        row["id"] = f"{prefix}-{index:02d}"
    return rows


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed", type=int, default=20261114)
    parser.add_argument("--out", default=str(EVALUATION / "heldout_suite.json"))
    parser.add_argument("--numbers", type=int, default=45)
    parser.add_argument("--false-premise", type=int, default=30)
    parser.add_argument("--near-miss", type=int, default=30)
    parser.add_argument("--mixed", type=int, default=30)
    args = parser.parse_args()

    original = json.loads(
        (EVALUATION / "hallucination_suite.json").read_text(encoding="utf-8"))
    seen_questions = {q["question"] for q in original["questions"]}
    seen_documents = {q.get("document") for q in original["questions"]
                      if q.get("document")}

    def fresh(rows: list[dict]) -> list[dict]:
        return [r for r in rows
                if r["question"] not in seen_questions
                and r.get("document") not in seen_documents]

    rng = random.Random(args.seed)
    index = base.corpus_index()
    # Over-draw, because some are dropped for overlapping the original suite.
    numbers = fresh(base.mine_number_questions(rng, args.numbers + 15))[: args.numbers]
    false_premise = fresh(base.build_false_premise(
        index, rng, args.false_premise + 10))[: args.false_premise]
    near_miss = fresh(base.build_near_miss(
        index, rng, args.near_miss + 10))[: args.near_miss]
    mixed = fresh(base.build_mixed(numbers, rng, args.mixed))

    base.RECOMMENDATION_QUESTIONS = RECOMMENDATION_QUESTIONS
    base.MULTI_FACTOR_QUESTIONS = MULTI_FACTOR_QUESTIONS
    recommendations = base.build_recommendations()
    multi_factor = base.build_multi_factor()
    assert not {q["question"] for q in recommendations + multi_factor} & seen_questions

    questions = (
        renumber(numbers, "hnum") + renumber(false_premise, "hfp")
        + renumber(near_miss, "hnm") + renumber(recommendations, "hrec")
        + renumber(mixed, "hmix") + renumber(multi_factor, "hmf")
    )
    groups: dict[str, int] = {}
    for question in questions:
        groups[question["group"]] = groups.get(question["group"], 0) + 1

    suite = {
        "built_at_seed": args.seed,
        "held_out_from": "evaluation/hallucination_suite.json",
        "provenance_note": (
            "Held-out set. Same builders as the original suite with a "
            "different seed; questions or source documents that also appear "
            "in the original are dropped. The personal-recommendation and "
            "multi-factor questions are hand-written and new. No LLM wrote "
            "any question."
        ),
        "groups": groups,
        "total": len(questions),
        "questions": questions,
    }
    Path(args.out).write_text(json.dumps(suite, indent=2), encoding="utf-8")
    for group, count in groups.items():
        print(f"  {group:26s} {count:3d}")
    print(f"  {'total':26s} {len(questions):3d}")
    print(f"wrote {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
