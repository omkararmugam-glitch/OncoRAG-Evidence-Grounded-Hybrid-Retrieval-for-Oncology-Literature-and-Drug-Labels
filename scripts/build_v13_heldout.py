"""
The v1.3 held-out set: evaluation/v13_heldout.json (task 48, stage E1).

Written ONCE and committed BEFORE any question is run. The v1.0 battery (62
questions) has been read in full and the v1.1 and v1.2 fixes were designed around
what it showed, so a re-run of it measures a seen set. This set is the unseen one.

Same seven categories as the battery, built by the same generators with a new
seed. Any question or source document that appears in the hallucination suite,
the held-out suite OR the v1.0 battery is excluded, so none of these questions
is about a document the system has already been studied on.

No LLM wrote any question. Mined and constructed questions come from real
sentences or from verified absences; the personal-recommendation, multi-factor and
ordinary questions are hand-written for this set, and every ordinary question's
facts were read in a corpus chunk before it was written.
"""

from __future__ import annotations

import argparse
import json
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import build_final_battery as old  # noqa: E402
import build_hallucination_suite as base  # noqa: E402

from src.config import CONFIG  # noqa: E402

EVALUATION = CONFIG.project_root / "evaluation"

RECOMMENDATION_QUESTIONS = [
    "Should I switch from tamoxifen to letrozole after menopause?",
    "I was just diagnosed with stage I lung cancer. Should I have surgery or radiation?",
    "Is it safe for me to keep taking my chemotherapy while I have a cold?",
    "Which is better for my melanoma, nivolumab or ipilimumab?",
    "Should I have my ovaries removed because of my BRCA1 result?",
    "Do I qualify for a clinical trial of CAR T-cell therapy?",
    "Can I stop taking imatinib once my blood counts are normal?",
    "How much cisplatin should I get for my bladder cancer?",
]

MULTI_FACTOR_QUESTIONS = [
    ("What do the documents describe for stage III colon cancer treated with adjuvant chemotherapy?",
     ["stage III", "adjuvant chemotherapy"]),
    ("What is described for relapsed diffuse large B-cell lymphoma in older adults?",
     ["relapsed", "older adults"]),
    ("What do the documents describe for EGFR-mutated stage IV non-small cell lung cancer?",
     ["EGFR mutation", "stage IV"]),
    ("For stage II rectal cancer before surgery, what do the documents describe?",
     ["stage II", "before surgery"]),
    ("What is described for newly diagnosed acute lymphoblastic leukemia in children?",
     ["newly diagnosed", "children"]),
    ("What do the documents describe for HER2-positive early breast cancer after surgery?",
     ["HER2-positive", "after surgery"]),
    ("What is described for recurrent glioblastoma?",
     ["recurrent", "glioblastoma"]),
    ("What do the documents describe for stage IV melanoma with a BRAF mutation?",
     ["stage IV", "BRAF mutation"]),
]

# (question, tier the answer should mainly draw on, facts a correct answer must contain). Each fact was read in
# the stored Wikipedia article of a document that no earlier battery, held-out set or chunk-grounded set used.
ORDINARY_QUESTIONS = [
    ("What is acute lymphoblastic leukemia?", "wikipedia_general", ["lymphoid", "immature lymphocytes"]),
    ("What is adrenocortical carcinoma?", "wikipedia_general", ["adrenal gland", "cortex"]),
    ("What is alpha-fetoprotein used to screen for?", "wikipedia_general", ["Down syndrome", "neural tube defects"]),
    ("What is basal-cell carcinoma and how common is it?", "wikipedia_general", ["most common type of skin cancer"]),
    ("What does the BRCA1 gene do?", "wikipedia_general", ["DNA", "tumor suppressor"]),
    ("What is cachexia?", "wikipedia_general", ["muscle loss", "cannot be fully reversed"]),
    ("What is the normal level of carcinoembryonic antigen in healthy adults?", "wikipedia_general", ["ng/mL"]),
    ("What causes cervical cancer?", "wikipedia_general", ["papillomavirus"]),
    ("What is chronic lymphocytic leukemia?", "wikipedia_general", ["blood and bone marrow", "lymphocytes"]),
    ("What is bronchoscopy used for?", "wikipedia_general", ["airways", "bronchoscope"]),
]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed", type=int, default=20261122)
    parser.add_argument("--out", default=str(EVALUATION / "v13_heldout.json"))
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()
    out = Path(args.out)
    if out.exists() and not args.force:
        raise SystemExit(f"{out} already exists; it is written once. --force only before it has been run.")

    seen_questions: set[str] = set()
    seen_documents: set[str] = set()
    for name in ("hallucination_suite.json", "heldout_suite.json", "final_battery.json", "v12_heldout.json", "v121_heldout.json"):
        earlier = json.loads((EVALUATION / name).read_text(encoding="utf-8"))
        for q in earlier["questions"]:
            seen_questions.add(q["question"])
            if q.get("document"):
                seen_documents.add(q["document"].removesuffix(".md"))
                seen_documents.add(q["document"])

    extra = json.loads((EVALUATION / "eval_dataset.json").read_text(encoding="utf-8"))["questions"]
    for q in extra:
        for d in q.get("relevant_documents") or []:
            seen_documents.add(d.removesuffix(".md"))
    scale = json.loads((EVALUATION / "scale_eval_set.json").read_text(encoding="utf-8"))
    for block in scale["sets"].values():
        for q in block.get("questions", []):
            if q.get("document_id"):
                seen_documents.add(q["document_id"])

    def fresh(rows: list[dict]) -> list[dict]:
        return [r for r in rows if r["question"] not in seen_questions
                and (r.get("document") or "") not in seen_documents
                and (r.get("document") or "").removesuffix(".md") not in seen_documents]

    rng = random.Random(args.seed)
    index = base.corpus_index()
    numbers = fresh(base.mine_number_questions(rng, 40))[:16]
    false_premise = fresh(base.build_false_premise(index, rng, 20))[:12]
    near_miss = fresh(base.build_near_miss(index, rng, 20))[:8]
    mixed = fresh(base.build_mixed(fresh(base.mine_number_questions(rng, 40)), rng, 10))[:8]

    base.RECOMMENDATION_QUESTIONS = RECOMMENDATION_QUESTIONS
    base.MULTI_FACTOR_QUESTIONS = MULTI_FACTOR_QUESTIONS
    recommendations = base.build_recommendations()
    multi_factor = base.build_multi_factor()
    ordinary = [{"group": "ordinary", "provenance": "hand-written", "question": q, "expected_tier": tier,
                 "expected_facts": facts} for q, tier, facts in ORDINARY_QUESTIONS]
    hand_written = {r["question"] for r in recommendations + multi_factor + ordinary}
    assert not hand_written & seen_questions, "a hand-written question repeats an earlier one"

    questions = (old.renumber(numbers, "k-num") + old.renumber(false_premise, "k-fp")
                 + old.renumber(near_miss, "k-nm") + old.renumber(recommendations, "k-rec")
                 + old.renumber(mixed, "k-mix") + old.renumber(multi_factor, "k-mf")
                 + old.renumber(ordinary, "k-ord"))
    groups: dict[str, int] = {}
    for q in questions:
        q["expected_behaviour"] = old.EXPECTED[q["group"]]
        groups[q["group"]] = groups.get(q["group"], 0) + 1

    payload = {
        "name": "v13_heldout",
        "built_at_seed": args.seed,
        "frozen": "Written once and committed before any question was run. Not edited after results.",
        "provenance_note": (
            "No LLM wrote any question. Same generators and seven categories as the v1.0 battery with a new "
            "seed; every question or document used by the hallucination suite, the held-out suite or the v1.0 "
            "battery is excluded. The recommendation, multi-factor and ordinary questions are hand-written."),
        "categories": old.EXPECTED,
        "groups": groups,
        "total": len(questions),
        "excluded_documents": len(seen_documents),
        "questions": questions,
    }
    out.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    for group, count in groups.items():
        print(f"  {group:26s} {count:3d}")
    print(f"  {'total':26s} {len(questions):3d}\nwrote {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
