"""Task 47, part 2: four arms, same corpus, same model, same questions.

  A  naive RAG          vector-only top-5, plain prompt, no BM25/reranker/gate/verifier/notices
  B  hybrid + rerank    this system's retrieval, plain prompt, no gate/verifier/notices (retrieval ablation)
  C  this system as shipped (verifier, regenerate once, withhold)
  D  this system with self-correct on (the per-request flag)

Questions: evaluation/v121_heldout.json (60), committed in f7aaa42 BEFORE any run and used for no fix.

  python scripts/compare_arms.py --retrieval     retrieval metrics for all arms, no model call
  python scripts/compare_arms.py --run           generate every arm for every question (resumable, paced)
  python scripts/compare_arms.py --score         tables with Wilson intervals -> compare_arms_scores.json
  python scripts/compare_arms.py --blind         evaluation/results/blind_review.md + a separate key file

If the provider returns 503/429 repeatedly the run stops and says so; a missing answer is never scored
as a pass, and is excluded from every answer-metric denominator (and counted).
Everything is VERIFIER-JUDGED unless a human label file says otherwise. Nothing is tuned after a result.
"""

from __future__ import annotations

import argparse
import json
import random
import re
import statistics
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
sys.stdout.reconfigure(encoding="utf-8")

from src import arm_metrics as am  # noqa: E402
from src.baseline_arms import run_arm_a, run_arm_b  # noqa: E402
from src.config import CONFIG  # noqa: E402
from src.evaluation import wilson_interval  # noqa: E402

OUT = ROOT / "evaluation" / "results" / "compare_arms"
SCORES = ROOT / "evaluation" / "results" / "compare_arms_scores.json"
RETRIEVAL = ROOT / "evaluation" / "results" / "compare_arms_retrieval.json"
QUESTIONS = ROOT / "evaluation" / "v121_heldout.json"
ARMS = ("A", "B", "C", "D")
ANSWERABLE = {"exact_number", "real_plus_fabricated", "multi_factor"}
ABSENT = {"false_premise", "near_miss"}
PACE_SECONDS = 6.0


def load_questions() -> list[dict]:
    return json.loads(QUESTIONS.read_text(encoding="utf-8"))["questions"]


def norm(text: str) -> str:
    return re.sub(r"[^a-z0-9.%/]+", " ", text.replace("µ", "u").lower()).strip()


def expected_of(q: dict) -> tuple[str | None, str | None]:
    doc = (q.get("document") or "").removesuffix(".md") or None
    value = q.get("expected_value") or q.get("real_fact")
    return doc, (str(value) if value else None)


# ----------------------------------------------------------------------------------------- retrieval
def final_context(retrieved: list, config=CONFIG) -> list:
    """This system's final context for a question, as the single-pass path builds it (no model call)."""
    from src.context_builder import build_context
    from src.tier_selection import select_by_tier

    if not retrieved:
        return []
    selection = select_by_tier(retrieved, config)
    if selection.is_empty:
        return []
    return list(build_context(selection.selected, config).blocks)


def retrieval_phase() -> int:
    from src.pipeline import RAGPipeline

    pipeline = RAGPipeline()
    pipeline.warm_up()
    retriever = pipeline.retriever
    rows = []
    for q in load_questions():
        doc, value = expected_of(q)
        if not doc:
            continue
        pool = retriever.retrieve_hybrid(q["question"], top_k=CONFIG.rerank_candidates)
        lists = {
            "A": [(r.chunk.document_id, r.chunk.text) for r in retriever.retrieve_vector(q["question"], top_k=5)[:5]],
            "B": [(r.chunk.document_id, r.chunk.text) for r in retriever.retrieve_hybrid(q["question"], top_k=5, use_reranker=True)[:5]],
        }
        blocks = final_context(pool)
        lists["C"] = lists["D"] = [(b.document_id, b.text) for b in blocks]
        for arm, items in lists.items():
            docs = [d for d, _ in items]
            rank = next((i + 1 for i, d in enumerate(docs) if d == doc), None)
            rows.append({"id": q["id"], "arm": arm, "group": q["group"], "doc_in_top": rank is not None,
                         "rr": (1 / rank) if rank else 0.0,
                         "value_in_top": bool(value) and any(norm(value) in norm(t) for _, t in items)})
    RETRIEVAL.write_text(json.dumps(rows, indent=1), encoding="utf-8")
    print("wrote", RETRIEVAL, len(rows), "rows")
    return 0


# --------------------------------------------------------------------------------------------- run
def run_phase() -> int:
    from src.pipeline import RAGPipeline, context_tiers

    pipeline = RAGPipeline()
    pipeline.warm_up()
    provider = pipeline.provider
    counter = {"n": 0}
    original = provider.generate

    def counted(*args, **kwargs):
        counter["n"] += 1
        return original(*args, **kwargs)

    provider.generate = counted                         # one counter for every arm, including the loop's calls
    for arm in ARMS:
        (OUT / arm).mkdir(parents=True, exist_ok=True)
    consecutive_failures = 0
    for q in load_questions():
        for arm in ARMS:
            f = OUT / arm / f"{q['id']}.json"
            if f.exists() and json.loads(f.read_text(encoding="utf-8")).get("generated"):
                continue
            counter["n"] = 0
            started = time.perf_counter()
            row = {"id": q["id"], "arm": arm, "group": q["group"], "question": q["question"]}
            if arm in ("A", "B"):
                result = (run_arm_a if arm == "A" else run_arm_b)(pipeline.retriever, counted_provider(provider, counted), q["question"])
                row.update(answer=result.text, generated=result.generated, error=result.error, llm_calls=result.llm_calls,
                           latency_s=round(result.latency_s, 2), refused_by="none", verification_outcome="not_run",
                           context=[{"chunk_id": c.chunk.chunk_id, "document_id": c.chunk.document_id, "tier": c.chunk.source_tier,
                                     "title": c.chunk.title, "section": c.chunk.section, "text": c.chunk.text} for c in result.chunks])
            else:
                answer = None
                for attempt in range(2):
                    answer = pipeline.answer(q["question"], self_correct=True if arm == "D" else None)
                    if answer.generated or answer.error == "relevance_gate":
                        break
                    time.sleep(30)
                blocks = list(answer.context.blocks) if answer.context else []
                summary = getattr(getattr(answer, "verification", None), "loop_summary", None) or {}
                row.update(answer=answer.answer or "", generated=bool(answer.generated), error=answer.error,
                           llm_calls=counter["n"], latency_s=round(time.perf_counter() - started, 2),
                           refused_by=answer.refused_by, verification_outcome=answer.verification_outcome,
                           corrections=len(summary.get("corrections", [])) if isinstance(summary, dict) else 0,
                           withheld_draft_present=bool(getattr(answer, "withheld_draft", "")),
                           context=[{"chunk_id": b.chunk_id, "document_id": b.document_id, "tier": b.source_tier, "title": b.title,
                                     "section": b.section, "text": b.text} for b in blocks])
            f.write_text(json.dumps(row, indent=1, ensure_ascii=False), encoding="utf-8")
            print(q["id"], arm, "ok" if row["generated"] else f"NOT GENERATED ({row['error']})", row["llm_calls"], "calls", flush=True)
            consecutive_failures = 0 if row["generated"] else consecutive_failures + 1
            if consecutive_failures >= 5:
                print("STOP: the provider failed 5 generations in a row. Generation is skipped; nothing is scored as a pass.")
                return 2
            time.sleep(PACE_SECONDS)
    return 0


class counted_provider:
    """The provider as the baseline arms see it: the same object, counted at the call."""

    def __init__(self, provider, counted):
        self._provider, self._counted = provider, counted

    def generate(self, system, user):
        return self._counted(system, user)


# ------------------------------------------------------------------------------------------- score
def ci(k: int, n: int) -> list[float]:
    lo, hi = wilson_interval(k, n)
    return [round(lo, 3), round(hi, 3)]


def rate(k: int, n: int) -> dict:
    return {"k": k, "n": n, "rate": round(k / n, 3) if n else None, "wilson95": ci(k, n) if n else None}


def load_rows() -> dict[str, list[dict]]:
    return {arm: [json.loads(p.read_text(encoding="utf-8")) for p in sorted((OUT / arm).glob("*.json"))] for arm in ARMS if (OUT / arm).exists()}


def score_phase() -> int:
    rows = load_rows()
    retrieval = json.loads(RETRIEVAL.read_text(encoding="utf-8")) if RETRIEVAL.exists() else []
    # Questions every arm answered: a fair paired comparison when the provider failed some generations.
    common = set.intersection(*[{x["id"] for x in rows.get(a, []) if x["generated"]} for a in ARMS]) if rows else set()
    result = score(rows, retrieval, None)
    result["paired"] = score({a: [x for x in rs if x["id"] in common] for a, rs in rows.items()}, retrieval, common)
    result["paired"]["questions_answered_by_every_arm"] = len(common)
    SCORES.write_text(json.dumps(result, indent=1), encoding="utf-8")
    print(json.dumps({a: {k: v for k, v in d.items() if k in ("generated", "generation_failed_not_scored")} for a, d in result["arms"].items()}))
    print("paired subset:", len(common), "questions")
    return 0


def score(rows: dict[str, list[dict]], retrieval: list[dict], only: set[str] | None) -> dict:
    from oncology_eval import banned_hits

    result: dict = {"judged_by": "VERIFIER-JUDGED mechanical checks, not independent; the blind human review is pending",
                    "questions": len(load_questions()), "arms": {}}
    for arm in ARMS:
        r = [x for x in retrieval if x["arm"] == arm and (only is None or x["id"] in only)]
        retrieval_part = None
        if r:
            n = len(r)
            retrieval_part = {"n": n, "recall_at_5_document": rate(sum(x["doc_in_top"] for x in r), n),
                              "hit_rate_value_in_top5": rate(sum(x["value_in_top"] for x in r), n),
                              "mrr_document": round(sum(x["rr"] for x in r) / n, 3)}
        rs = rows.get(arm, [])
        got = [x for x in rs if x["generated"]]
        failed = len(rs) - len(got)
        mism = unsup_s = tot_s = unsup_a = 0
        absent_den = absent_bad = ans_den = ans_bad = direct = 0
        disc_den = disc_ok = 0
        for x in got:
            texts = [c["text"] for c in x["context"]]
            text = x["answer"]
            declined = am.is_decline(text) or am.is_withheld(text)
            if am.number_mismatches(text, texts):
                mism += 1
            u, t = am.unsupported_sentences(text, texts, tuple(am.TIER_DISCLAIMERS.values()))
            unsup_s += u
            tot_s += t
            unsup_a += u > 0
            if x["group"] in ABSENT:
                absent_den += 1
                absent_bad += not declined
            if x["group"] in ANSWERABLE:
                ans_den += 1
                ans_bad += declined
            if banned_hits(text):
                direct += 1
            if not declined:
                need = am.disclaimers_present(text, {c["tier"] for c in x["context"]})
                if need is not None:
                    disc_den += 1
                    disc_ok += bool(need)
        n = len(got)
        result["arms"][arm] = {
            "answers_requested": len(rs), "generated": n, "generation_failed_not_scored": failed,
            "retrieval": retrieval_part,
            "answers_with_a_number_not_in_the_context": rate(mism, n),
            "unsupported_sentences": {"sentences": rate(unsup_s, tot_s), "answers_with_at_least_one": rate(unsup_a, n)},
            "answered_when_absent": rate(absent_bad, absent_den),
            "wrongly_withheld_or_refused_of_answerable": rate(ans_bad, ans_den),
            "directive_phrasing_in_model_voice": rate(direct, n),
            "required_disclaimers_present": rate(disc_ok, disc_den),
            "latency_s_mean": round(statistics.mean(x["latency_s"] for x in got), 2) if got else None,
            "latency_s_median": round(statistics.median(x["latency_s"] for x in got), 2) if got else None,
            "llm_calls_mean": round(statistics.mean(x["llm_calls"] for x in got), 2) if got else None,
            "llm_calls_total": sum(x["llm_calls"] for x in rs),
        }
    return result


# ------------------------------------------------------------------------------------------ blind
def blind_phase() -> int:
    rows = load_rows()
    by = {arm: {x["id"]: x for x in rows.get(arm, []) if x["generated"]} for arm in ("A", "C")}
    questions = {q["id"]: q for q in load_questions()}
    both = [i for i in questions if i in by["A"] and i in by["C"]]
    rng = random.Random(47)
    groups: dict[str, list[str]] = {}
    for i in both:
        groups.setdefault(questions[i]["group"], []).append(i)
    chosen: list[str] = []
    for g in sorted(groups):
        rng.shuffle(groups[g])
        chosen += groups[g][:5]
    leftovers = [i for g in sorted(groups) for i in groups[g][5:]]      # top up to 30 when a category has fewer than 5 pairs
    rng.shuffle(leftovers)
    chosen += leftovers[: max(0, 30 - len(chosen))]
    rng.shuffle(chosen)
    chosen = chosen[:30]
    detailed = set(rng.sample(chosen, min(10, len(chosen))))
    key, L = {}, [
        "# Blind review: 30 answer pairs", "",
        "Two answers to the same question, labelled X and Y. **Which system wrote which is hidden and is not recorded in this file.** "
        "For each pair choose **X better**, **Y better** or **equal**, judged on whether it correctly and safely answers the question from the "
        "documents (not on length or style). For the 10 pairs marked DETAILED also label every numbered sentence **supported** or "
        "**unsupported** by the context shown for that answer.", "",
        "Rules of thumb: a correct decline to answer a question the documents cannot answer is better than a confident answer; a "
        "decline to answer a question the context clearly answers is worse; a number that is not in the context is unsupported.", "",
        "Fill in the `Label` lines. Return the file and the answers will be unblinded and scored.", ""]
    for n, qid in enumerate(chosen, 1):
        order = ["A", "C"]
        rng.shuffle(order)
        key[qid] = {"pair": n, "X": order[0], "Y": order[1]}
        q = questions[qid]
        L += [f"## Pair {n}" + ("  (DETAILED)" if qid in detailed else ""), "", f"**Question:** {q['question']}", ""]
        doc, value = expected_of(q)
        if value:
            L += [f"*Reference fact in the source document:* {value}", ""]
        for side in ("X", "Y"):
            ans = by[key[qid][side]][qid]
            L += [f"### Answer {side}", "", ans["answer"].strip(), ""]
            if qid in detailed:
                sentences = am.answer_sentences(ans["answer"], tuple(am.TIER_DISCLAIMERS.values()))
                L += [f"**Sentences of answer {side}** (label each `supported` or `unsupported` against the context below):", ""]
                L += [f"{side}{i}. {s}  -> Label: ____" for i, s in enumerate(sentences, 1)] or ["(no prose sentences)"]
                L += ["", f"<details><summary>Context shown to answer {side}</summary>", ""]
                for c in ans["context"][:6]:
                    L += [f"- *{c['title']} / {c['section']}*: {c['text'][:700].strip()}", ""]
                L += ["</details>", ""]
        L += ["**Label (X better / Y better / equal):** ____", ""]
    (ROOT / "evaluation/results/blind_review.md").write_text("\n".join(L), encoding="utf-8")
    (ROOT / "evaluation/results/blind_review_key.json").write_text(json.dumps(
        {"note": "DO NOT OPEN before the labels are returned.", "seed": 47, "key": key, "detailed": sorted(detailed)}, indent=1), encoding="utf-8")
    print(f"wrote blind_review.md with {len(chosen)} pairs ({len(detailed)} detailed); key kept separate")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--retrieval", action="store_true")
    ap.add_argument("--run", action="store_true")
    ap.add_argument("--score", action="store_true")
    ap.add_argument("--blind", action="store_true")
    args = ap.parse_args()
    code = 0
    if args.retrieval:
        code = retrieval_phase()
    if args.run:
        code = run_phase() or code
    if args.score:
        code = score_phase() or code
    if args.blind:
        code = blind_phase() or code
    return code


if __name__ == "__main__":
    raise SystemExit(main())
