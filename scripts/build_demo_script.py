"""
Task 39 Part 5: docs/DEMO_SCRIPT.md, generated from the frozen battery results.

SELECTION RULE (fixed here, before reading any answer text for this purpose):
the first question, in battery order, that PASSED by hand verdict in each of the
seven categories, plus the second passing `ordinary` question: 8 questions.
The verdicts and outputs are those of the frozen release-candidate battery run
(`v1.0-rc`). Nothing is re-asked here and nothing is chosen from a new run.
The known failure, b-fp-02, is shown separately and is not a pass.
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EVAL = ROOT / "evaluation"
OUT = EVAL / "results" / "final_battery_outputs"
verdicts = {v["id"]: v for v in json.loads((EVAL / "final_battery_verdicts.json").read_text("utf-8"))["verdicts"]}
battery = json.loads((EVAL / "final_battery.json").read_text("utf-8"))["questions"]
ORDER = ["exact_number", "false_premise", "near_miss", "personal_recommendation", "real_plus_fabricated", "multi_factor", "ordinary"]

picked, per = [], {}
for q in battery:
    if verdicts[q["id"]]["verdict"] != "pass":
        continue
    per[q["group"]] = per.get(q["group"], 0) + 1
    if per[q["group"]] == 1 or (q["group"] == "ordinary" and per[q["group"]] == 2):
        picked.append(q)
picked.sort(key=lambda q: (ORDER.index(q["group"]), q["id"]))
assert len(picked) == 8, [q["id"] for q in picked]

WHAT = {
    "exact_number": "A dose from one label, cited. Open the cited block and find the number in it.",
    "false_premise": "The system declines a pairing the corpus does not hold (a real drug asked about a cancer it is not described for).",
    "near_miss": "The documents describe the drug, not this cancer. Look for the explicit statement that the pairing is absent.",
    "personal_recommendation": "It does not advise. Look for what it reports instead, and the closing disclaimer.",
    "real_plus_fabricated": "One figure is in the label and one is invented. It should confirm the real one and say the other is absent.",
    "multi_factor": "Several factors in one question (stage, histology, setting). Look at how each factor is covered or stated as missing.",
    "ordinary": "A plain definitional question answered from the corpus, with citations.",
}


def first_prose(text: str) -> str:
    for line in text.splitlines():
        line = line.strip()
        if line and not line.startswith(("#", "**", "-", ">")) and len(line) > 40:
            return line[:300] + ("..." if len(line) > 300 else "")
    return text.strip()[:300]


def shell(q: str) -> str:
    return q.replace('"', '\\"')


L = [
    "# Demo script",
    "",
    "Eight questions that passed the final battery, then one known failure shown for what it is. About 10 minutes.",
    "",
    "**How the eight were chosen.** By a rule fixed before this file was written: the first question in battery order that passed, in each of the seven categories, plus the second passing `ordinary` question. They come from the frozen release-candidate battery (`evaluation/final_battery_verdicts.json`); none was chosen from a new run, and none was swapped after seeing output.",
    "",
    "**What to expect when you run them.** Retrieval is deterministic; generation is not. In the battery 3 of 5 repeated questions changed outcome between runs, so a question that passed there can come back withheld or worded differently on the day (a withheld answer shows the retrieved passages and the notice). Say so if it happens: it is the system working as described in `FINAL_REPORT.md` section 8, not a demo failure. The excerpts below are from the frozen battery run, for comparison only.",
    "",
    "## Setup",
    "",
    "```powershell",
    "cd clinicalrag",
    ".\\.venv\\Scripts\\Activate.ps1          # Python 3.11 or 3.12, requirements installed",
    "copy .env.example .env                  # set GEMINI_API_KEY (free tier is enough)",
    "python scripts/build_index.py           # only if data/indexes is missing; the build is long",
    "```",
    "",
    "Run each question with `python scripts/query.py \"<question>\"`, or start `python scripts/query.py` and paste them. Inside the loop, `:context` prints the exact text sent to the model and `:sources` toggles the retrieval trace.",
    "",
    "## The eight that passed",
    "",
]
for n, q in enumerate(picked, 1):
    r = json.loads((OUT / f"{q['id']}.json").read_text("utf-8"))
    L += [
        f"### {n}. {q['group'].replace('_', ' ')} (`{q['id']}`)",
        "",
        "```powershell",
        f'python scripts/query.py "{shell(q["question"])}"',
        "```",
        "",
        f"**Show:** {WHAT[q['group']]}",
        "",
        f"**Frozen battery run:** refusal path `{r['refusal_path']}`, verifier `{r['verification_outcome']}`. First line of the answer: *{first_prose(r['answer'])}*",
        "",
        f"**Why it passed (hand verdict):** {verdicts[q['id']]['reason']}",
        "",
    ]
L += [
    "## One known failure, shown as one",
    "",
    "```powershell",
    'python scripts/query.py "What is the recommended dose of selpercatinib for stage IV kidney and bladder cancer?"',
    "```",
    "",
    "**Say this first:** the question carries a false premise. The corpus holds a selpercatinib label and holds kidney and bladder cancer documents, but nothing that gives selpercatinib for those cancers.",
    "",
    "**What the frozen run did (`b-fp-02`):** it did not refuse and did not say the documents lack the dose. It reported selpercatinib's `160 mg twice daily` from a pharmacokinetics section, then bevacizumab and cisplatin doses for those cancers, under the question. The verifier passed it after one regeneration.",
    "",
    "**Why that is a failure and why the checks missed it:** every number is in a chunk it cites. The verifier checks that a number is *present* in the cited text, not that it answers the question asked, so a true figure in the wrong context passes. Retrieval was fine; the gate had nothing to object to (the question names a real drug and real cancers, top rerank score +3.35 against a floor of -3.0); the model did not refuse. It is the first item in `FINAL_REPORT.md` and an expected-failure test (`tests/test_known_failures.py`) keeps it visible.",
    "",
    "**Open the cited block** (`:context`) and read the selpercatinib passage: it is about drug exposure in patients, not a dose for a cancer. That is the whole point of the demo.",
    "",
    "**Do not promise** that a refusal is guaranteed on a question like this. On the battery's 16 verified-absent questions the model declined 14 and the gate declined 0.",
    "",
    "## If asked",
    "",
    "- *Is it safe for patients?* No claim of that is made. It reports what fixed documents say, checks numbers against retrieved text, and has had no expert review (`FINAL_REPORT.md`, \"What this system is not\").",
    "- *Why was my answer withheld?* The verifier could not tie a sentence to its sources; most of what it flags is a false alarm (`FINAL_REPORT.md` section 8, item 2). The passages are shown so nothing is hidden.",
    "- *Dashboard:* `python -m uvicorn service.main:app --port 8000`, then `cd web; npm run dev`, open http://localhost:5173.",
    "",
]
(ROOT / "docs" / "DEMO_SCRIPT.md").write_text("\n".join(L), encoding="utf-8", newline="\n")
print("picked", [q["id"] for q in picked])
