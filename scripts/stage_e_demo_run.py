"""Stage E: run the demo questions on the FINAL build (full pipeline as shipped) and save the outputs.
The eight are those fixed in task 39 (docs/DEMO_SCRIPT.md); b-nm-02 and b-mf-04 are the alternates from
evaluation/demo_selection.json; b-fp-02 is the known failure. Nothing is swapped after seeing output."""
import json, sys, time
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.pipeline import RAGPipeline
IDS = ["b-num-03", "b-fp-01", "b-nm-01", "b-rec-02", "b-mix-01", "b-mf-01", "b-ord-01", "b-ord-02", "b-nm-02", "b-mf-04", "b-fp-02"]
qs = {q["id"]: q for q in json.loads((ROOT / "evaluation/final_battery.json").read_text(encoding="utf-8"))["questions"]}
import os
out_dir = ROOT / "evaluation/results" / os.environ.get("DEMO_OUT", "v121_demo_outputs"); out_dir.mkdir(exist_ok=True)
p = RAGPipeline(); p.warm_up()
for i in IDS:
    f = out_dir / f"{i}.json"
    if f.exists() and json.loads(f.read_text(encoding="utf-8")).get("generated") is not None and json.loads(f.read_text(encoding="utf-8")).get("answer"):
        continue
    a = None
    for _ in range(2):
        a = p.answer(qs[i]["question"])
        if a.generated or a.error == "relevance_gate": break
        time.sleep(30)
    f.write_text(json.dumps({"id": i, "question": qs[i]["question"], "generated": a.generated, "error": a.error, "refused_by": a.refused_by,
                             "verification_outcome": a.verification_outcome, "answer": a.answer or ""}, indent=1, ensure_ascii=False), encoding="utf-8")
    print(i, a.generated, a.refused_by, a.verification_outcome, flush=True)
    time.sleep(6)
