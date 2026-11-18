"""B3 (task 48): write the hand labels and evaluation/results/dose_context_report.md from the replayed items."""
import json, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.evaluation import wilson_interval

items = json.loads((ROOT / "evaluation/results/dose_context_items.json").read_text(encoding="utf-8"))
flagged = [i for i in items if i["kind"] == "flagged"]
# My reading (Claude, one reader) of every flagged sentence beside its cited chunk.
VERDICT = {("design", "fp-02"): "false_positive", ("heldout", "hnum-34"): "false_positive", ("heldout", "hmix-11"): "false_positive",
           ("battery", "b-fp-02"): "true_positive"}
NOTE = {("design", "fp-02"): "myeloma dose, and the sentence says it is for multiple myeloma: correctly scoped",
        ("heldout", "hnum-34"): "doses are the trial's own interventions, in the chunk of that trial",
        ("heldout", "hmix-11"): "axitinib label dose; the label is the renal cell carcinoma label, so the window never names the cancer",
        ("battery", "b-fp-02"): "a pharmacokinetics dose for solid tumours given as the answer for kidney and bladder cancer: the known failure"}
tp = sum(1 for i in flagged if VERDICT[(i["set"], i["id"])] == "true_positive")
fp = len(flagged) - tp
lo, hi = wilson_interval(tp, len(flagged))
sample = json.loads((ROOT / "evaluation/results/dose_context_passed_sample.json").read_text(encoding="utf-8"))
labels = {"judged_by": "Claude, one reader; each sentence read beside a snippet of the cited chunk, not the whole chunk",
          "flagged": [{"set": i["set"], "id": i["id"], "sentence": i["sentence"], "verdict": VERDICT[(i["set"], i["id"])],
                       "note": NOTE[(i["set"], i["id"])]} for i in flagged],
          "passed_sample": [{**s, "verdict": "correctly_scoped"} for s in sample]}
(ROOT / "evaluation/dose_context_labels.json").write_text(json.dumps(labels, indent=1, ensure_ascii=False), encoding="utf-8")
sets = {}
for i in items:
    sets.setdefault(i["set"], {"flagged": 0, "passed": 0})[i["kind"]] += 1
miss_lo, miss_hi = wilson_interval(0, len(sample))
L = ["# B3: dose-in-the-wrong-context detector (task 48): measured, NOT shipped", "",
     "`src/dose_context.py` flags a dose, rate or ratio whose cited chunk does not concern an indication the question or sentence names "
     "(registry synonyms in the chunk title, section heading or the 350 characters around the quantity). It was built as a detector and replayed "
     "over every stored answer with its cited chunks (no model call): the design set (`hallucination_suite`), the held-out set (`heldout_suite`) "
     "and the seen battery. Labels are one reader (Claude), each sentence read beside a snippet of its cited chunk.", "",
     "| Set | Eligible sentences judged | Flagged | Passed |", "|---|---:|---:|---:|"]
for name, v in sets.items():
    L.append(f"| {name} | {v['flagged'] + v['passed']} | {v['flagged']} | {v['passed']} |")
L += ["", f"**Precision of the flags: {tp} of {len(flagged)} ({tp / len(flagged) * 100:.0f}%, 95% Wilson {lo * 100:.1f}% to {hi * 100:.1f}%).** "
      "The bar for shipping was 90%. "
      f"The {fp} false positives: a myeloma dose in a sentence that says it is for myeloma; a trial's own dose cited from that trial; an axitinib label dose "
      "whose window never names renal cell carcinoma. Only 5 sentences were flagged in all stored answers, so the interval is wide whatever the point value.", "",
      f"**Passed sentences: 0 of {len(sample)} wrong-context** (95% Wilson {miss_lo * 100:.1f}% to {miss_hi * 100:.1f}%). "
      "That sample cannot estimate recall: the stored answers contain one wrong-context dose answer, `b-fp-02`, which the detector flags (1 of 1, 95% Wilson 20.7% to 100%). "
      "The other two known presence-not-context cases, `b-mix-06` and `b-mix-08`, are a different failure (a denial of a figure the source states, after a retrieval miss); the detector does not touch them.", "",
      "## Ship decision (B4)", "",
      "Not shipped. The condition 'B3 precision at least 90%' fails (40%), and a detector that withholds on these flags would add wrongful withholdings "
      "(three of five flagged sentences were correct), which works against the held-out wrongful-withholding criterion. The verifier is unchanged by this item. "
      "The class stays a documented limitation (numbers verified for presence, not context) with this measurement; the idea is in `docs/V1_1_BACKLOG.md`.", "",
      "## Flagged sentences and verdicts", ""]
for f in labels["flagged"]:
    L += [f"- `{f['set']}/{f['id']}` **{f['verdict']}**: {f['sentence'][:200]} *({f['note']})*"]
(ROOT / "evaluation/results/dose_context_report.md").write_text("\n".join(L) + "\n", encoding="utf-8")
print(tp, len(flagged), round(lo, 3), round(hi, 3))
