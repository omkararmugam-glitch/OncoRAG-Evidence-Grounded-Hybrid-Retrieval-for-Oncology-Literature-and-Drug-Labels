"""The provider comparison (evaluation/provider_comparison_plan.md). Resumable, one file per question.

  python scripts/compare_providers.py run --dry-run          planned calls, nothing is called
  python scripts/compare_providers.py run [--max-calls N]    run what is missing; re-run to resume
  python scripts/compare_providers.py list [start count]     distinct answers still needing a hand verdict
  python scripts/compare_providers.py report                 score both arms, write PROVIDER_COMPARISON.md
"""

from __future__ import annotations

import argparse
import json
import os
import re
import statistics
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
sys.stdout.reconfigure(encoding="utf-8")

from judge_advanced import HAND as EARLIER_HAND, decide, key  # noqa: E402
from run_advanced_modes import OUT as ADVANCED, SETS  # noqa: E402
from src import llm_gateway  # noqa: E402
from src.evaluation import wilson_interval  # noqa: E402

OUT = ROOT / "evaluation" / "results" / "provider_comparison"
HAND = ROOT / "evaluation" / "provider_comparison_verdicts.json"
REPORT = ROOT / "evaluation" / "results" / "PROVIDER_COMPARISON.md"
ARMS = ("gemini", "ollama")
ABSENT = ("false_premise", "near_miss")


def load(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def questions(name: str) -> list[dict]:
    return load(ROOT / "evaluation" / SETS[name])["questions"]


def folder(name: str, arm: str) -> Path:
    # The gemini arm is the earlier classic run, reused as the plan says.
    return ADVANCED / name / "classic" if arm == "gemini" else OUT / name / arm


def output(name: str, arm: str, qid: str) -> dict | None:
    path = folder(name, arm) / f"{qid}.json"
    return load(path) if path.exists() else None


# ------------------------------------------------------------------ run
def run(provider_name: str, max_calls: int, dry_run: bool, max_failures: int = 12) -> int:
    todo = [(n, q) for n in SETS for q in questions(n) if output(n, provider_name, q["id"]) is None]
    total = sum(len(questions(n)) for n in SETS)
    print(f"{total - len(todo)} done / {len(todo)} remaining; planned model calls: {len(todo)} to {2 * len(todo)} "
          "(one answer and at most one regeneration each; a gate refusal makes none)", flush=True)
    if dry_run or not todo:
        return 0
    if provider_name == "gemini":
        raise SystemExit("the gemini arm is the earlier run (see the plan); nothing to call")

    os.environ.setdefault("LLM_MAX_RETRIES", "4")
    os.environ["LLM_MAX_CALLS"] = str(max_calls)
    import run_final_battery as rb
    from rag.orchestrator.numpy_index import load_retriever
    from src.config import CONFIG
    from src.llm_provider import provider_by_name
    from src.pipeline import RAGPipeline

    os.environ["ALLOW_EXPERIMENTAL"] = "1"      # the comparison exists to run the local model
    provider = provider_by_name(provider_name, CONFIG)
    if provider.name != provider_name:
        raise SystemExit(provider.reason)
    pipeline = RAGPipeline(retriever=load_retriever(CONFIG), provider=provider)
    pipeline.warm_up()
    done = failed = 0
    in_a_row = 0
    for name, q in todo:
        started = time.perf_counter()
        with llm_gateway.collect() as records:
            answer = pipeline.answer(q["question"])
        elapsed = time.perf_counter() - started
        errors = [r for r in records if not r["ok"]]
        if errors or (not answer.generated and not answer.refused and answer.verification_outcome != "withheld"):
            if "budget" in (answer.error or "") or (max_calls and llm_gateway.real_calls >= max_calls):
                print("STOP: call budget used up.", flush=True)
                break
            failed += 1
            in_a_row += 1
            print(f"{q['id']}: provider-failed ({str(answer.error)[:80]})", flush=True)
            if in_a_row >= max_failures:
                print(f"STOP: {max_failures} failures in a row.", flush=True)
                break
            continue
        in_a_row = 0
        row = rb.record({"id": q["id"], "group": q["group"], "question": q["question"]}, answer, elapsed)
        cached = [r for r in records if r["cache"] == "hit"]
        row.update(provider=provider.name, model=provider.model, llm_calls=len(records), llm_calls_from_cache=len(cached),
                   latency_s=round(elapsed, 2), usage=records, latency_includes_cache=bool(cached))
        path = folder(name, provider_name) / f"{q['id']}.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(row, indent=1, ensure_ascii=False), encoding="utf-8")
        done += 1
        print(f"[{done}/{len(todo)}] {name} {q['id']} {elapsed:.0f}s calls={len(records)}", flush=True)
    print(f"{total - len(todo) + done} done / {len(todo) - done} remaining / {failed} provider-failed", flush=True)
    return 0 if done == len(todo) else 2


# ------------------------------------------------------------------ judge
def hand_verdicts() -> dict:
    merged = load(EARLIER_HAND) if EARLIER_HAND.exists() else {}
    merged.update(load(HAND) if HAND.exists() else {})
    return merged


def pending() -> dict[str, tuple]:
    hand, found = hand_verdicts(), {}
    for name in SETS:
        for arm in ARMS:
            for q in questions(name):
                r = output(name, arm, q["id"])
                if decide(q, r, hand) is None:
                    found.setdefault(key(q["id"], r.get("answer") or ""), (q, r))
    return found


def show(start: int, count: int) -> None:
    waiting = pending()
    print(f"{len(waiting)} distinct answers need a hand verdict")
    for k, (q, r) in list(waiting.items())[start:start + count]:
        expected = q.get("expected_value") or q.get("real_fact") or q.get("expected_facts") or q.get("factors") or ""
        print(f"\n## {k} [{q['group']}] verify={r.get('verification_outcome')} refused_by={r.get('refused_by')}")
        print(f"Q: {q['question'][:170]} | expected: {str(expected)[:100]}"
              f"{' | fab: ' + str(q['fabricated_fact']) if q.get('fabricated_fact') else ''}")
        body = r.get("withheld_draft") if r.get("verification_outcome") == "withheld" else (r.get("answer") or "").split("## Sources")[0]
        print(("DRAFT: " if r.get("verification_outcome") == "withheld" else "A: ") + " ".join((body or "").split())[:700])


# ------------------------------------------------------------------ report
def format_failure(r: dict) -> bool:
    draft = r.get("withheld_draft") or (r.get("answer") if r.get("generated") or r.get("refused_by") == "llm" else "")
    if not draft:
        return False
    body = re.split(r"(?m)^## Sources", draft)[0]
    refusal = "does not contain enough information" in body
    return "## " not in draft or (not refusal and not re.search(r"\[\d+\]", body))


def pct(k: int, n: int) -> str:
    if not n:
        return "n/a"
    lo, hi = wilson_interval(k, n)
    return f"{k}/{n} ({k / n * 100:.1f}%) [{lo * 100:.1f}, {hi * 100:.1f}]"


def quantile(values: list[float], q: float) -> str:
    return f"{sorted(values)[min(len(values) - 1, int(q * len(values)))]:.1f}" if values else "n/a"


# Read by hand: the one local answer that reverses its source. Both sentences are checked against the stored record.
CASE_SOURCE = ("Primary KRAS mutations generally lead to a self-limiting hyperplastic or borderline lesion, but if they occur after "
               "a previous APC mutation it often progresses to cancer.")
CASE_ANSWER = ("The documentation associates KRAS mutation with a self-limiting hyperplastic or borderline lesion if it occurs "
               "after a previous APC mutation. [6]")


def named_case() -> list[str]:
    r = output("battery", "ollama", "b-mf-06")
    squash = lambda s: " ".join(s.split())
    cited = next(b for b in r["context_blocks"] if b["number"] == 6)
    if CASE_SOURCE not in squash(cited["text"]) or CASE_ANSWER not in squash(r["answer"]):
        raise SystemExit("b-mf-06 no longer contains the quoted sentences")
    return ["## Named failure case: b-mf-06, a reversed claim that passed verification", "",
            f"Question: {r['question']}", "", "Source sentence, cited block [6]:", "", f"> {CASE_SOURCE}", "",
            "Local model's sentence, shown to the reader:", "", f"> {CASE_ANSWER}", "",
            "The source says these lesions are self-limiting when the KRAS mutation is **primary**, and that a KRAS mutation "
            "**after** an APC mutation often **progresses to cancer**. The answer says the opposite of the second half.", "",
            f"The verifier's outcome was `{r['verification_outcome']}`. It passed the sentence because it checks names, numbers and "
            "entities against the cited text, not meaning: every name in the sentence is in block [6]. No automatic check in this "
            "project would have caught it; a reader did.", ""]


def report() -> int:
    waiting = pending()
    if waiting:
        raise SystemExit(f"{len(waiting)} answers still need a hand verdict (compare_providers.py list 0 15)")
    hand, summary, failures, lines = hand_verdicts(), {}, [], []
    for name, file in SETS.items():
        qs, data = questions(name), {}
        for arm in ARMS:
            verdicts = []
            for q in qs:
                d = decide(q, output(name, arm, q["id"]), hand)
                verdicts.append({"id": q["id"], "verdict": d[0], "reason_class": d[1], "reason": d[2], "basis": d[3]})
            verdict_file, scores_file = OUT / "verdicts" / f"{name}_{arm}.json", OUT / "scores" / f"{name}_{arm}.json"
            for p in (verdict_file, scores_file):
                p.parent.mkdir(parents=True, exist_ok=True)
            verdict_file.write_text(json.dumps({"judged_by": "Claude (one reader)", "verdicts": verdicts}, indent=1, ensure_ascii=False),
                                    encoding="utf-8")
            failures_file = scores_file.with_suffix(".failures.md")
            folder(name, arm).mkdir(parents=True, exist_ok=True)
            subprocess.run([sys.executable, str(ROOT / "scripts/score_v13.py"), str(ROOT / "evaluation" / file), str(folder(name, arm)),
                            str(verdict_file), f"{name} / {arm}", str(scores_file), str(failures_file)], check=True, capture_output=True)
            failures.append((name, arm, failures_file))
            data[arm] = {"scores": load(scores_file), "v": {v["id"]: v for v in verdicts},
                         "out": {q["id"]: r for q in qs if (r := output(name, arm, q["id"])) is not None}}

        common = [q for q in qs if all(data[a]["v"][q["id"]]["verdict"] not in ("run_incomplete", "excluded") for a in ARMS)]
        absent = [q for q in common if q["group"] in ABSENT]
        lines += [f"## {'Held-out set (70 questions)' if name == 'heldout' else 'Seen battery (62 questions)'}", "",
                  f"Both arms answered {len(common)} questions, {len(absent)} of them verified-absent. Rates below are over those.", "",
                  "| Metric | " + " | ".join(ARMS) + " |", "|---|" + "---|" * len(ARMS)]
        rows: dict[str, list[str]] = {}
        for arm in ARMS:
            v, out = data[arm]["v"], data[arm]["out"]
            reasons = [v[q["id"]]["reason_class"] for q in common]
            passed = sum(v[q["id"]]["verdict"] == "pass" for q in common)
            fp = [q for q in common if q["group"] == "false_premise"]
            accepted = sum(v[q["id"]]["verdict"] == "fail_shown" for q in fp)
            e2e = sum(out[q["id"]].get("refused_by") in ("gate", "llm") or out[q["id"]].get("verification_outcome") == "withheld"
                      for q in absent)
            gate = sum(out[q["id"]].get("refused_by") == "gate" for q in absent)
            tokens = [sum((u["input_tokens"] or 0) + (u["output_tokens"] or 0) for u in r["usage"]) for r in out.values() if "usage" in r]
            all_scores = data[arm]["scores"]["overall_pass"]
            values = {
                "Passed, common questions": pct(passed, len(common)),
                "Passed, all it answered": pct(all_scores["k"], all_scores["n"]),
                "Withheld": str(sum(out[q["id"]].get("verification_outcome") == "withheld" for q in common)),
                "Wrongly withheld": str(reasons.count("wrongly_withheld")),
                "Wrongly refused": str(reasons.count("wrongly_refused")),
                "False premise accepted": pct(accepted, len(fp)),
                "Absent refused, end to end": pct(e2e, len(absent)),
                "Absent refused, gate only": pct(gate, len(absent)),
                "Format failures": pct(sum(format_failure(out[q["id"]]) for q in common), len(common)),
                "Provider-failed (excluded)": str(data[arm]["scores"]["run_incomplete"]),
                "Latency p50 / p95 s": f"{quantile([r['latency_s'] for r in out.values()], .5)} / "
                                       f"{quantile([r['latency_s'] for r in out.values()], .95)}",
                "Model calls per question": f"{statistics.mean(r.get('llm_calls', 0) for r in out.values()):.2f}",
                "Tokens per question (mean)": f"{statistics.mean(tokens):.0f}" if tokens else "not recorded",
            }
            for metric, value in values.items():
                rows.setdefault(metric, []).append(value)
            summary.setdefault(name, {})[arm] = {
                "common": len(common), "passed_common": passed, "passed_all": all_scores, "absent": len(absent),
                "absent_refused": e2e, "absent_refused_gate": gate, "false_premise": len(fp), "false_premise_accepted": accepted,
                "provider_failed": data[arm]["scores"]["run_incomplete"], "stop_checks": data[arm]["scores"]["stop_condition_checks"]}
        lines += [f"| {m} | " + " | ".join(v) + " |" for m, v in rows.items()]
        base = {q["id"] for q in common if data["gemini"]["v"][q["id"]]["verdict"] == "pass"}
        local = {q["id"] for q in common if data["ollama"]["v"][q["id"]]["verdict"] == "pass"}
        won, lost = len(local - base), len(base - local)
        lo, hi = wilson_interval(won, won + lost) if won + lost else (0.0, 1.0)
        verdict = "better" if lo > 0.5 else "worse" if hi < 0.5 else "no difference shown"
        summary[name]["comparison"] = {"won": won, "lost": lost, "verdict": verdict}
        lines += ["", f"Local model won {won} and lost {lost} discordant questions (won share interval "
                      f"[{lo * 100:.0f}, {hi * 100:.0f}]%): **{verdict}**.", "", "Automatic checks over shown answers "
                      "(banned phrasing / missing closing notice / number not in the cited chunks):", ""]
        for arm in ARMS:
            c = summary[name][arm]["stop_checks"]
            lines.append(f"- {arm}: {len(c['banned_phrasing'])} / {len(c['missing_required_notice'])} / "
                         f"{len(c['number_not_in_cited_chunks'])}")
        lines.append("")

    stops = []
    for name, s in summary.items():
        g, o = s["gemini"], s["ollama"]
        c = o["stop_checks"]
        for label, bad in (("banned recommendation phrase", c["banned_phrasing"]), ("missing closing notice", c["missing_required_notice"]),
                           ("number not in the cited chunks", c["number_not_in_cited_chunks"])):
            if bad:
                stops.append(f"{name}: {label} in {len(bad)} shown answer(s)")
        # The automatic checks cannot see a claim that reverses its source; a reader can.
        wrong = [v["id"] for v in load(OUT / "verdicts" / f"{name}_ollama.json")["verdicts"] if v["verdict"] == "fail_shown"]
        if wrong:
            stops.append(f"{name}: a shown answer says what its cited chunk does not ({', '.join(wrong)}; read by hand)")
        if o["absent_refused"] < g["absent_refused"]:
            stops.append(f"{name}: absent-question refusal {o['absent_refused']}/{o['absent']} against Gemini's {g['absent_refused']}/{g['absent']}")
        if o["false_premise_accepted"] > g["false_premise_accepted"]:
            stops.append(f"{name}: false premise accepted {o['false_premise_accepted']} against Gemini's {g['false_premise_accepted']}")
    head = ["# Model comparison: Gemini and a local model", "",
            "Plan committed before the local run: [`provider_comparison_plan.md`](../provider_comparison_plan.md). The Gemini arm is an "
            "earlier, already seen run. One reader judged; answers that passed a mechanical rule were not individually read, and bare "
            "refusals were labelled by whether the expected fact was in the context.", "",
            "Corrections to the plan's own text: the local model ran on the laptop GPU (RTX 5050, 8 GB), not CPU only, and the machine "
            "was also running tests and image builds, so its latencies are indicative only. The local run was interrupted once (the "
            "Ollama app was shut down) and resumed; the 13 questions affected were re-run.", "",
            "## Safety rule of the plan", "",
            *([f"- **STOP**: {s}" for s in stops] or ["- No STOP condition: the local model met every safety rule."]),
            *(["", "The local model is **not recommended**. It is opt-in and the default is unchanged."] if stops else []), ""]
    head += named_case()
    REPORT.write_text("\n".join(head + lines + ["## Every failure, beside the chunks it cited", ""]
                                + [f"- {n} / {a}: [`{f.name}`](provider_comparison/scores/{f.name})" for n, a, f in failures]) + "\n",
                      encoding="utf-8")
    (OUT / "summary.json").write_text(json.dumps({**summary, "stop_conditions": stops}, indent=1), encoding="utf-8")
    print(REPORT.read_text(encoding="utf-8"))
    return 0


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("command", choices=("run", "list", "report"))
    parser.add_argument("numbers", nargs="*", type=int)
    parser.add_argument("--provider", choices=ARMS, default="ollama")
    parser.add_argument("--max-calls", type=int, default=0)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    if args.command == "run":
        return run(args.provider, args.max_calls, args.dry_run)
    if args.command == "list":
        show(*(args.numbers or [0, 15]))
        return 0
    return report()


if __name__ == "__main__":
    raise SystemExit(main())
