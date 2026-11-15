"""Task 38 Part 3: run the frozen gate-calibration set through the system as shipped.
One JSON per question in evaluation/results/gate_calibration_outputs/ (resumable).
Reuses the battery runner's record format, so every field is the same."""
import json, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import run_final_battery as rb  # asserts the shipped defaults are not overridden
from src.config import CONFIG

SET = rb.EVALUATION / "gate_calibration_set.json"
OUT = rb.RESULTS / "gate_calibration_outputs"

def main():
    qs = json.loads(SET.read_text(encoding="utf-8"))["questions"]
    OUT.mkdir(parents=True, exist_ok=True)
    todo = [q for q in qs if not (OUT / f"{q['id']}.json").exists()]
    print(len(qs), "questions,", len(todo), "to do", flush=True)
    from src.pipeline import RAGPipeline
    p = RAGPipeline(); p.warm_up()
    for q in todo:
        for attempt in (1, 2):
            t = time.perf_counter(); a = p.answer(q["question"]); el = time.perf_counter() - t
            fail = rb.quota_failure(a)
            if fail == "minute" and attempt == 1:
                print(" rate limited, wait 70s", flush=True); time.sleep(70); continue
            break
        if fail == "daily":
            print("daily quota reached at", q["id"], flush=True); return 2
        extra = q["detail"] if isinstance(q.get("detail"), dict) else {}
        row = rb.record({"id": q["id"], "group": q["kind"], "question": q["question"], **extra}, a, el)
        row["set"] = q["set"]; row["kind"] = q["kind"]; row["quota_failure"] = fail
        if fail or (a.error and not a.refused and not a.generated and a.error != "verification_withheld"):
            # a failed generation is kept apart, never counted as an answer
            (OUT / f"{q['id']}__error.json").write_text(json.dumps(row, indent=1, ensure_ascii=False), encoding="utf-8")
            print(" ERROR", q["id"], str(a.error)[:80], flush=True); continue
        (OUT / f"{q['id']}.json").write_text(json.dumps(row, indent=1, ensure_ascii=False), encoding="utf-8")
        print(q["id"], row["refusal_path"], row["verification_outcome"], row["gate_score"], flush=True)
        time.sleep(7.0 if a.generated else 0)
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
