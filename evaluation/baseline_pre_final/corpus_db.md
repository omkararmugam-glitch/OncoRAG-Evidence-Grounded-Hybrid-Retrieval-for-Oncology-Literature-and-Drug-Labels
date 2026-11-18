# Corpus projection: query latency at 4,000+ documents

Generated 2026-11-09 19:45 from `corpus_db_latency.json`.

- **4,167 documents**, **85,153 chunks**, index version `5ebca85c362e1f9a`
- postgresql, 25 warm repeats per query shape
- Measured on a developer laptop, against Postgres 16.15 in Docker on the same machine, so every figure includes a loopback round trip

## Method

Each shape is run repeats+1 times. The FIRST run is reported as `cold_ms` and excluded from the percentiles: it pays for query planning and disk reads that the rest answer from the buffer cache. COUNT is timed separately from the page, because an exact count over a filtered set cannot use the index-only path the page query can, and a combined number would hide which half is slow.

---

## Query latency

| Query shape | Cold ms | p50 ms | p95 ms | COUNT p50 ms | Rows | Matching |
|---|---:|---:|---:|---:|---:|---:|
| list page 1 (no filter) | 5.59 | 2.98 | 3.75 | 1.89 | 25 | 4167 |
| list page 10 | 2.92 | 2.99 | 3.31 | 1.89 | 25 | 4167 |
| list last page (deep offset) | 10.43 | 9.40 | 10.06 | 1.92 | 25 | 4167 |
| list page 1, page_size=100 | 3.35 | 3.50 | 4.58 | 1.91 | 100 | 4167 |
| filter tier=clinical_trials | 4.06 | 3.10 | 4.43 | 1.86 | 25 | 1400 |
| filter cancer_type=general | 4.11 | 2.98 | 3.28 | 1.80 | 25 | 473 |
| filter license | 4.31 | 2.98 | 3.42 | 1.88 | 25 | 2181 |
| filter tier+cancer_type (combined) | 4.91 | 3.48 | 3.92 | 2.07 | 25 | 124 |
| title search 'breast cancer' | 5.29 | 3.20 | 4.30 | 1.93 | 25 | 139 |
| title search 'treatment'  (broad) | 3.51 | 3.13 | 3.73 | 1.89 | 25 | 453 |
| title search + tier filter | 5.18 | 3.58 | 4.76 | 2.02 | 25 | 503 |
| document detail (with sections) | 6.20 | 3.56 | 4.99 | 0.00 | 1 | 73 |
| chunk page for the fattest document | 4.50 | 3.06 | 3.61 | 1.84 | 25 | 73 |
| facets (4 grouped queries) | 6.63 | 5.58 | 6.63 | 0.00 | 1 | — |
| corpus stats: SQL aggregate | 28.53 | 25.76 | 32.51 | 0.00 | 1 | 4167 |
| corpus stats: precomputed row | 4.22 | 2.55 | 3.12 | 0.00 | 1 | 4167 |

Slowest shape: **corpus stats: SQL aggregate** at 32.51 ms p95. Every shape is within the 50 ms a page load can absorb without being noticed, with the deepest page (list last page (deep offset)) the worst of the listing queries at 10.06 ms.

## What the numbers say

### Precomputing the stats aggregate was worth a column

`/corpus/stats` needs chunk counts per tier, which means joining 85,153 chunk rows to `document`. Computed on demand that is **25.76 ms p50**; read from the row the loader precomputes it into, **2.55 ms** - about 10x faster, and the slowest query on the page becomes one of the fastest.

Storing a derived value normally invites the copies to disagree. It cannot here: the row is keyed by index version, the loader is its only writer, and the value is immutable for the life of the key. A new build gets a new version and a new row.

### OFFSET pagination degrades with depth, as it must

Page 1 is 2.98 ms; the last page of 4,167 documents is 9.40 ms - about 3.2x. `OFFSET n` makes the database walk and discard n rows, so the cost grows with the page number rather than the page size.

Left as OFFSET deliberately. Keyset pagination (`WHERE (tier, id) > (?, ?)`) is flat in depth, and it cannot express "jump to page 137" - which is what the Corpus page's pager offers. At 10.06 ms for the worst case the trade is not worth making; at ten times the corpus it would be, and the index that makes it cheap (`ix_document_tier_id`) is already there.

### COUNT is about half the cost of a page, and is reported separately

Across the shapes that paginate, the exact `COUNT(*)` runs at 1.80-2.07 ms p50 against 2.98-9.40 ms for the page itself. It is timed separately because it cannot use the index-only path the page query can, and because server-side pagination is only an improvement if the count is affordable too. A single combined figure would hide which half to fix.

### The in-memory reader is faster per query, and that is the honest headline

| Query | Postgres p50 | In-memory p50 |
|---|---:|---:|
| list page 1 (no filter) | 2.98 ms | 1.634 ms |
| filter tier=clinical_trials | 3.10 ms | 0.626 ms |
| list last page (deep offset) | 9.40 ms | 1.632 ms |

The in-memory repository answers these in under 2 ms because 4,167 documents fit comfortably in RAM and there is no round trip. What it costs is **589 MB resident in every worker** and **1.5 s of startup**, both paid per process.

So the projection is not a speed optimisation and is not presented as one. What it buys:

- **Memory that does not grow with the corpus.** The web process holds one page of rows instead of the whole metadata file.
- **Startup that does not grow with the corpus.** A container becomes ready without parsing 220 MB of JSON.
- **Filtering and counting that the database can index.** The in-memory version scans a Python list for every filter; the cost of that grows with the corpus while the database's grows with the size of the page returned.

At 4,167 documents the in-memory reader wins on latency. That is the measurement, and inverting it to argue for the database would be dishonest. The database wins on the axes that scale, and the code falls back to the in-memory reader whenever the projection is absent or describes a different index version - so neither choice is load-bearing for availability.

## Index usage, from `pg_stat_user_indexes`

All four facet indexes the brief asks for are used, and the split is worth seeing because it is not what one would guess:

- the **COUNT** half of a filtered page uses the single-column facet index as an index-only scan (`Index Only Scan using ix_document_cancer_type`, `Heap Fetches: 0`, 0.107 ms);
- the **page** half uses the composite `ix_document_tier_id`, because it satisfies the `ORDER BY (tier, id)` and can filter while scanning in order.

So a single-column index that looks redundant next to the composite is doing the counting, and dropping it would halve the pagination.

`ix_document_title_gin` is used for title search: `Bitmap Index Scan on ix_document_title_gin`, 0.149 ms for the index scan and 0.795 ms for the whole statement inside Postgres. The ~3 ms this benchmark reports for the same query is therefore mostly round trip and ORM overhead, not query work - the same wall-versus-engine distinction the vector-backend report draws for Qdrant.

`ix_document_content_hash` has **0 scans** and is honestly unused: the loader bulk-reads every (id, content_hash) pair in one query rather than looking hashes up individually. It is kept because the brief's identity rule is keyed on `content_hash` and a future lookup-by-hash would want it, but it is not earning anything today.

## Reproducing

```bash
POSTGRES_PASSWORD=... docker compose up -d postgres
alembic upgrade head
python scripts/load_corpus_to_db.py            # ~13 s cold, ~0.1 s idempotent
python scripts/corpus_db_benchmark.py --repeats 25
python scripts/corpus_db_report.py
```

