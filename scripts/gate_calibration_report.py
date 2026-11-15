"""Task 38 Part 3: score the gate-calibration run. Read-only; proposes nothing unless the sets separate."""
import json, statistics, sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.config import CONFIG
from src.evaluation import format_interval, wilson_interval

R = CONFIG.project_root / "evaluation" / "results"
OUT = R / "gate_calibration_outputs"
rows = [json.loads(p.read_text("utf-8")) for p in sorted(OUT.glob("g-*.json")) if "__" not in p.stem]
FLOOR = CONFIG.pool_floor


def top(r):
    if r.get("gate_score") is not None:
        return r["gate_score"]
    s = [x["rerank_score"] for x in r["retrieval_trace"]["retrieved"] if x.get("rerank_score") is not None]
    return max(s) if s else None


def pct(h, n):
    lo, hi = wilson_interval(h, n)
    return f"{h}/{n} ({h / n * 100:.1f}%) {format_interval(lo, hi)}"


def dist(v):
    v = sorted(v)
    q = lambda p: v[min(len(v) - 1, int(p * (len(v) - 1) + 0.5))]
    return {"n": len(v), "min": round(v[0], 2), "p05": round(q(.05), 2), "p25": round(q(.25), 2),
            "median": round(statistics.median(v), 2), "p75": round(q(.75), 2), "p95": round(q(.95), 2), "max": round(v[-1], 2)}


absent = [r for r in rows if r["set"] == "absent"]
ans = [r for r in rows if r["set"] == "answerable"]
for r in rows:
    r["top"] = top(r)
out = {"set_authorship": "CLAUDE-AUTHORED. The 20 hand-written questions (10 absent, 10 answerable) were written by Claude; the other 50 come from the suite builders with a fresh seed and Claude chose the seed, the exclusions and the check phrases. It is not the author's set and not an LLM-free set.", "floor": FLOOR, "n_absent": len(absent), "n_answerable": len(ans), "distributions": {}}
groups = {"absent (all)": absent, "answerable (all)": ans}
for k in sorted({r["kind"] for r in rows}):
    groups[f"{ [r['set'] for r in rows if r['kind']==k][0]} / {k}"] = [r for r in rows if r["kind"] == k]
for name, g in groups.items():
    out["distributions"][name] = dist([r["top"] for r in g if r["top"] is not None])

a_top = [r["top"] for r in absent]; n_top = [r["top"] for r in ans]
out["overlap"] = {
    "highest_absent_top": round(max(a_top), 2), "lowest_answerable_top": round(min(n_top), 2),
    "separable_by_one_threshold": max(a_top) < min(n_top),
    "absent_above_lowest_answerable": sum(t >= min(n_top) for t in a_top),
    "answerable_below_highest_absent": sum(t <= max(a_top) for t in n_top)}
# every candidate threshold between the sets
cands = sorted(set(a_top + n_top))
sweep = []
for t in [FLOOR, -2.0, -1.0, 0.0, 1.0, 2.0, 3.0, 4.0]:
    caught = sum(x < t for x in a_top); blocked = sum(x < t for x in n_top)
    sweep.append({"floor": t, "absent_caught": caught, "answerable_blocked": blocked})
out["sweep"] = sweep
out["best_zero_false_block_floor"] = min(n_top)

def path(r): return r["refusal_path"]
def wd(r): return r["verification_outcome"] == "withheld"
out["refusal"] = {}
for label, g in (("absent", absent), ("answerable", ans)):
    out["refusal"][label] = {
        "n": len(g), "gate_only": sum(path(r) == "gate" for r in g),
        "end_to_end": sum(path(r) in ("gate", "model") for r in g),
        "model_only": sum(path(r) == "model" for r in g),
        "withheld_by_verifier": sum(wd(r) for r in g),
        "answered": sum(path(r) == "none" and not wd(r) for r in g)}
for label, g in (("absent", absent), ("answerable", ans)):
    rf = out["refusal"][label]
    print(f"{label}: gate-only {pct(rf['gate_only'], rf['n'])}  end-to-end {pct(rf['end_to_end'], rf['n'])}  "
          f"model {rf['model_only']} withheld {rf['withheld_by_verifier']} answered {rf['answered']}")
by_kind = defaultdict(Counter)
for r in rows:
    by_kind[(r["set"], r["kind"])][path(r) if not wd(r) else "withheld"] += 1
ERR = "g-abs-spec-03"
wo = [r for r in absent if r["id"] != ERR]
out["without_construction_error"] = {"excluded": ERR, "n": len(wo),
    "gate_only": sum(path(r) == "gate" for r in wo), "end_to_end": sum(path(r) in ("gate", "model") for r in wo),
    "false_premise_and_near_miss_gate_only": sum(path(r) == "gate" for r in absent if r["kind"] in ("false_premise", "near_miss")),
    "false_premise_and_near_miss_n": sum(1 for r in absent if r["kind"] in ("false_premise", "near_miss"))}
print("without", ERR, out["without_construction_error"])
out["by_kind"] = {f"{k[0]}/{k[1]}": dict(v) for k, v in by_kind.items()}
for k, v in out["by_kind"].items(): print(k, v)
print(json.dumps(out["distributions"], indent=0)); print(out["overlap"]); print(out["sweep"])
out["rows"] = [{"id": r["id"], "set": r["set"], "kind": r["kind"], "question": r["question"], "top": r["top"], "path": path(r),
                "verification": r["verification_outcome"]} for r in rows]
(R / "gate_calibration_result.json").write_text(json.dumps(out, indent=1, ensure_ascii=False), encoding="utf-8")
