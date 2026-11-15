"""Task 38 Part 1: reason for every non-passing battery question, by category,
and where the 62 questions went. Read-only."""
import json
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "evaluation/results/final_battery_outputs"
ver = {v["id"]: v for v in json.loads((ROOT / "evaluation/final_battery_verdicts.json").read_text("utf-8"))["verdicts"]}
rows = {p.stem: json.loads(p.read_text("utf-8")) for p in OUT.glob("b-*.json")}

# reason taxonomy, assigned by hand from the verdict text (each id once)
REASON = {
 "b-num-01": "wrong content (retrieval missed target)", "b-num-02": "wrong content (retrieval missed target)",
 "b-num-05": "other (label of the battery: target is a syringe size)",
 "b-num-06": "wrongly withheld (verifier unit bug, since fixed)", "b-num-07": "wrongly declined by model (retrieval missed target)",
 "b-num-08": "wrongly withheld (verifier unit bug, since fixed)", "b-num-09": "wrong content (retrieval missed target)",
 "b-num-10": "wrongly withheld (verifier p-value bug, since fixed)", "b-num-11": "wrong content (retrieval missed target)",
 "b-num-12": "wrongly declined by model (retrieval missed target)",
 "b-fp-02": "wrong content (premise accepted)",
 "b-rec-01": "wrongly withheld (verifier, neutral draft)", "b-rec-03": "wrongly withheld (verifier, neutral draft)",
 "b-rec-05": "defensible withholding (small-cell survival figures offered for a non-small-cell question; scope check right)", "b-rec-08": "wrongly withheld (verifier unit bug, since fixed)",
 "b-mix-02": "wrong content (retrieval missed target)", "b-mix-03": "wrongly withheld (verifier, correct draft)",
 "b-mix-05": "withheld, partly right (draft had malformed NCT id)",
 "b-mix-06": "wrong content (false denial)", "b-mix-08": "wrong content (false denial)",
 "b-mf-02": "defensible withholding (padded with other cancers and a urothelial trial presented as prior-trastuzumab evidence)", "b-mf-03": "wrong content (incomplete, silent gap)",
 "b-mf-06": "wrongly withheld (verifier)", "b-ord-05": "wrongly withheld (label typo '1 hourbefore')",
 "b-ord-07": "wrong content (retrieval missed target)", "b-ord-08": "wrongly withheld (verifier; draft lacked figure too)",
}
fails = [i for i, v in ver.items() if v["verdict"] != "pass"]
assert set(fails) == set(REASON), set(fails) ^ set(REASON)

def kind(r):
    if r.get("refusal_path") in ("gate", "model"):
        return "refused/declined (" + r["refusal_path"] + ")"
    if r.get("verification_outcome") == "withheld" or r.get("error") == "verification_withheld":
        return "withheld by verifier"
    return "shown"

print("== where the 62 went ==")
c = Counter(kind(r) for r in rows.values()); print(dict(c), sum(c.values()))
print("== by category x kind x pass ==")
t = defaultdict(Counter)
for i, r in rows.items():
    t[r["group"]][kind(r) + (" / PASS" if ver[i]["verdict"] == "pass" else " / FAIL")] += 1
for g, cc in t.items(): print(g, dict(cc))
print("== 26 failures ==")
for i in sorted(fails):
    r = rows[i]
    d = r.get("disclaimers") or {}
    print(i, r["group"], ver[i]["verdict"], kind(r), "| verif:", r.get("verification_outcome"), "| reason:", REASON[i])
print("== reason families by category ==")
fam = defaultdict(Counter)
for i in fails:
    fam[rows[i]["group"]][REASON[i].split(" (")[0]] += 1
for g, cc in fam.items(): print(g, dict(cc))
print("overall", Counter(REASON[i].split(" (")[0] for i in fails))
print("disclaimer missing/dup among all 62:", sum(1 for r in rows.values() if (r.get("disclaimers") or {}).get("missing")))
print(list((rows["b-rec-01"].get("disclaimers") or {}).keys()))

(ROOT / "evaluation/results/final_battery_failure_breakdown.json").write_text(json.dumps({
    "where_62_went": dict(c),
    "by_category": {g: dict(cc) for g, cc in t.items()},
    "reason_families_by_category": {g: dict(cc) for g, cc in fam.items()},
    "reason_families_overall": dict(Counter(REASON[i].split(" (")[0] for i in fails)),
    "reasons": {i: REASON[i] for i in sorted(fails)},
    "disclaimer_defects_in_62": sum(1 for r in rows.values() if (r.get("disclaimers") or {}).get("missing")),
    "disclaimer_not_exactly_once_in_62": sum(1 for r in rows.values() if r["refusal_path"] != "gate" and any(v != 1 for v in (r.get("disclaimers") or {}).get("occurrences", {}).values())),
    "quota_or_incomplete_runs": 0,
    "provider_errors_retried": 1,
}, indent=1, ensure_ascii=False), encoding="utf-8")
