"""
Part 0 of the console build: is the retrieval stack safe to call from several
threads at once?

    python scripts/concurrency_probe.py
    python scripts/concurrency_probe.py --threads 8 --repeats 3

WHY THIS IS TESTED RATHER THAN REASONED ABOUT
---------------------------------------------
The API has to serve concurrent requests from one process, because the models
are large and loading them per request is not an option. That makes "is this
stack thread-safe?" a load-bearing question, and the honest answer is not
available by reading the code alone:

  - FAISS is a C++ library called through SWIG. Its `search` is documented as
    safe for concurrent readers, but that is a property of the build, and the
    wheel in use here reports no AVX-512/AVX2 support at import time, so it is
    not obviously the same build the documentation describes.
  - PyTorch inference releases the GIL inside the forward pass. Two threads
    running `encode` therefore genuinely overlap, which is the point, but it
    also means any shared mutable state in sentence-transformers is exposed.
  - `rank_bm25` is pure numpy over a shared list. Read-only in principle.

So this probe runs the same queries serially, then from N threads, and asserts
the results are IDENTICAL - same chunk ids, same scores to full float
precision, in the same order. A thread-safety failure in a scoring stack does
not usually crash; it silently returns a slightly different ranking, which is
exactly the failure a dashboard would never surface.

WHAT IT DELIBERATELY DOES NOT CLAIM
-----------------------------------
Passing does not prove thread safety. It shows that, on this machine with this
build, N threads x M repeats produced bit-identical results. The API therefore
still: warms every model in the lifespan handler before accepting traffic (so
no two requests race on lazy model construction), and runs CPU-bound work in a
BOUNDED executor rather than unbounded threads.
"""

from __future__ import annotations

import argparse
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.config import CONFIG, configure_stdout
from src.hybrid_retrieval import HybridRetriever
from src.logging_config import get_logger, setup_logging

configure_stdout()
LOG_PATH = setup_logging()
logger = get_logger(__name__)

QUERIES = [
    "What are the symptoms of breast cancer?",
    "How is colon cancer staged under the AJCC TNM system?",
    "What is the Gleason score in prostate cancer?",
    "What does the label state about trastuzumab contraindications?",
    "What eligibility criteria do trials list for metastatic pancreatic cancer?",
    "How does radiation therapy work?",
    "Stage II HER2-positive breast cancer with no prior chemotherapy",
    "What do studies report about checkpoint inhibitor adverse events?",
]


def signature(items) -> tuple:
    """A comparable fingerprint of one retrieval result.

    Scores are compared with repr() rather than rounded: a thread-safety bug
    would plausibly perturb the last bits of a float, and rounding would hide
    exactly that.
    """
    return tuple(
        (
            item.chunk.chunk_id,
            repr(item.score),
            repr(item.vector_score),
            repr(item.bm25_score),
            repr(item.rrf_score),
            repr(item.rerank_score),
        )
        for item in items
    )


def main() -> int:
    parser = argparse.ArgumentParser(description="Probe retrieval thread safety")
    parser.add_argument("--threads", type=int, default=8)
    parser.add_argument("--repeats", type=int, default=3)
    parser.add_argument("--method", default="hybrid_rerank")
    args = parser.parse_args()

    print("=" * 96)
    print("  Part 0 concurrency probe")
    print("=" * 96)
    retriever = HybridRetriever.load(CONFIG)
    print(f"  Chunks in index : {retriever.chunk_count:,}")
    print(f"  Queries         : {len(QUERIES)}")
    print(f"  Threads         : {args.threads}   repeats: {args.repeats}")
    print(f"  Method          : {args.method}")
    print("=" * 96)

    # Warm up: load both models before timing anything, and before any
    # concurrency, so the lazy `self._model = ...` assignment cannot race. This
    # is the same thing the API's lifespan handler does.
    print("\n  Warming models (this is what the API lifespan handler does) ...")
    warm_start = time.perf_counter()
    retriever.retrieve(QUERIES[0], method=args.method)
    print(f"  Warm-up: {time.perf_counter() - warm_start:.2f}s")

    # ---------------------------------------------------------- serial pass
    print("\n  Serial baseline ...")
    serial: dict[str, tuple] = {}
    serial_start = time.perf_counter()
    for query in QUERIES:
        serial[query] = signature(retriever.retrieve(query, method=args.method))
    serial_seconds = time.perf_counter() - serial_start
    print(f"  {len(QUERIES)} queries in {serial_seconds:.2f}s "
          f"({serial_seconds / len(QUERIES) * 1000:.0f} ms each)")

    # ------------------------------------------------------ concurrent pass
    print(f"\n  Concurrent: {args.threads} threads x {args.repeats} repeats ...")
    work = [(query, index) for index in range(args.repeats) for query in QUERIES]
    errors: list[str] = []
    results: list[tuple[str, tuple]] = []
    lock = threading.Lock()

    def task(item):
        query, _index = item
        try:
            found = signature(retriever.retrieve(query, method=args.method))
        except Exception as exc:  # noqa: BLE001 - the probe must report, not die
            with lock:
                errors.append(f"{type(exc).__name__}: {exc}")
            return
        with lock:
            results.append((query, found))

    concurrent_start = time.perf_counter()
    with ThreadPoolExecutor(max_workers=args.threads) as pool:
        list(pool.map(task, work))
    concurrent_seconds = time.perf_counter() - concurrent_start

    print(f"  {len(work)} queries in {concurrent_seconds:.2f}s "
          f"({concurrent_seconds / len(work) * 1000:.0f} ms each)")
    speedup = (serial_seconds / len(QUERIES)) / (concurrent_seconds / len(work))
    print(f"  Throughput vs serial: {speedup:.2f}x "
          f"(1.0 would mean no benefit from threads at all)")

    # ---------------------------------------------------------- comparison
    mismatches: list[str] = []
    for query, found in results:
        if found != serial[query]:
            baseline = serial[query]
            detail = "length differs" if len(found) != len(baseline) else next(
                (f"position {i}: {baseline[i]} != {found[i]}"
                 for i in range(len(found)) if found[i] != baseline[i]),
                "unknown",
            )
            mismatches.append(f"{query[:60]}: {detail}")

    print()
    print("=" * 96)
    print("  RESULT")
    print("=" * 96)
    print(f"  Concurrent calls completed : {len(results)}/{len(work)}")
    print(f"  Exceptions                 : {len(errors)}")
    for error in errors[:5]:
        print(f"      {error}")
    print(f"  Result mismatches vs serial: {len(mismatches)}")
    for mismatch in mismatches[:5]:
        print(f"      {mismatch}")

    safe = not errors and not mismatches and len(results) == len(work)
    print()
    if safe:
        print(f"  PASS - {args.threads} threads x {args.repeats} repeats over "
              f"{len(QUERIES)} queries produced bit-identical results.")
        print("  This does NOT prove thread safety in general. It means the "
              "stack behaved deterministically under concurrency on this "
              "machine and this build, which is what the API design relies on "
              "- together with warming models before serving and bounding the "
              "executor.")
    else:
        print("  FAIL - concurrent retrieval is NOT safe on this build.")
        print("  The API must then serialise retrieval behind a single lock, "
              "or run one request per process. Do not paper over this.")
    print("=" * 96)
    return 0 if safe else 1


if __name__ == "__main__":
    raise SystemExit(main())
