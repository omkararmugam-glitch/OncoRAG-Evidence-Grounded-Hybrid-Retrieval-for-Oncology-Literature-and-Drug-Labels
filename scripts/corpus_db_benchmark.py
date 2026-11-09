"""
Query latency for the corpus projection at 4,000+ documents.

    python scripts/corpus_db_benchmark.py

Measures the queries the Corpus page actually issues - paginated listing,
each facet filter, combined filters, deep pages, title search, a document's
chunk page, and the stats aggregate - and reports p50/p95 per query shape.

TWO THINGS THIS IS CAREFUL ABOUT.

**Cold versus warm.** The first execution of a query plans it and pulls pages
off disk; the tenth is answered from the buffer cache with a cached plan.
Reporting only the warm figure flatters the database and only the cold one
flatters nothing, so the first run of each shape is recorded separately and
excluded from the percentiles.

**COUNT is timed separately from the page.** An exact `COUNT(*)` over a
filtered set cannot use the index-only path the page query can, so it is
often the slower half - and a single combined number would hide which half to
fix. Server-side pagination is only an improvement if the count is affordable
too, which is exactly the thing worth measuring rather than assuming.

The comparison point is the in-memory repository the API used before: it holds
85,153 chunks in the web process and filters them in Python. That is measured
too, on the same filters, so "the database does the work" is a number rather
than a claim.
"""

from __future__ import annotations

import argparse
import json
import statistics
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from sqlalchemy import text  # noqa: E402

from service.core.config import Settings  # noqa: E402
from service.db.session import dispose, init_engine, session_scope  # noqa: E402
from service.repositories.corpus_db import (  # noqa: E402
    CorpusDbRepository,
    CorpusProjectionAdapter,
    DocumentFilters,
)

RESULTS = ROOT / "evaluation" / "results"


def percentile(values: list[float], fraction: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    return ordered[max(0, min(len(ordered) - 1, round(fraction * (len(ordered) - 1))))]


def summarise(values: list[float]) -> dict[str, float]:
    return {
        "n": len(values),
        "mean_ms": round(statistics.fmean(values), 3),
        "p50_ms": round(percentile(values, 0.50), 3),
        "p95_ms": round(percentile(values, 0.95), 3),
        "max_ms": round(max(values), 3),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repeats", type=int, default=20)
    parser.add_argument("--database-url", default=None)
    parser.add_argument("--skip-memory-comparison", action="store_true")
    args = parser.parse_args()

    settings = Settings(
        _env_file=".env",
        **({"database_url": args.database_url} if args.database_url else {}),
    )
    init_engine(settings)
    dialect = "sqlite" if settings.is_sqlite else "postgresql"
    repository = CorpusDbRepository(dialect=dialect)

    print("=" * 104)
    print("  Corpus projection query latency")
    print("=" * 104)

    try:
        with session_scope() as session:
            version = repository.active_version(session)
            if version is None:
                print("  No active index version. Run scripts/load_corpus_to_db.py")
                return 1
            print(f"  dialect        : {dialect}")
            print(f"  index version  : {version.version}")
            print(f"  documents      : {version.doc_count:,}")
            print(f"  chunks         : {version.chunk_count:,}")
            facets = repository.facets(session)
            busiest_tier = facets["tiers"][0]["value"] if facets["tiers"] else None
            busiest_type = (
                facets["cancer_types"][0]["value"] if facets["cancer_types"] else None
            )
            busiest_licence = (
                facets["licenses"][0]["value"] if facets["licenses"] else None
            )
            # A document with many chunks, so the chunk-page query is measured
            # on a realistic worst case rather than on a 3-chunk trial record.
            fattest = session.execute(
                text(
                    "SELECT document_id, COUNT(*) AS n FROM chunk "
                    "WHERE index_version = :v GROUP BY document_id "
                    "ORDER BY n DESC LIMIT 1"
                ),
                {"v": version.version},
            ).first()
        index_version = version.version
        document_count = version.doc_count
        _adapter = CorpusProjectionAdapter(repository, index_version)
        print(f"  busiest tier   : {busiest_tier}")
        print(f"  fattest doc    : {fattest[0] if fattest else '?'} "
              f"({fattest[1] if fattest else 0} chunks)")
        print("-" * 104)

        # Each case: (label, callable taking a session).
        cases: list[tuple[str, object]] = [
            (
                "list page 1 (no filter)",
                lambda s: repository.list_documents(s, page=1, page_size=25),
            ),
            (
                "list page 10",
                lambda s: repository.list_documents(s, page=10, page_size=25),
            ),
            (
                "list last page (deep offset)",
                lambda s: repository.list_documents(
                    s, page=max(1, document_count // 25), page_size=25
                ),
            ),
            (
                "list page 1, page_size=100",
                lambda s: repository.list_documents(s, page=1, page_size=100),
            ),
            (
                f"filter tier={busiest_tier}",
                lambda s: repository.list_documents(
                    s, DocumentFilters(tier=busiest_tier), page=1, page_size=25
                ),
            ),
            (
                f"filter cancer_type={busiest_type}",
                lambda s: repository.list_documents(
                    s, DocumentFilters(cancer_type=busiest_type), page=1, page_size=25
                ),
            ),
            (
                "filter license",
                lambda s: repository.list_documents(
                    s, DocumentFilters(license=busiest_licence), page=1, page_size=25
                ),
            ),
            (
                "filter tier+cancer_type (combined)",
                lambda s: repository.list_documents(
                    s,
                    DocumentFilters(tier=busiest_tier, cancer_type=busiest_type),
                    page=1,
                    page_size=25,
                ),
            ),
            (
                "title search 'breast cancer'",
                lambda s: repository.list_documents(
                    s, DocumentFilters(search="breast cancer"), page=1, page_size=25
                ),
            ),
            (
                "title search 'treatment'  (broad)",
                lambda s: repository.list_documents(
                    s, DocumentFilters(search="treatment"), page=1, page_size=25
                ),
            ),
            (
                "title search + tier filter",
                lambda s: repository.list_documents(
                    s,
                    DocumentFilters(search="cancer", tier=busiest_tier),
                    page=1,
                    page_size=25,
                ),
            ),
            (
                "document detail (with sections)",
                lambda s: repository.get_document(
                    s, fattest[0] if fattest else "", index_version
                ),
            ),
            (
                "chunk page for the fattest document",
                lambda s: repository.list_chunks(
                    s, fattest[0] if fattest else "", index_version,
                    page=1, page_size=25,
                ),
            ),
            ("facets (4 grouped queries)", lambda s: repository.facets(s)),
            (
                "corpus stats: SQL aggregate",
                lambda s: repository.stats(s, index_version),
            ),
            (
                "corpus stats: precomputed row",
                # What the API actually serves. The aggregate above is the
                # same figure computed on demand, measured alongside it so the
                # reason for precomputing is a number rather than a claim.
                lambda s: _adapter.statistics(),
            ),
        ]

        rows: list[dict] = []
        print(f"{'query shape':38s} {'cold':>8s} {'p50':>8s} {'p95':>8s} "
              f"{'count p50':>10s} {'rows':>6s} {'total':>8s}")
        print("-" * 104)

        for label, call in cases:
            durations: list[float] = []
            count_durations: list[float] = []
            cold_ms = None
            result_rows = total = None

            for attempt in range(args.repeats + 1):
                with session_scope() as session:
                    started = time.perf_counter()
                    result = call(session)
                    elapsed = (time.perf_counter() - started) * 1000.0

                if attempt == 0:
                    # Cold: first plan, first disk read. Recorded, excluded.
                    cold_ms = elapsed
                else:
                    durations.append(elapsed)

                page_obj = result if hasattr(result, "query_ms") else None
                if page_obj is not None:
                    if attempt:
                        count_durations.append(page_obj.count_ms)
                    result_rows = len(page_obj.items)
                    total = page_obj.total
                elif isinstance(result, dict):
                    result_rows = 1
                    total = result.get("documents") or result.get("chunks")

            stats = summarise(durations)
            count_stats = summarise(count_durations) if count_durations else {}
            rows.append(
                {
                    "query": label,
                    "cold_ms": round(cold_ms or 0.0, 3),
                    "warm": stats,
                    "count_only": count_stats,
                    "rows_returned": result_rows,
                    "total_matching": total,
                }
            )
            print(
                f"{label:38s} {cold_ms or 0:8.2f} {stats['p50_ms']:8.2f} "
                f"{stats['p95_ms']:8.2f} "
                f"{(count_stats.get('p50_ms', 0)):10.2f} "
                f"{result_rows if result_rows is not None else 0:6d} "
                f"{total if total is not None else 0:8d}"
            )

        # ------------------------------------------------- in-memory baseline
        memory_rows: list[dict] = []
        if not args.skip_memory_comparison:
            print("-" * 104)
            print("  In-memory repository, same filters (the shape the API used before)")
            print("-" * 104)
            started = time.perf_counter()
            from service.repositories.corpus import CorpusRepository
            from src.config import CONFIG
            from src.vector_store import FaissFlatStore

            store = FaissFlatStore.load(CONFIG)
            in_memory = CorpusRepository(
                chunks=store.chunks,
                manifest_dir=CONFIG.project_root / "data" / "manifests",
                index_dir=CONFIG.index_dir,
            )
            build_seconds = time.perf_counter() - started

            import os

            import psutil

            rss_mb = psutil.Process(os.getpid()).memory_info().rss / (1024 * 1024)
            print(f"  construction   : {build_seconds:.2f}s "
                  f"(every worker pays this at startup)")
            print(f"  process RSS    : {rss_mb:,.0f} MB with the metadata resident")

            memory_cases = [
                (
                    "list page 1 (no filter)",
                    lambda: in_memory.list_documents(page=1, page_size=25),
                ),
                (
                    f"filter tier={busiest_tier}",
                    lambda: in_memory.list_documents(
                        page=1, page_size=25, tier=busiest_tier
                    ),
                ),
                (
                    "list last page (deep offset)",
                    lambda: in_memory.list_documents(
                        page=max(1, document_count // 25), page_size=25
                    ),
                ),
            ]
            for label, call in memory_cases:
                durations = []
                for attempt in range(args.repeats + 1):
                    started = time.perf_counter()
                    try:
                        call()
                    except Exception as exc:
                        print(f"  {label:36s} not comparable: {exc}")
                        durations = []
                        break
                    elapsed = (time.perf_counter() - started) * 1000.0
                    if attempt:
                        durations.append(elapsed)
                if durations:
                    stats = summarise(durations)
                    memory_rows.append({"query": label, "warm": stats})
                    print(f"  {label:36s} p50 {stats['p50_ms']:8.3f} ms  "
                          f"p95 {stats['p95_ms']:8.3f} ms")
            memory_rows.append(
                {
                    "construction_seconds": round(build_seconds, 2),
                    "process_rss_mb": round(rss_mb, 1),
                }
            )

        payload = {
            "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
            "dialect": dialect,
            "index_version": index_version,
            "documents": document_count,
            "chunks": version.chunk_count,
            "repeats_per_query": args.repeats,
            "method": (
                "Each shape is run repeats+1 times. The FIRST run is reported "
                "as `cold_ms` and excluded from the percentiles: it pays for "
                "query planning and disk reads that the rest answer from the "
                "buffer cache. COUNT is timed separately from the page, "
                "because an exact count over a filtered set cannot use the "
                "index-only path the page query can, and a combined number "
                "would hide which half is slow."
            ),
            "queries": rows,
            "in_memory_comparison": memory_rows,
        }
        RESULTS.mkdir(parents=True, exist_ok=True)
        (RESULTS / "corpus_db_latency.json").write_text(
            json.dumps(payload, indent=2, default=str), encoding="utf-8"
        )
        print("-" * 104)
        print(f"  wrote {RESULTS / 'corpus_db_latency.json'}")
        print("=" * 104)
        return 0
    finally:
        dispose()


if __name__ == "__main__":
    raise SystemExit(main())
