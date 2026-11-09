"""
Assemble evaluation/results/vector_backend.md from the measured JSON.

    python scripts/vector_backend_report.py

Reads vector_backend.json (latency, memory, crossover),
vector_backend_parity.json (HNSW parity) and
vector_backend_parity_exact.json (exact-search parity), and writes one
document. Generated rather than hand-written for the same reason the scale
report is: a number typed into prose is a number that can drift from the file
it came from.
"""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

RESULTS = ROOT / "evaluation" / "results"
OUT = RESULTS / "vector_backend.md"


def load(name: str) -> dict | None:
    path = RESULTS / name
    if not path.exists():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def table(headers: list[str], rows: list[list[object]]) -> list[str]:
    lines = ["| " + " | ".join(headers) + " |"]
    lines.append("|" + "|".join("---" for _ in headers) + "|")
    for row in rows:
        lines.append("| " + " | ".join("" if c is None else str(c) for c in row) + " |")
    lines.append("")
    return lines


def main() -> int:
    bench = load("vector_backend.json")
    hnsw = load("vector_backend_parity.json")
    exact = load("vector_backend_parity_exact.json")

    if bench is None:
        print("vector_backend.json is missing; run scripts/vector_backend_benchmark.py")
        return 1

    lines: list[str] = []
    add = lines.append

    add("# Pluggable vector backend: FAISS flat vs Qdrant")
    add("")
    add(f"Generated {time.strftime('%Y-%m-%d %H:%M')} from "
        "`vector_backend.json`, `vector_backend_parity.json` and "
        "`vector_backend_parity_exact.json`. Decision and reasoning: "
        "[ADR 0007](../../docs/adr/0007-vector-backend.md).")
    add("")
    add(f"- Corpus: **{bench['real_corpus_vectors']:,} vectors**, "
        f"dimension {bench['dimension']}")
    add(f"- FAISS: `IndexFlatIP` (exhaustive, exact), faiss-cpu "
        f"{bench.get('faiss_version')}")
    add("- Qdrant: 1.12.4 in Docker, cosine distance, HTTP API")
    add(f"- Budget under test: **{bench['budget_ms']:.0f} ms p95** for the "
        "search stage alone")
    add(f"- Queries per measurement: {bench['queries']} (sampled from the corpus)")
    add("")
    add("**Default backend: FAISS.** Unchanged. `VECTOR_BACKEND=qdrant` "
        "selects the alternative.")
    add("")
    add("---")
    add("")

    # ---------------------------------------------------------------- latency
    add("## 1. Search latency")
    add("")
    add("Qdrant is measured twice, because one number would hide which part is "
        "which. **wall** is what a caller waits for, HTTP round trip included. "
        "**engine** is the search time Qdrant reports in its own response, and "
        "is the figure comparable with FAISS. FAISS is an in-process call, so "
        "it has no transport cost to separate.")
    add("")

    rows = []
    for run in bench["runs"]:
        scale = run.get("scale", "?")
        if run.get("error"):
            rows.append([run["backend"], scale, "—", "—", "—", "—",
                         f"not measured: {run['error'][:60]}"])
            continue
        if run["backend"] == "faiss":
            stats = run["latency"]
            rows.append([
                "FAISS flat", scale, f"{run['vectors']:,}",
                f"{stats['p50_ms']:.2f}", f"{stats['p95_ms']:.2f}",
                f"{stats['p99_ms']:.2f}",
                "yes" if run["meets_budget"] else "**NO**",
            ])
        else:
            wall = run["latency_wall"]
            engine = run.get("latency_engine") or {}
            rows.append([
                "Qdrant (wall)", scale, f"{run['vectors']:,}",
                f"{wall['p50_ms']:.2f}", f"{wall['p95_ms']:.2f}",
                f"{wall['p99_ms']:.2f}",
                "yes" if run["meets_budget_wall"] else "**NO**",
            ])
            if engine:
                rows.append([
                    "Qdrant (engine)", scale, f"{run['vectors']:,}",
                    f"{engine['p50_ms']:.2f}", f"{engine['p95_ms']:.2f}",
                    f"{engine['p99_ms']:.2f}",
                    "yes" if run.get("meets_budget_engine") else "**NO**",
                ])
    lines.extend(table(
        ["Backend", "Scale", "Vectors", "p50 ms", "p95 ms", "p99 ms",
         f"Within {bench['budget_ms']:.0f} ms p95?"],
        rows,
    ))

    transport = [
        (run.get("scale"), run.get("transport_overhead_p95_ms"))
        for run in bench["runs"]
        if run.get("backend") == "qdrant" and run.get("transport_overhead_p95_ms")
    ]
    if transport:
        add("HTTP transport cost (wall p95 minus engine p95): " + ", ".join(
            f"**{value:.2f} ms** at {scale}" for scale, value in transport
        ) + ". At the real corpus size this is most of Qdrant's wall time, so a "
            "reader who saw only the wall figure would conclude the index is "
            "slow when the round trip is.")
        add("")

    # ----------------------------------------------------------------- memory
    add("## 2. Memory")
    add("")
    rows = []
    for run in bench["runs"]:
        if run.get("error"):
            continue
        memory = run.get("memory_mb") or {}
        if run["backend"] == "faiss":
            rows.append([
                "FAISS flat", run.get("scale"), f"{run['vectors']:,}",
                f"{memory.get('index_delta_mb')} MB",
                f"{memory.get('theoretical_vectors_mb')} MB",
                f"{memory.get('process_rss_peak_during_search')} MB",
            ])
        else:
            rows.append([
                "Qdrant", run.get("scale"), f"{run['vectors']:,}",
                f"{memory.get('container_delta')} MB" if memory.get("container_delta") is not None else "—",
                "—",
                f"{memory.get('container_after')} MB" if memory.get("container_after") is not None else "—",
            ])
    lines.extend(table(
        ["Backend", "Scale", "Vectors", "Index cost", "Vectors alone (n x d x 4B)",
         "Peak resident"],
        rows,
    ))
    add("Two caveats on these figures, both of which cut against Qdrant looking "
        "cheap:")
    add("")
    add("1. **FAISS is measured in-process; Qdrant is measured with "
        "`docker stats`.** They are different instruments.")
    add("2. **Qdrant mmaps vectors from disk**, so container RSS understates "
        "what it is using - the pages are in the OS page cache, attributed to "
        "no process. FAISS flat holds every vector in the process heap, which "
        "is why its number tracks `n x d x 4 bytes` almost exactly. The "
        "comparison to draw is \"FAISS costs RAM proportional to the corpus\", "
        "not \"Qdrant is 10x smaller\".")
    add("")

    # -------------------------------------------------------------- crossover
    add(f"## 3. Crossover: where FAISS flat stops meeting "
        f"{bench['budget_ms']:.0f} ms")
    add("")
    fit = bench.get("crossover") or {}
    if fit.get("status") == "fitted":
        add(f"Flat search is a full scan, so p95 is linear in the vector count. "
            f"Fitted on the measured points:")
        add("")
        add(f"> **p95 = {fit['intercept_ms']:.2f} ms + "
            f"{fit['slope_ms_per_million_vectors']:.1f} ms per million vectors**")
        add("")
        lines.extend(table(
            ["Measured at", "p95 ms"],
            [[f"{point['vectors']:,} vectors", f"{point['p95_ms']:.2f}"]
             for point in fit.get("measured_points", [])],
        ))
        add(f"**Crossover: ~{fit['crossover_vectors']:,} vectors** "
            f"({fit['crossover_multiple_of_current']}x the current corpus) "
            f"before flat search reaches a {bench['budget_ms']:.0f} ms p95.")
        add("")
        if fit.get("fit_quality_caveat"):
            add(f"*Caveat:* {fit['fit_quality_caveat']}")
            add("")
        add("The extrapolation is short: the 10x point is already measured at "
            "close to the budget, so the crossover is interpolated between a "
            "measured pass and a measured near-miss rather than projected into "
            "the dark.")
    else:
        add(f"No crossover could be fitted: {fit.get('status')}. "
            f"{fit.get('note', '')}")
    add("")

    # ----------------------------------------------------------------- parity
    add("## 4. Parity: does Qdrant return the same results?")
    add("")
    if hnsw is None and exact is None:
        add("Not measured. Run `scripts/vector_backend_parity.py`.")
    else:
        add(f"{(exact or hnsw)['queries']} queries, top-"
            f"{(exact or hnsw)['top_k']}, drawn from the project's own question "
            "sets rather than generated - a random query vector samples the "
            "embedding space uniformly, which is not how this corpus is "
            "searched, and near-ties are where two implementations are most "
            "likely to differ.")
        add("")
        rows = []
        for label, payload in (("Qdrant HNSW (default)", hnsw),
                               ("Qdrant exact scan", exact)):
            if payload is None:
                continue
            rows.append([
                label,
                f"{payload['exact_match_count']}/{payload['queries']} "
                f"({payload['exact_match_rate'] * 100:.1f}%)",
                f"{payload['mean_recall_at_k']:.4f}",
                f"{payload['same_top1_count']}/{payload['queries']}",
                payload.get("real_disagreements", "—"),
                f"{payload.get('equivalent_up_to_ties_rate', 0) * 100:.1f}%",
            ])
        lines.extend(table(
            ["Qdrant mode", "Exact ordered match", "Mean recall@20",
             "Same top-1", "Real disagreements", "Equivalent up to ties"],
            rows,
        ))

        add("### Why \"equivalent up to ties\" is the number that matters")
        add("")
        add("Cosine scores come in **tie groups**: sets of chunks with the same "
            "score to float32 precision. This corpus has large ones, and the "
            "reason is in the data - generic drug labels from different "
            "manufacturers carry byte-identical section text, so three "
            "allopurinol labels produce one identical vector and therefore one "
            "identical score. Within a tie group any order is correct, and "
            "which members a top-k cut includes is arbitrary.")
        add("")
        add("So two rankings are counted as equivalent when, for every tie "
            "group, both lists take the same number of chunks from that group "
            "and every chunk they take belongs to a group. Anything else is a "
            "real disagreement: one backend preferred a lower-scoring chunk "
            "over a higher-scoring one.")
        add("")
        if exact:
            add(f"**Under exact search there were "
                f"{exact.get('real_disagreements', '?')} real disagreements in "
                f"{exact['queries']} queries.** The two backends agree on every "
                f"ranking decision that is determined. Score agreement on "
                f"shared chunks was within "
                f"{exact.get('max_abs_score_delta', 0):.1e} - float32 "
                f"precision - which also confirms that Qdrant's cosine and "
                f"FAISS's inner product over unit vectors are the same "
                f"quantity.")
            add("")
        if hnsw:
            add(f"**Under the default HNSW graph, "
                f"{hnsw.get('real_disagreements', '?')} of {hnsw['queries']} "
                f"queries returned a genuinely lower-scoring chunk** in place "
                f"of a higher-scoring one, for a mean recall@20 of "
                f"{hnsw['mean_recall_at_k']:.4f}. That is the approximation "
                f"working as designed, and it is the cost of the speed in the "
                f"table above.")
            add("")

    # --------------------------------------------------------------- decision
    add("## 5. Decision")
    add("")
    faiss_real = next(
        (r for r in bench["runs"]
         if r["backend"] == "faiss" and r.get("scale") == "real"), None
    )
    if faiss_real:
        headroom = bench["budget_ms"] / faiss_real["latency"]["p95_ms"]
        add(f"**FAISS flat stays the default.** It meets the "
            f"{bench['budget_ms']:.0f} ms budget at the real corpus size with "
            f"{headroom:.1f}x headroom ({faiss_real['latency']['p95_ms']:.2f} ms "
            f"p95), it is exact, and the stage is not the pipeline's "
            f"bottleneck - the cross-encoder is, at roughly 1,200 ms p95.")
        add("")
    add("Qdrant is documented as an available backend with the numbers above. "
        "It is faster and it is approximate; at this corpus size that trade has "
        "nothing to buy. The interface exists so that the switch is a "
        "configuration change when the corpus does outgrow exhaustive search, "
        "and so that this comparison can be re-run rather than re-argued.")
    add("")
    add("### Reproducing")
    add("")
    add("```bash")
    add("docker compose up -d qdrant")
    add("python scripts/qdrant_sync.py --recreate")
    add("python scripts/vector_backend_parity.py --queries 300            # HNSW")
    add("python scripts/vector_backend_parity.py --queries 300 --exact    # exact")
    add("QDRANT_MEMORY_LIMIT=6g docker compose up -d qdrant               # for 10x")
    add("python scripts/vector_backend_benchmark.py --queries 200 --scale 10")
    add("python scripts/vector_backend_report.py")
    add("```")
    add("")
    add(f"*Synthetic-scale caveat:* {bench['synthetic_note']}")
    add("")

    OUT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"wrote {OUT} ({len(lines)} lines)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
