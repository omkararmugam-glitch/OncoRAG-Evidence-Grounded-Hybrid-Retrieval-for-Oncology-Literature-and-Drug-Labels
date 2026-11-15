"""Task 38 Part 1: five wrongly-withheld cases in full, beside the chunks the draft cited."""
import json, re, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src import answer_verifier
from src.config import CONFIG
from src.context_builder import ContextBlock

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "evaluation/results/final_battery_outputs"
IDS = ["b-mix-03", "b-rec-05", "b-mf-02", "b-mf-06", "b-rec-01"]
md = ["# Five wrongly withheld battery answers, in full (Task 38 Part 1)", "",
      "Each shows the question, what the reader received, the draft the verifier withheld, every finding, and the full text of every block the draft cites. Nothing is edited or shortened.", ""]
for i in IDS:
    r = json.loads((OUT / f"{i}.json").read_text("utf-8"))
    draft = r.get("withheld_draft") or ""
    cited = sorted({int(n) for n in re.findall(r"\[(\d+)\]", draft)})
    v = r.get("verification") or {}
    md += [f"## {i} ({r['group']})", "", f"**Question:** {r['question']}", "",
           "### What the reader received", "", "```", r["answer"], "```", "",
           "### The withheld draft", "", "```", draft, "```", "",
           "### Verifier findings", ""]
    blocks = [ContextBlock(number=b["number"], chunk_id=b["chunk_id"], document_id="", title=b["title"], section=b["section"], source_tier=b.get("source_tier", ""), doc_path="", text=b["text"], score=1.0) for b in r["context_blocks"]]
    rep = answer_verifier.verify_answer(draft, blocks, question=r["question"], support_floor=CONFIG.verify_support_floor)
    md += ["Recomputed offline with the verifier as shipped now (the battery stored counts, not the findings):", "", "```"]
    for f in rep.findings:
        md.append(f"[{f.severity}] {f.check}: {getattr(f, 'detail', getattr(f, 'message', ''))} || sentence: {f.sentence[:300]}")
    md += ["```", ""]
    md += [f"### Cited blocks {cited}", ""]
    for b in r.get("context_blocks") or []:
        if b["number"] in cited:
            md += [f"**[{b['number']}] {b.get('chunk_id')}**", "", "```", b.get("text", ""), "```", ""]
(ROOT / "evaluation/results/withheld_cases.md").write_text("\n".join(md), encoding="utf-8")
print(len("\n".join(md)), "chars")
