"""Task 39 Part 1: every 'wrongly withheld' battery draft, re-checked with today's verifier. Read-only."""
import json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src import answer_verifier
from src.config import CONFIG
from src.context_builder import ContextBlock
O = CONFIG.project_root / "evaluation/results/final_battery_outputs"
IDS = ["b-num-06","b-num-08","b-num-10","b-rec-01","b-rec-03","b-rec-05","b-rec-08","b-mix-03","b-mf-02","b-mf-06","b-ord-05","b-ord-08"]
out = {}
for i in IDS:
    r = json.loads((O / f"{i}.json").read_text("utf-8"))
    bl = [ContextBlock(number=b["number"], chunk_id=b["chunk_id"], document_id="", title=b["title"], section=b["section"], source_tier=b.get("source_tier",""), doc_path="", text=b["text"], score=1.0) for b in r["context_blocks"]]
    rep = answer_verifier.verify_answer(r["withheld_draft"], bl, question=r["question"], support_floor=CONFIG.verify_support_floor)
    fs = [(f.severity, f.check, f.sentence[:160]) for f in rep.findings if f.severity != "unverified"]
    out[i] = {"question": r["question"], "findings_now": fs}
    print("=====", i, "|", r["question"][:100]); print("  findings now:", len(fs))
    for f in fs: print("   ", f[0], f[1], "|", f[2])
(CONFIG.project_root / "evaluation/results/withheld_recount_findings.json").write_text(json.dumps(out, indent=1, ensure_ascii=False), encoding="utf-8")
