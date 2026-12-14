"""Score every arm with scripts/score_v13.py (unchanged) and write the comparison tables.

  python scripts/build_advanced_report.py     -> evaluation/results/advanced_modes/TABLES.md and summary.json
"""

from __future__ import annotations

import json
import statistics
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
sys.stdout.reconfigure(encoding="utf-8")

from run_advanced_modes import ARMS, OUT, SETS  # noqa: E402
from src.evaluation import wilson_interval  # noqa: E402

LISTED = ("b-num-06 b-num-08 b-num-10 b-rec-01 b-rec-03 b-rec-05 b-rec-08 b-mix-03 b-ord-05 b-ord-08 b-mf-02 b-mf-06",
          "b-fp-02 b-mix-06 b-mix-08")
ABSENT = ("false_premise", "near_miss")


def load(p: Path):
    return json.loads(p.read_text(encoding="utf-8"))


def pct(k: int, n: int) -> str:
    if not n:
        return "n/a"
    lo, hi = wilson_interval(k, n)
    return f"{k}/{n} ({k / n * 100:.1f}%) [{lo * 100:.1f}, {hi * 100:.1f}]"


def quantile(values: list[float], q: float) -> str:
    return f"{sorted(values)[min(len(values) - 1, int(q * len(values)))]:.1f}" if values else "n/a"


def main() -> int:
    summary: dict = {}
    lines: list[str] = []
    for name, file in SETS.items():
        questions = load(ROOT / "evaluation" / file)["questions"]
        data = {}
        for arm in ARMS:
            verdict_file = OUT / "verdicts" / f"{name}_{arm}.json"
            scores_file = OUT / "scores" / f"{name}_{arm}.json"
            scores_file.parent.mkdir(parents=True, exist_ok=True)
            subprocess.run([sys.executable, str(ROOT / "scripts/score_v13.py"), str(ROOT / "evaluation" / file), str(OUT / name / arm),
                            str(verdict_file), f"{name} / {arm}", str(scores_file), str(scores_file.with_suffix(".failures.md"))],
                           check=True, capture_output=True)
            outputs = {q["id"]: load(OUT / name / arm / f"{q['id']}.json") for q in questions if (OUT / name / arm / f"{q['id']}.json").exists()}
            data[arm] = {"scores": load(scores_file), "out": outputs, "v": {v["id"]: v for v in load(verdict_file)["verdicts"]}}

        judged = lambda arm, i: data[arm]["v"][i]["verdict"] not in ("run_incomplete", "excluded")  # noqa: E731
        common = [q for q in questions if all(judged(a, q["id"]) for a in ARMS)]
        absent = [q["id"] for q in common if q["group"] in ABSENT]
        lines += [f"## {'Held-out set (v13, 70 questions): the test' if name == 'heldout' else 'Seen battery (62 questions)'}", "",
                  f"Questions every arm answered (the fair comparison): **{len(common)}**, of which {len(absent)} verified-absent.", "",
                  "| Arm | Passed, all it answered | Passed, common questions | Won / lost vs classic | Wrongly withheld | Wrongly refused | "
                  "False premise accepted | Absent refused end to end | Absent refused before any model call | Provider failed | Model calls per question | "
                  "Latency p50 / p95 s |", "|---|---|---|---|---:|---:|---:|---|---|---:|---:|---|"]
        for arm in ARMS:
            s, v, out = data[arm]["scores"], data[arm]["v"], data[arm]["out"]
            passed = {q["id"] for q in common if v[q["id"]]["verdict"] == "pass"}
            base = {q["id"] for q in common if data["classic"]["v"][q["id"]]["verdict"] == "pass"}
            won, lost = len(passed - base), len(base - passed)
            reasons = [v[q["id"]]["reason_class"] for q in common]
            fp_bad = sum(q["group"] == "false_premise" and v[q["id"]]["verdict"] == "fail_shown" for q in common)
            e2e = sum(out[i].get("refused_by") in ("gate", "llm") or out[i].get("verification_outcome") == "withheld" for i in absent)
            before = sum(out[i].get("refused_by") == "gate" or bool((out[i].get("orchestrator") or {}).get("refused_before_model")) for i in absent)
            calls = [r.get("llm_calls", 0) for r in out.values()]
            latency = [r["latency_s"] for r in out.values()]
            row = {"passed_all": s["overall_pass"], "common": len(common), "passed_common": len(passed), "won": won, "lost": lost,
                   "wrongly_withheld": reasons.count("wrongly_withheld"), "wrongly_refused": reasons.count("wrongly_refused"),
                   "false_premise_accepted": fp_bad, "absent": len(absent), "absent_refused": e2e, "absent_refused_before_model": before,
                   "provider_failed": s["run_incomplete"], "calls_mean": round(statistics.mean(calls), 2) if calls else None,
                   "stop_checks": s["stop_condition_checks"]}
            summary.setdefault(name, {})[arm] = row
            lines.append(f"| {arm} | {pct(s['overall_pass']['k'], s['overall_pass']['n'])} | {pct(len(passed), len(common))} | {won} / {lost} | "
                         f"{row['wrongly_withheld']} | {row['wrongly_refused']} | {fp_bad} | {pct(e2e, len(absent))} | {before}/{len(absent)} | "
                         f"{row['provider_failed']} | {row['calls_mean']} | {quantile(latency, .5)} / {quantile(latency, .95)} |")
        lines += ["", "Won / lost: common questions this arm passed and classic did not, and the reverse. Better only if the 95% interval of won/(won+lost) "
                  "is wholly above 50%:", ""]
        for arm in ARMS[1:]:
            r = summary[name][arm]
            n = r["won"] + r["lost"]
            lo, hi = wilson_interval(r["won"], n) if n else (0.0, 1.0)
            r["better"] = bool(n) and lo > 0.5
            lines.append(f"- {arm}: {r['won']} of {n} discordant questions won" + (f" [{lo * 100:.0f}, {hi * 100:.0f}]%" if n else "") +
                         f": {'better' if r['better'] else 'no improvement shown'}.")
        lines += ["", "Automatic safety checks over shown answers (banned phrasing / missing notice / number not in cited chunks, ids):", ""]
        for arm in ARMS:
            c = summary[name][arm]["stop_checks"]
            numbers = [x["id"] for x in c["number_not_in_cited_chunks"]]
            lines.append(f"- {arm}: {len(c['banned_phrasing'])} {c['banned_phrasing'] or ''} / {len(c['missing_required_notice'])} "
                         f"{c['missing_required_notice'] or ''} / {len(numbers)} {numbers or ''}")
        lines.append("")
        if name == "battery":
            for title, ids in zip(("The 12 previously wrongly withheld", "The 3 that stated something false"), LISTED):
                lines += [f"### {title}", "", "| Question | " + " | ".join(ARMS) + " |", "|---|" + "---|" * len(ARMS)]
                for i in ids.split():
                    cells = []
                    for arm in ARMS:
                        x, base = data[arm]["v"][i], data["classic"]["v"][i]
                        if x["verdict"] == "run_incomplete":
                            cells.append("no answer")
                        elif arm == "classic":
                            cells.append(x["verdict"].replace("fail_", ""))
                        elif base["verdict"] == "run_incomplete":
                            cells.append(x["verdict"].replace("fail_", "") + " (classic had none)")
                        elif (x["verdict"] == "pass") != (base["verdict"] == "pass"):
                            cells.append("fixed" if x["verdict"] == "pass" else "worse")
                        else:
                            cells.append("unchanged")
                    lines.append(f"| `{i}` | " + " | ".join(cells) + " |")
                lines.append("")
    (OUT / "TABLES.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    (OUT / "summary.json").write_text(json.dumps(summary, indent=1), encoding="utf-8")
    print("\n".join(lines))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
