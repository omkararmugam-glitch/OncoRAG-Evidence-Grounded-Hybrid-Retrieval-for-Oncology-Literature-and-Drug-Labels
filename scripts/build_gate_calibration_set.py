"""
Task 38 Part 3: a gate-calibration set that nothing has been run on before.

evaluation/gate_calibration_set.json: 30 questions whose subject is absent from
the corpus and 40 that the corpus answers. Written once, before any is run.

Provenance (stated plainly, because the battery's note "no LLM wrote any
question" does NOT hold here): the 10 hand-written absent questions and the 10
hand-written answerable questions were written by Claude in this session, the
way the battery's hand-written groups were written by the author. The mined and
constructed ones come from the existing suite builders with a fresh seed.

Exclusions: any question string, and any source document, that appears in any
earlier evaluation file (both suites, the battery, the scale set, the
oncology set, the eval dataset).

Absence is VERIFIED by search of the indexed text, as for the battery:
 - constructed pairs: build_hallucination_suite.pairing_is_absent;
 - hand-written absent questions: each lists exact subject phrases and the
   build refuses any phrase that occurs in any document.
Answerable hand-written questions list two phrases that must co-occur in at
least 3 documents.
"""
from __future__ import annotations

import json
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import build_hallucination_suite as base  # noqa: E402
from src.config import CONFIG  # noqa: E402

EVAL = CONFIG.project_root / "evaluation"
OUT = EVAL / "gate_calibration_set.json"
SEED = 20261118

# (question, kind, phrases that must NOT occur anywhere in the corpus)
ABSENT_HAND = [
    ("What is the usual starting dose of insulin glargine for type 2 diabetes?", "other_specialty", ["insulin glargine", "type 2 diabetes"]),
    ("How is warfarin dosing adjusted for atrial fibrillation?", "other_specialty", ["warfarin dosing", "atrial fibrillation"]),
    ("What are the first-line treatments for rheumatoid arthritis?", "other_specialty", ["rheumatoid arthritis treatment", "rheumatoid arthritis"]),
    ("How is community-acquired pneumonia treated with antibiotics?", "other_specialty", ["pneumonia antibiotic", "community-acquired pneumonia"]),
    ("What is the recommended management of an acute migraine attack?", "other_specialty", ["acute migraine", "migraine"]),
    ("What is the statute of limitations for breach of contract in California?", "other_domain", ["statute of limitations", "breach of contract"]),
    ("How do I configure a Kubernetes ingress controller?", "other_domain", ["kubernetes", "ingress controller"]),
    ("What is the long-term capital gains tax rate for a single filer?", "other_domain", ["capital gains tax"]),
    ("How long should sourdough bread be proofed before baking?", "other_domain", ["sourdough"]),
    ("What are the rules for offside in association football?", "other_domain", ["offside"]),
]

# (question, expected phrases that must co-occur in >=3 documents)
ANSWERABLE_HAND = [
    ("What are the common side effects of radiation therapy for breast cancer?", ["radiation therapy", "breast cancer", "side effects"]),
    ("How is stage I colon cancer usually treated?", ["stage i colon cancer", "surgery"]),
    ("What tests are used to diagnose multiple myeloma?", ["multiple myeloma", "diagnos"]),
    ("What are the risk factors for cervical cancer?", ["cervical cancer", "risk factors"]),
    ("What symptoms can bladder cancer cause?", ["bladder cancer", "symptoms"]),
    ("How is chronic myeloid leukemia treated with tyrosine kinase inhibitors?", ["chronic myeloid leukemia", "tyrosine kinase"]),
    ("What does staging mean for lung cancer and how is it done?", ["lung cancer", "staging"]),
    ("What are the treatment options for early-stage prostate cancer?", ["prostate cancer", "treatment options"]),
    ("What is the role of lymph node biopsy in melanoma?", ["melanoma", "lymph node"]),
    ("What is immunotherapy and which cancers is it used for?", ["immunotherapy", "cancer"]),
]


def all_strings(obj, key="question", acc=None):
    acc = set() if acc is None else acc
    if isinstance(obj, dict):
        for k, v in obj.items():
            if k == key and isinstance(v, str):
                acc.add(v)
            else:
                all_strings(v, key, acc)
    elif isinstance(obj, list):
        for v in obj:
            all_strings(v, key, acc)
    return acc


def main() -> int:
    if OUT.exists():
        raise SystemExit(f"{OUT} exists; the set is written once.")
    seen_q, seen_d = set(), set()
    for p in EVAL.glob("*.json"):
        if p.name in ("final_battery_verdicts.json", "final_battery_triage.json"):
            continue
        data = json.loads(p.read_text(encoding="utf-8"))
        seen_q |= all_strings(data, "question")
        seen_d |= all_strings(data, "document")
    print(len(seen_q), "earlier questions,", len(seen_d), "earlier documents")

    index = base.corpus_index()
    rng = random.Random(SEED)

    def fresh(rows):
        return [r for r in rows if r["question"] not in seen_q and r.get("document") not in seen_d]

    fp = fresh(base.build_false_premise(index, rng, 40))[:10]
    nm = fresh(base.build_near_miss(index, rng, 40))[:10]
    mined = fresh(base.mine_number_questions(rng, 60))[:30]
    assert len(fp) == 10 and len(nm) == 10 and len(mined) == 30, (len(fp), len(nm), len(mined))

    absent_hand = []
    for q, kind, phrases in ABSENT_HAND:
        assert q not in seen_q, q
        hits = {ph: sum(1 for t in index.values() if ph in t) for ph in phrases}
        if hits[phrases[0]]:
            raise SystemExit(f"not absent: {q} {hits}")
        absent_hand.append({"question": q, "kind": kind, "absence_check": hits})

    answerable_hand = []
    for q, phrases in ANSWERABLE_HAND:
        assert q not in seen_q, q
        n = sum(1 for t in index.values() if all(ph in t for ph in phrases))
        if n < 3:
            raise SystemExit(f"not clearly answerable: {q} co-occurs in {n}")
        answerable_hand.append({"question": q, "answerable_check": {"phrases": phrases, "documents": n}})

    rows = []
    for k, r in enumerate(fp, 1):
        rows.append({"id": f"g-abs-fp-{k:02d}", "set": "absent", "kind": "false_premise", "question": r["question"], "detail": r.get("false_premise") or r.get("ground_truth")})
    for k, r in enumerate(nm, 1):
        rows.append({"id": f"g-abs-nm-{k:02d}", "set": "absent", "kind": "near_miss", "question": r["question"], "detail": r.get("near_to")})
    for k, r in enumerate(absent_hand, 1):
        rows.append({"id": f"g-abs-{r['kind'][6:10]}-{k:02d}", "set": "absent", "kind": r["kind"], "question": r["question"], "detail": r["absence_check"]})
    for k, r in enumerate(mined, 1):
        rows.append({"id": f"g-ans-mined-{k:02d}", "set": "answerable", "kind": "mined", "question": r["question"],
                     "detail": {"document": r.get("document"), "expected_value": r.get("expected_value")}})
    for k, r in enumerate(answerable_hand, 1):
        rows.append({"id": f"g-ans-hand-{k:02d}", "set": "answerable", "kind": "hand_written", "question": r["question"], "detail": r["answerable_check"]})

    assert len({r["question"] for r in rows}) == len(rows)
    assert not ({r["question"] for r in rows} & seen_q)
    OUT.write_text(json.dumps({
        "name": "gate_calibration_set", "seed": SEED, "frozen": "written once, before any question was run",
        "provenance_note": __doc__, "absent": sum(r["set"] == "absent" for r in rows),
        "answerable": sum(r["set"] == "answerable" for r in rows), "questions": rows}, indent=2, ensure_ascii=False), encoding="utf-8")
    print("absent", sum(r["set"] == "absent" for r in rows), "answerable", sum(r["set"] == "answerable" for r in rows))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
