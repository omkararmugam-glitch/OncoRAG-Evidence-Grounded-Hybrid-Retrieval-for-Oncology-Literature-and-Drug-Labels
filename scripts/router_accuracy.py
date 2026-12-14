"""Router accuracy against evaluation/router_labels.json (labelled before the router was run on them)."""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.stdout.reconfigure(encoding="utf-8")

from rag.orchestrator.router import route  # noqa: E402
from src.evaluation import wilson_interval  # noqa: E402

texts = {q["id"]: q["question"] for f in ("final_battery", "v13_heldout")
         for q in json.loads((ROOT / f"evaluation/{f}.json").read_text(encoding="utf-8"))["questions"]}
rows = []
for q in json.loads((ROOT / "evaluation/router_labels.json").read_text(encoding="utf-8"))["questions"]:
    got, rule = route(q.get("question") or texts[q["id"]])
    rows.append({"id": q["id"], "label": q["route"], "routed": got, "rule": rule})
right = sum(r["label"] == r["routed"] for r in rows)
lo, hi = wilson_interval(right, len(rows))
result = {"correct": right, "n": len(rows), "wilson95": [round(lo, 3), round(hi, 3)], "rows": rows}
(ROOT / "evaluation/results/router_accuracy.json").write_text(json.dumps(result, indent=1), encoding="utf-8")
print(f"{right}/{len(rows)} [{lo:.3f}, {hi:.3f}]")
for r in rows:
    if r["label"] != r["routed"]:
        print(" ", r["id"], "labelled", r["label"], "routed", r["routed"], "|", r["rule"])
