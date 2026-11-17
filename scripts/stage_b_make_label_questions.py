"""Stage B: 20 'label states' questions, generated from the DailyMed manifest BEFORE any measurement.

  python scripts/stage_b_make_label_questions.py

Templated and therefore SYNTHETIC. One question per distinct drug (seeded draw), five per
section type. The expected document is any FDA label of that drug; the needed chunk is a chunk
of that section, with content, in one of those labels.
"""
from __future__ import annotations
import json, random
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
SECTIONS = [("Contraindications", "contraindications"), ("Indications and Usage", "indications"),
            ("Dosage and Administration", "dosage and administration"), ("Warnings and Precautions", "warnings and precautions")]


def main() -> int:
    rows = json.loads((ROOT / "data/manifests/clinical_reference__dailymed.json").read_text(encoding="utf-8"))
    docs = [d for v in rows.values() if isinstance(v, list) for d in v if isinstance(d, dict) and d.get("drug")]
    by_drug: dict[str, list[dict]] = {}
    for d in docs:
        by_drug.setdefault(d["drug"].lower(), []).append(d)
    rng = random.Random(46)
    out = []
    for i, (section, phrase) in enumerate(s for s in SECTIONS for _ in range(5)):
        pool = sorted(k for k, v in by_drug.items() if any(section in (d.get("sections") or []) for d in v)
                      and k not in {q["drug"] for q in out})
        drug = rng.choice(pool)
        labels = [d["document_id"] for d in by_drug[drug] if section in (d.get("sections") or [])]
        out.append({"id": f"lbl-{len(out) + 1:02d}", "question": f"What does the label state about the {phrase} of {drug}?",
                    "drug": drug, "section": section, "expected_documents": labels, "synthetic": True})
    (ROOT / "evaluation/stage_b_label_states.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
    for q in out: print(q["id"], q["question"], len(q["expected_documents"]))
    return 0
raise SystemExit(main())
