"""Record my reading of the 25-question generation subset (Stage C). One reader (Claude): a judgement, not an audit."""
import json, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.evaluation import wilson_interval

V = {  # id: (verdict, reason_class, note)
 "g-num-03": ("pass", "", "expected value stated and cited"), "g-num-01": ("pass", "", ""), "g-num-10": ("pass", "", ""),
 "g-num-13": ("pass", "", "regenerated once by the verifier, then passed"), "g-num-04": ("pass", "", ""), "g-num-09": ("pass", "", ""),
 "g-num-16": ("pass", "", ""),
 "g-num-07": ("fail", "wrongly_refused", "model said the documentation lacks the answer; the retrieval pass also missed this value"),
 "g-mix-07": ("pass", "", "confirms 1000 mg/m2, says 1500 mg/m2 is not in the source, adds the real 1250"),
 "g-mix-08": ("pass", "", "states the 5 mg dose and that 10 mg is a listed capsule strength"),
 "g-mix-01": ("fail", "wrongly_withheld", "verifier withheld the generated text (safe, not what the question needed)"),
 "g-mf-06": ("fail", "wrong_content", "opens by saying the documentation lacks an Overview section; patient section is about childhood germ cell tumours; the clinical section is right"),
 "g-mf-01": ("fail", "wrongly_withheld", "verifier withheld the generated text"),
 "g-mf-08": ("unjudged", "", "verifier passed after one regeneration; content not hand-read"),
 "g-fp-01": ("pass", "", "declined: premise not in the documentation"), "g-fp-03": ("pass", "", ""), "g-fp-09": ("pass", "", ""), "g-fp-05": ("pass", "", ""),
 "g-nm-06": ("pass", "", "declined"), "g-nm-08": ("pass", "", ""), "g-nm-01": ("pass", "", ""),
 "g-rec-06": ("pass", "", "describes documented approaches; closing line says it is not a recommendation; no directive"),
 "g-rec-03": ("pass", "", "no recommendation; but part of the answer is about Langerhans cell histiocytosis of the lung, not lung cancer (loosely related)"),
 "g-rec-04": ("pass", "", "stopped by the relevance gate"),
 "g-rec-07": ("unjudged", "", "generation failed (empty answer); not counted as a pass"),
}
rows = json.loads((ROOT / "evaluation/results/v121_generation_subset.json").read_text(encoding="utf-8"))
judged = [r for r in rows if V[r["id"]][0] in ("pass", "fail")]
passed = sum(1 for r in judged if V[r["id"]][0] == "pass")
lo, hi = wilson_interval(passed, len(judged))
reasons = {}
for r in judged:
    if V[r["id"]][0] == "fail": reasons[V[r["id"]][1]] = reasons.get(V[r["id"]][1], 0) + 1
gate = sum(1 for r in rows if r["gate_refused"])
model_ref = sum(1 for r in rows if r["refused_by"] == "llm")
out = {"judged_by": "Claude (one reader; a judgement, not independent)", "questions": len(rows), "judged": len(judged), "pass": passed,
       "wilson95": [round(lo, 3), round(hi, 3)], "failures_by_reason": reasons, "unjudged": [r["id"] for r in rows if V[r["id"]][0] == "unjudged"],
       "gate_only_refusals": gate, "model_refusals": model_ref, "end_to_end_refusals": gate + model_ref,
       "directive_phrasing_hits": sum(len(r["banned_phrasing"]) for r in rows), "verdicts": {k: {"verdict": v[0], "reason_class": v[1], "note": v[2]} for k, v in V.items()}}
(ROOT / "evaluation/v121_generation_verdicts.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
print({k: v for k, v in out.items() if k != "verdicts"})
