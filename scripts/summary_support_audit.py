"""
Summary support audit (Part 5.5): for EVERY stored Medium and Large summary,
table each sentence, the passage it cites, and the substring of that passage
that supports it - or "not found".

  python scripts/summary_support_audit.py [explain_expansions.json]

"Supports" is deliberately strict and mechanical, so it can be re-run:
  * the sentence's own citations ([n]) name the passages to look in;
  * inside a cited passage, the passage sentence with the highest content-word
    overlap is the candidate;
  * the claim is FOUND only if that overlap is at least 0.6 AND every number,
    drug, gene symbol and stage in the summary sentence appears in the candidate
    sentence (not merely somewhere in the passage).
A sentence that cites nothing, or cites a passage that is not in the list, is
"not found" for that reason. The rate reported is the share of sentences whose
cited passage does not contain the claim; whether the existing verifier passed
the summary is shown next to it. A rate above 5% turns the summary toggle off by
default (it is opt-in already; the report records the decision).
"""

from __future__ import annotations

import json
import re
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.answer_verifier import content_words, drugs_in, quantities, stages_in, symbols  # noqa: E402
from src.config import CONFIG  # noqa: E402

RESULTS = Path(CONFIG.project_root) / "evaluation" / "results"
THRESHOLD = 0.6
SENT = re.compile(r"(?<=[.!?])(?<!\bvs\.)\s+(?=[A-Z0-9\[])")
CITE = re.compile(r"\[(\d+)\]")


def entities(text: str) -> set[str]:
    return {t.lower().replace(" ", "") for t in quantities(text)} | {d.lower() for d in drugs_in(text)} \
        | {s for s in symbols(text)} | {s.lower() for s in stages_in(text)}


def split_sentences(text: str) -> list[str]:
    return [s.strip() for s in SENT.split(re.sub(r"\s+", " ", text)) if s.strip()]


def audit_sentence(sentence: str, passages: dict[int, str]) -> dict:
    cited = [int(n) for n in CITE.findall(sentence)]
    bare = CITE.sub("", sentence).strip()
    if not cited:
        return {"sentence": sentence, "cited": [], "found": False, "why": "cites no passage", "substring": None}
    unknown = [n for n in cited if n not in passages]
    best, best_score, best_n = None, 0.0, None
    words = content_words(bare)
    for n in cited:
        for psent in re.split(r"(?<=[.!?])\s+|\n+", passages.get(n, "")):
            if not psent.strip():
                continue
            overlap = len(words & content_words(psent)) / (len(words) or 1)
            if overlap > best_score:
                best, best_score, best_n = psent.strip(), overlap, n
    need = entities(bare)
    have = entities(best or "")
    missing = sorted(need - have)
    found = bool(best) and best_score >= THRESHOLD and not missing
    why = "" if found else (f"cited passage not in the list: {unknown}" if unknown and not best else
                            f"best overlap {best_score:.2f}" + (f"; not in that sentence: {missing}" if missing else ""))
    return {"sentence": sentence, "cited": cited, "found": found, "why": why, "overlap": round(best_score, 2),
            "substring": best, "passage": best_n}


def main() -> int:
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else RESULTS / "explain_expansions.json"
    records = [r for r in json.loads(path.read_text(encoding="utf-8")) if r.get("summary")]
    rows = []
    for rec in records:
        passages = {p["number"]: p["text"] for p in rec["passages"]}
        for s in split_sentences(rec["summary"]):
            row = audit_sentence(s, passages)
            row.update({"id": rec["id"], "depth": rec["depth"], "verifier": rec["verifier"]})
            rows.append(row)
    n = len(rows)
    not_found = [r for r in rows if not r["found"]]
    by_depth = {d: (sum(1 for r in rows if r["depth"] == d and not r["found"]), sum(1 for r in rows if r["depth"] == d))
                for d in ("medium", "large")}
    rate = len(not_found) / n if n else 0.0
    passed_by_verifier = sum(1 for r in not_found if r["verifier"] in ("passed", "regenerated"))
    out = {"summaries": len(records), "sentences": n, "not_found": len(not_found), "rate": rate,
           "not_found_but_verifier_passed": passed_by_verifier, "by_depth": by_depth,
           "decision": ("summary toggle stays OFF by default; rate above 5%" if rate > 0.05
                        else "rate at or below 5%; toggle stays opt-in (off by default)")}
    tag = path.stem.replace("explain_expansions", "")
    (RESULTS / f"summary_support_audit{tag}.json").write_text(json.dumps({**out, "rows": rows}, indent=1), encoding="utf-8")
    L = ["# Summary support audit", "",
         f"{len(records)} stored summaries (Medium and Large), {n} sentences. A sentence is **found** when a passage it "
         f"cites contains it: content-word overlap at least {THRESHOLD} with one sentence of that passage, and every number, "
         "drug, gene symbol and stage in it present in that same sentence.", "",
         f"- Sentences whose cited passage does not contain the claim: **{len(not_found)} of {n}** ({100 * rate:.1f}%)",
         f"- Medium: {by_depth['medium'][0]} of {by_depth['medium'][1]}; Large: {by_depth['large'][0]} of {by_depth['large'][1]}",
         f"- Of those, summaries the verifier passed or accepted after one regeneration: {passed_by_verifier}",
         f"- Decision: {out['decision']}", "",
         "This check is a floor, not a verdict: a paraphrase can be correct and score below the threshold, which is why "
         "every `not found` row below should be read.", "",
         "## Every sentence", "", "| Summary | Depth | Verifier | Sentence | Cited | Supporting substring | Found |",
         "|---|---|---|---|---|---|---|"]
    esc = lambda s: (s or "").replace("|", "\\|").replace("\n", " ")  # noqa: E731
    for r in rows:
        L.append(f"| {r['id']} | {r['depth']} | {r['verifier']} | {esc(r['sentence'])[:170]} | "
                 f"{','.join(map(str, r['cited'])) or 'none'} | {esc(r['substring'])[:150] if r['found'] else 'not found: ' + esc(r['why'])} | "
                 f"{'yes' if r['found'] else 'NO'} |")
    (RESULTS / f"summary_support_audit{tag}.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    print(json.dumps(out, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
