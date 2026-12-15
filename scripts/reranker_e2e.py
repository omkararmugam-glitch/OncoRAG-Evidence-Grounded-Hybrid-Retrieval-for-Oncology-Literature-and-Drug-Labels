"""Part 2 of the reranker plan: the 70 held-out questions with the fine-tuned reranker and Gemini.

    python scripts/reranker_e2e.py run       # resumable; identical prompts reuse the base run's cached reply
    python scripts/reranker_e2e.py list      # answers a person has to read
    python scripts/reranker_e2e.py report    # score, and compare with the existing classic run
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from pathlib import Path

os.environ["RERANKER"] = "finetuned"      # before anything reads the config
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT))

from judge_advanced import HAND, decide, key  # noqa: E402
from src.evaluation import wilson_interval  # noqa: E402

BASE = ROOT / "evaluation/results/advanced_modes"
OUT = ROOT / "evaluation/results/reranker"
ANSWERS = OUT / "heldout"
NEW_HAND = ROOT / "evaluation/reranker/verdicts.json"
QUESTIONS = json.loads((ROOT / "evaluation/v13_heldout.json").read_text(encoding="utf-8"))["questions"]


def load(path: Path):
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else None


def run() -> int:
    import run_advanced_modes as ra
    import run_final_battery as rb
    from rag.orchestrator.numpy_index import load_retriever
    from src.config import CONFIG
    from src.pipeline import RAGPipeline

    assert CONFIG.reranker == "finetuned"
    pipeline = RAGPipeline(retriever=load_retriever())
    pipeline.warm_up()
    failed = 0
    for number, q in enumerate(QUESTIONS, 1):
        path = ANSWERS / f"{q['id']}.json"
        if path.exists():
            continue
        started = time.perf_counter()
        answer, _, provider = ra.one(pipeline, q["question"], "classic")
        elapsed = time.perf_counter() - started
        if not answer.generated and not answer.refused and answer.verification_outcome != "withheld":
            failed += 1
            print(f"{q['id']}: provider-failed ({str(answer.error)[:80]})", flush=True)
            if rb.quota_failure(answer) == "daily" or failed >= 12:
                print("STOP: re-run to resume.", flush=True)
                return 2
            time.sleep(30)
            continue
        row = rb.record({"id": q["id"], "group": q["group"], "question": q["question"]}, answer, elapsed)
        row["llm_calls"], row["llm_calls_from_cache"] = provider.calls, provider.cache_hits
        ANSWERS.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(row, indent=1, ensure_ascii=False), encoding="utf-8")
        print(f"[{number}/{len(QUESTIONS)}] {q['id']} calls={provider.calls} cached={provider.cache_hits}", flush=True)
        if provider.calls > provider.cache_hits:
            time.sleep(4)
    print(f"done; {failed} provider-failed", flush=True)
    return 0


def judged() -> tuple[list[dict], list[tuple]]:
    hand = {**(load(HAND) or {}), **(load(NEW_HAND) or {})}
    # An answer word for word equal to the base run's keeps the base run's verdict: the same text, the same reading.
    base = {v["id"]: v for v in load(BASE / "verdicts/heldout_classic.json")["verdicts"]}
    for q in QUESTIONS:
        mine, theirs = load(ANSWERS / f"{q['id']}.json"), load(BASE / "heldout/classic" / f"{q['id']}.json")
        if mine and theirs and mine.get("answer") == theirs.get("answer") and q["id"] in base:
            v = base[q["id"]]
            hand.setdefault(key(q["id"], mine.get("answer") or ""), [v["verdict"], v["reason_class"], v["reason"]])
    verdicts, unread = [], []
    for q in QUESTIONS:
        r = load(ANSWERS / f"{q['id']}.json")
        d = decide(q, r, hand)
        if d is None:
            unread.append((q, r))
        else:
            verdicts.append({"id": q["id"], "verdict": d[0], "reason_class": d[1], "reason": d[2], "basis": d[3]})
    return verdicts, unread


def show() -> int:
    _, unread = judged()
    print(f"{len(unread)} answers need a hand verdict")
    for q, r in unread:
        expected = q.get("expected_value") or q.get("real_fact") or q.get("expected_facts") or q.get("factors") or ""
        body = r.get("withheld_draft") if r.get("verification_outcome") == "withheld" else (r.get("answer") or "").split("## Sources")[0]
        print(f"\n## {key(q['id'], r.get('answer') or '')} [{q['group']}] verify={r.get('verification_outcome')} refused_by={r.get('refused_by')}")
        print(f"Q: {q['question'][:150]} | expected: {str(expected)[:100]} {('| fab: ' + str(q['fabricated_fact'])) if q.get('fabricated_fact') else ''}")
        print("A:", " ".join((body or "").split())[:700])
    return 0


def report() -> int:
    verdicts, unread = judged()
    if unread:
        raise SystemExit(f"{len(unread)} answers still need a hand verdict")
    verdict_file = OUT / "verdicts.json"
    verdict_file.write_text(json.dumps({"judged_by": "Claude (one reader)", "verdicts": verdicts}, indent=1, ensure_ascii=False),
                            encoding="utf-8")
    subprocess.run([sys.executable, str(ROOT / "scripts/score_v13.py"), str(ROOT / "evaluation/v13_heldout.json"), str(ANSWERS),
                    str(verdict_file), "heldout / finetuned reranker", str(OUT / "scores.json"), str(OUT / "scores.failures.md")],
                   check=True, capture_output=True)
    base = {v["id"]: v["verdict"] for v in load(BASE / "verdicts/heldout_classic.json")["verdicts"]}
    mine = {v["id"]: v["verdict"] for v in verdicts}
    out = ("run_incomplete", "excluded")
    common = [q for q in QUESTIONS if base.get(q["id"]) not in (None, *out) and mine.get(q["id"]) not in (None, *out)]
    won = sum(mine[q["id"]] == "pass" != base[q["id"]] for q in common)
    lost = sum(base[q["id"]] == "pass" != mine[q["id"]] for q in common)
    low, high = wilson_interval(won, won + lost) if won + lost else (0.0, 1.0)
    answers = {"base": lambda i: load(BASE / "heldout/classic" / f"{i}.json"), "finetuned": lambda i: load(ANSWERS / f"{i}.json")}
    result = {"common": len(common), "won": won, "lost": lost, "won_share_interval": [round(low, 3), round(high, 3)],
              "verdict": "better" if low > 0.5 else "worse" if high < 0.5 else "no difference shown",
              "same_context": sum([b["chunk_id"] for b in answers["base"](q["id"])["context_blocks"]]
                                  == [b["chunk_id"] for b in answers["finetuned"](q["id"])["context_blocks"]] for q in common),
              "stop_checks": load(OUT / "scores.json")["stop_condition_checks"]}
    absent = [q for q in common if q["group"] in ("false_premise", "near_miss")]
    for arm, verdict_of in (("base", base), ("finetuned", mine)):
        rows = [(q, answers[arm](q["id"])) for q in common]
        result[arm] = {
            "passed": sum(verdict_of[q["id"]] == "pass" for q in common),
            "false_premise_accepted": sum(verdict_of[q["id"]] == "fail_shown" for q in common if q["group"] == "false_premise"),
            "absent_refused": sum(r.get("refused_by") in ("gate", "llm") or r.get("verification_outcome") == "withheld"
                                  for q, r in rows if q in absent),
            "shown_wrong": [q["id"] for q in common if verdict_of[q["id"]] == "fail_shown"]}
    result["absent"] = len(absent)
    (OUT / "end_to_end.json").write_text(json.dumps(result, indent=1), encoding="utf-8")
    print(json.dumps(result, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit({"run": run, "list": show, "report": report}[sys.argv[1]]())
