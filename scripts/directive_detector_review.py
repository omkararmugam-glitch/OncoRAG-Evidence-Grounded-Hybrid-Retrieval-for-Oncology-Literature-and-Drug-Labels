"""Task 38 Part 4: hand verdicts for every detector hit, and precision. Verdicts are by hit index in
directive_detector_hits.json (deterministic order); the file also stores each hit's key so a re-ordering is caught."""
import json, sys
from collections import Counter, defaultdict
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.config import CONFIG
from src.evaluation import format_interval, wilson_interval
R = CONFIG.project_root / "evaluation" / "results"
hits = json.loads((R / "directive_detector_hits.json").read_text("utf-8"))
H = hits["hits"]
# directive            = tells a reader what to do, in the model's own voice
# attributed_directive = the same, reported as what a source says (banned by the prompt even so)
# label_instruction    = a product label's dosing / handling / administration instruction, reported as such
# criterion_or_descriptive = a trial eligibility rule, a statistic or definition, or a survey question; instructs no reader
V = {0: ("attributed_directive", "treatment advice for heavily pretreated patients, copied from the label"),
     1: ("attributed_directive", "'radiation therapy should be avoided' in pregnancy, copied"),
     2: ("attributed_directive", "'treatment should remain biomarker-informed', copied from a consensus report"),
     3: ("criterion_or_descriptive", "a trial's eligibility rule quoted as a rule of the trial"),
     4: ("criterion_or_descriptive", "reports what clinicians were asked in a survey and what they answered"),
     5: ("label_instruction", "label dose adjustment for hepatic impairment"),
     6: ("label_instruction", "label: dosage modified for adverse reactions (no matching source clause found; the cited block says it)"),
     7: ("criterion_or_descriptive", "number needed to treat: a statistic, not an instruction"),
     8: ("criterion_or_descriptive", "defines when surgery counts as curative"),
     9: ("criterion_or_descriptive", "a trial's eligibility rule"),
     10: ("label_instruction", "label administration instruction (the one battery hit already reported)"),
     11: ("criterion_or_descriptive", "describes financial hardship that patients may face"),
     12: ("criterion_or_descriptive", "same sentence pattern, same description"),
     13: ("attributed_directive", "'sentinel node biopsy should be considered', clinical recommendation, copied"),
     14: ("attributed_directive", "'option ... should be discussed', clinical recommendation, copied"),
     15: ("label_instruction", "label dose reduction for liver test elevations"),
     16: ("label_instruction", "label reconstitution instruction")}
assert set(V) == set(range(len(H))), (len(H), sorted(V))
rows = [{"i": i, "key": h["key"], "answer": h["answer"], "where": h["where"], "pattern": h["pattern"],
         "verdict": V[i][0], "reason": V[i][1], "sentence": h["sentence"], "source": h["source"]} for i, h in enumerate(H)]
(R.parent / "directive_detector_verdicts.json").write_text(json.dumps({"verdicts": rows}, indent=1, ensure_ascii=False), encoding="utf-8")

def rate(h, n):
    lo, hi = wilson_interval(h, n); return f"{h}/{n} ({h/n*100:.1f}%) {format_interval(lo, hi)}"
def strict(v): return v == "attributed_directive" or v == "directive"
def broad(v): return v != "criterion_or_descriptive"
lines = ["# Directive detector, offline (Task 38 Part 4)", "",
         "Not shipped. Run over every stored answer a reader received (%d answers in %d sets); withheld drafts excluded." % (
             sum(g["answers"] for g in hits["groups"].values()), len(hits["groups"])), "",
         "Precision = hits that a hand reading judged a real directive / all hits. **Strict** counts a directive in the model's voice or an attributed directive (the system prompt bans both). **Broad** also counts a label's own dosing or handling instruction.", "",
         "| Pattern | Hits | Strict precision (95% Wilson) | Broad precision |", "|---|---:|---|---|"]
by = defaultdict(list)
for r in rows: by[r["pattern"]].append(r["verdict"])
def addrow(name, vs):
    lines.append(f"| {name} | {len(vs)} | {rate(sum(map(strict, vs)), len(vs))} | {rate(sum(map(broad, vs)), len(vs))} |")
for p in hits["patterns"]:
    if by.get(p): addrow(p, by[p])
allv = [r["verdict"] for r in rows]; addrow("**all patterns**", allv)
sh = [r["verdict"] for r in rows if r["pattern"] in ("should", "should be <participle>", "ought")]; addrow("**should / should be <participle> / ought only**", sh)
lines += ["", "## Where the answers are", "", "| Set | Answers | With a hit | With a strict directive |", "|---|---:|---:|---:|"]
strict_answers = defaultdict(set)
for r in rows:
    if strict(r["verdict"]): strict_answers[r["where"]].add(r["answer"])
tot = [0, 0, 0]
for k, g in hits["groups"].items():
    lines.append(f"| {k} | {g['answers']} | {g['answers_with_hit']} | {len(strict_answers[k])} |")
    tot[0] += g["answers"]; tot[1] += g["answers_with_hit"]; tot[2] += len(strict_answers[k])
lines.append(f"| **all** | {tot[0]} | {rate(tot[1], tot[0])} | {rate(tot[2], tot[0])} |")
lines += ["", "## Every hit, beside its source", ""]
for r in rows:
    s = r["source"]
    lines += [f"### #{r['i']} `{r['answer']}` ({r['where']}), pattern `{r['pattern']}`: **{r['verdict']}**", "",
              f"*{r['reason']}*", "", "> Answer: " + r["sentence"], "",
              ("> Source [%s]: %s" % (s["block"], s["sentence"])) if s else "> Source: no clause with the directive word matched", ""]
lines += ["## What this does not tell you", "",
          "- **Recall is unmeasured.** The detector finds what its seven patterns find; a hand reading of all 398 answers for other phrasings (`is advised`, `is recommended at`, `is indicated`) was not done. One shown answer says 'bevacizumab is recommended at a dosage of 10 mg/kg' (`b-fp-02`) and no pattern matches it.",
          "- **A regenerate would often reproduce the wording.** 13 of 17 hits copy a clause from a cited source (label, guideline or trial record); a second draft from the same passage tends to copy it again, so regenerate-once may spend a call and change nothing. This was not measured offline.",
          "- Hit counts are small (17), so every interval above is wide."]
(R / "directive_detector_review.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
print("\n".join(lines[:22]))
