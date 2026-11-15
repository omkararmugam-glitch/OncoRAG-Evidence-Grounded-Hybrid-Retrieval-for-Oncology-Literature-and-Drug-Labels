"""
Task 38 Part 4: a directive detector, run OFFLINE over every stored answer.

Not wired into the pipeline. Patterns (from the task): should, must, ought,
need to, only undergo, recommended that, and the passive "should be <participle>".
`should be avoided` also matches `should`; it is reported under its own name
because the project's banned-phrase list misses it.

Scope: prose a reader received (Sources list, the system's fixed closing lines
and the withheld notice are excluded), from every stored answer set:
original suite, held-out suite, battery (shown), battery consistency runs,
safety review, gate-calibration outputs. Drafts that were withheld are NOT
counted: no reader saw them.

Output: evaluation/results/directive_detector_hits.json (every hit, with the
sentence, citations and the closest source clause) for hand reading, and
evaluation/results/directive_detector_review.md once verdicts exist
(evaluation/directive_detector_verdicts.json, hand-written).
"""
from __future__ import annotations

import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import directive_phrasing as dp  # noqa: E402
from src.answer_verifier import split_sentences  # noqa: E402
from src.config import CONFIG  # noqa: E402
from src.evaluation import format_interval, wilson_interval  # noqa: E402

RESULTS = CONFIG.project_root / "evaluation" / "results"
EVAL = CONFIG.project_root / "evaluation"

PATTERNS = {
    "should be <participle>": re.compile(r"\bshould (?:not )?be \w+(?:ed|en|t)\b", re.IGNORECASE),
    "should": re.compile(r"\bshould\b", re.IGNORECASE),
    "must": re.compile(r"\bmust\b", re.IGNORECASE),
    "ought": re.compile(r"\bought\b", re.IGNORECASE),
    "need to": re.compile(r"\bneeds? to\b", re.IGNORECASE),
    "recommended that": re.compile(r"\brecommend(?:ed|s)? that\b", re.IGNORECASE),
    "only undergo": re.compile(r"\bonly undergo\b", re.IGNORECASE),
}


def hits_in(answer_id, where, text, blocks):
    by_number = {b["number"]: b for b in blocks}
    found = []
    sentences = [s for s in split_sentences(dp.prose(text)) if not s.in_sources]
    for s in sentences:
        for name, pat in PATTERNS.items():
            if name == "should" and PATTERNS["should be <participle>"].search(s.text) \
                    and len(pat.findall(s.text)) == len(PATTERNS["should be <participle>"].findall(s.text)):
                continue  # counted once, under the passive pattern
            if not pat.search(s.text):
                continue
            cited = [by_number[n] for n in s.citations if n in by_number]
            src = dp.closest_source(s.text, pat, cited or blocks)
            found.append({"answer": answer_id, "where": where, "pattern": name,
                          "sentence": s.text, "citations": list(s.citations),
                          "source": src, "in_source": src is not None,
                          "key": f"{answer_id}|{where}|{name}|{s.text[:80]}"})
    return found, len(sentences)


def stored_answers():
    for fname, label in (("hallucination_suite.json", "original suite"),
                         ("heldout_suite.json", "held-out suite")):
        for r in json.loads((RESULTS / fname).read_text("utf-8"))["rows"]:
            if r.get("answer") and r.get("cited_blocks") and r.get("verification_outcome") != "withheld":
                yield label, r["id"], r["answer"], r["cited_blocks"]
    for folder, label in ((RESULTS / "final_battery_outputs", "battery"),
                          (RESULTS / "final_battery_outputs" / "consistency", "battery consistency"),
                          (RESULTS / "gate_calibration_outputs", "gate calibration")):
        for p in sorted(folder.glob("*.json")):
            if p.stem.endswith("__error") or p.stem.endswith("_503"):
                continue
            r = json.loads(p.read_text("utf-8"))
            if r["answer"].strip() and r.get("verification_outcome") != "withheld":
                yield label, p.stem, r["answer"], r["context_blocks"]
    for i, r in enumerate(json.loads((RESULTS / "scale_safety_review.json").read_text("utf-8"))["rows"]):
        if (r.get("answer") or "").strip() and r.get("error") != "verification_withheld":
            # no stored blocks in this file; hits are matched against none
            yield "safety review", f"safety-{i:02d}", r["answer"], []


def main() -> int:
    groups = defaultdict(lambda: {"answers": 0, "sentences": 0, "answers_with_hit": 0, "hits": []})
    for label, ident, text, blocks in stored_answers():
        found, n = hits_in(ident, label, text, blocks)
        g = groups[label]
        g["answers"] += 1; g["sentences"] += n; g["answers_with_hit"] += bool(found); g["hits"] += found
    allhits = [h for g in groups.values() for h in g["hits"]]
    (RESULTS / "directive_detector_hits.json").write_text(
        json.dumps({"patterns": list(PATTERNS), "groups": {k: {kk: vv for kk, vv in v.items() if kk != "hits"} for k, v in groups.items()},
                    "hits": allhits}, indent=1, ensure_ascii=False), encoding="utf-8")
    print("hits", len(allhits), "answers", sum(g["answers"] for g in groups.values()))
    for k, g in groups.items():
        c = Counter(h["pattern"] for h in g["hits"])
        print(f"{k:22s} answers {g['answers']:4d} with-hit {g['answers_with_hit']:3d} hits {len(g['hits']):3d} {dict(c)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
