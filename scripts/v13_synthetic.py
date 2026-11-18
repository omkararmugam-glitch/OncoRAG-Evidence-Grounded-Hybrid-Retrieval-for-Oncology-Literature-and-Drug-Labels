"""
The v1.3 SYNTHETIC set: one LLM-generated question per sampled chunk, with that
chunk as ground truth, scored by RETRIEVAL ONLY (no answer is generated).

  python scripts/v13_synthetic.py --generate     sample, generate (LLM, paced), cache
  python scripts/v13_synthetic.py --score        retrieval-only scoring + audit sample

EVERY NUMBER THIS PRODUCES IS LABELLED SYNTHETIC. A question written from a
passage inherits that passage's vocabulary, which flatters lexical retrieval, and
the source chunk is treated as the ONLY right answer, so precision is a floor.

Chunks are sampled from the index under test (INDEX_DIR), stratified by tier and
cancer type, and EXCLUDE every document used by the earlier chunk-grounded set and
by the v1.0 battery and the v1.2 held-out set, so these are documents nothing has
been tuned on. Generation is paced for the free tier (batches of five, a sleep
between calls, one retry on 429), by the code in build_scale_evalset.py.

The 30-question audit sample is chosen on a signal that varies: retrieval failures
first, then a random control of the rest (the model rates its own questions 4 or 5,
so self-confidence cannot rank them).
"""

from __future__ import annotations

import argparse
import json
import random
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import build_scale_evalset as bse  # noqa: E402

from src.config import CONFIG  # noqa: E402
from src.evaluation import format_interval, wilson_interval  # noqa: E402

RESULTS = Path(CONFIG.project_root) / "evaluation" / "results"
EVALUATION = Path(CONFIG.project_root) / "evaluation"
CACHE = RESULTS / "v13_synthetic_cache.json"
bse.GENERATED_CACHE = CACHE        # never touch the earlier set's cache
SAMPLE_SIZE = 125                  # generate more than 100 so >= 100 survive the quality filters


def used_documents() -> set[str]:
    used: set[str] = set()
    old = RESULTS / "chunk_grounded_cache.json"
    if old.exists():
        used |= {r["document_id"] for r in json.loads(old.read_text(encoding="utf-8")).get("questions", [])}
    earlier = RESULTS / "v12_synthetic_cache.json"
    if earlier.exists():
        used |= {r["document_id"] for r in json.loads(earlier.read_text(encoding="utf-8")).get("questions", [])}
    for name in ("hallucination_suite.json", "heldout_suite.json", "final_battery.json", "v12_heldout.json", "v121_heldout.json", "v13_heldout.json"):
        p = EVALUATION / name
        if p.exists():
            for q in json.loads(p.read_text(encoding="utf-8"))["questions"]:
                if q.get("document"):
                    used.add(q["document"].removesuffix(".md"))
    return used


def generate(seed: int) -> None:
    chunks = bse.load_chunks()
    skip = used_documents()
    fresh = [c for c in chunks if c["document_id"] not in skip]
    cancer_of = bse.load_cancer_types()
    sample = bse.stratified_sample(fresh, cancer_of, SAMPLE_SIZE, seed)
    print(f"index chunks {len(chunks):,}; excluding {len(skip)} used documents leaves {len(fresh):,}; "
          f"sampled {len(sample)} across {len({(c['_stratum_tier'], c['_stratum_cancer']) for c in sample})} strata")
    rows = bse.generate_questions(sample, 5, 4.5, False)
    print(f"generated {len(rows)} questions -> {CACHE}")


def score(seed: int) -> None:
    from src.hybrid_retrieval import HybridRetriever
    from src.pipeline import RAGPipeline

    cache = json.loads(CACHE.read_text(encoding="utf-8"))["questions"]
    usable = [r for r in cache if not r["has_context_pointer"] and r["model_confidence"] >= 3]
    retriever = HybridRetriever.load(CONFIG)
    method = "hybrid_rerank" if CONFIG.use_reranker else "hybrid"
    results = []
    for row in usable:
        got = retriever.retrieve(row["question"], method=method, top_k=CONFIG.final_top_k)
        ids = [r.chunk.chunk_id for r in got]
        docs = [r.chunk.document_id for r in got]
        top = RAGPipeline._top_relevance_score(got)
        rank = ids.index(row["chunk_id"]) + 1 if row["chunk_id"] in ids else None
        doc_rank = docs.index(row["document_id"]) + 1 if row["document_id"] in docs else None
        results.append({**row, "chunk_rank": rank, "document_rank": doc_rank,
                        "top_score": top, "gated_out": top is not None and top < CONFIG.pool_floor,
                        "retrieved": ids})
    n = len(results)
    chunk_hits = sum(1 for r in results if r["chunk_rank"])
    doc_hits = sum(1 for r in results if r["document_rank"])
    mrr = sum(1 / r["chunk_rank"] for r in results if r["chunk_rank"]) / n
    by_tier: dict[str, list] = defaultdict(list)
    for r in results:
        by_tier[r["tier"]].append(r)
    rate = lambda k, m: f"{k}/{m} ({100 * k / m:.1f}%) {format_interval(*wilson_interval(k, m))}"  # noqa: E731
    summary = {
        "SYNTHETIC": True, "n": n, "index_chunks": len(json.loads(Path(CONFIG.metadata_path).read_text(encoding="utf-8"))["chunks"]),
        "chunk_hit_at_5": rate(chunk_hits, n), "document_hit_at_5": rate(doc_hits, n), "mrr_chunk": round(mrr, 3),
        "gated_out_answerable": rate(sum(1 for r in results if r["gated_out"]), n),
        "by_tier": {t: {"n": len(v), "chunk_hit_at_5": rate(sum(1 for r in v if r["chunk_rank"]), len(v)),
                        "document_hit_at_5": rate(sum(1 for r in v if r["document_rank"]), len(v))}
                    for t, v in sorted(by_tier.items())},
        "dropped_pointer": sum(1 for r in cache if r["has_context_pointer"]),
        "dropped_low_confidence": sum(1 for r in cache if not r["has_context_pointer"] and r["model_confidence"] < 3),
    }
    (RESULTS / "v13_synthetic_results.json").write_text(json.dumps({"summary": summary, "rows": results}, indent=1),
                                                         encoding="utf-8")
    print(json.dumps(summary, indent=1))

    # the human audit sample: the 30 LOWEST-CONFIDENCE questions (the model's own 1-5 rating, ties broken by
    # retrieval failures first, then at random), because the brief asks for the low-confidence ones.
    rng = random.Random(seed)
    order = sorted(results, key=lambda r: (r["model_confidence"], 1 if r["chunk_rank"] else 0, rng.random()))
    failures = [r for r in results if not r["chunk_rank"]]
    take_f = [r for r in order[:30] if not r["chunk_rank"]]
    take_c = [r for r in order[:30] if r["chunk_rank"]]
    lines = ["# Human audit sample: synthetic questions (v1.3)", "",
             "**These questions are SYNTHETIC**: an LLM wrote each from one chunk. Please judge each: is it a "
             "question a reader could ask, and is the source chunk a right answer? The model rated nearly all of its "
             "own questions 4 or 5, so the rating separates little; this sample is the 30 with the LOWEST rating "
             f"({len(take_f)} of them retrieval failures, {len(take_c)} retrieved). {len(failures)} of the questions overall "
             "were retrieval failures. The earlier samples are kept in `human_audit_sample.md` and `human_audit_sample_v12.md`.", ""]
    for i, r in enumerate(take_f + take_c, 1):
        group = ("retrieval failure" if not r["chunk_rank"] else "retrieved") + f", model confidence {r['model_confidence']}"
        lines += [f"## {i}. {group} · {r['tier']} · {r['cancer_type']}", "",
                  f"**Question:** {r['question']}", "",
                  f"**Source chunk:** `{r['chunk_id']}` — {r['title']} / {r['section']}", "",
                  f"**Rank of the source chunk in the top 5:** {r['chunk_rank'] or 'not retrieved'}; "
                  f"document rank: {r['document_rank'] or 'not retrieved'}", "",
                  "**Your judgement:** question reasonable? [ ]  chunk is a right answer? [ ]  better chunk exists? [ ]", ""]
    (RESULTS / "human_audit_sample_v13.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--generate", action="store_true")
    ap.add_argument("--score", action="store_true")
    ap.add_argument("--seed", type=int, default=20261123)
    args = ap.parse_args()
    if args.generate:
        generate(args.seed)
    if args.score:
        score(args.seed)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
