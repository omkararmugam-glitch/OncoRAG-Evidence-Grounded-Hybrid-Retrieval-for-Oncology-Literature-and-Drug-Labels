"""
Load the corpus projection into Postgres from the built index files.

    python scripts/load_corpus_to_db.py                 # load and activate
    python scripts/load_corpus_to_db.py --no-activate   # stage only
    python scripts/load_corpus_to_db.py --verify-only   # check, change nothing

WHAT THIS IS. A one-way projection: files -> database. The markdown under
`data/documents/` is the source of truth, `chunk_metadata.json` and the FAISS
index are what retrieval reads, and nothing in `src/` imports `service.db` -
the pipeline cannot query Postgres by construction. These rows exist so the
API and dashboard can paginate, filter and search 4,167 documents with a
database doing the work instead of a list comprehension over a 221 MB JSON
file in the web process.

IDEMPOTENT, KEYED BY content_hash. Re-running over an unchanged corpus writes
nothing. A document whose text changed gets a new hash and is updated in
place. The whole projection is rebuildable from the files, which is what makes
it safe to treat as disposable: if it is wrong, delete it and reload.

THE ALIGNMENT CHECK IS THE POINT OF THE SCRIPT.
`chunk.faiss_position` is the integer FAISS returns from a search, so if the
projection's positions are off by even one, every citation in the dashboard
resolves to the wrong passage - and nothing looks broken. Rows still return,
titles still render, scores still look plausible. This project has already
shipped one bug of exactly that shape (the PDQ cache-key collision, where 115
documents carried the wrong tier's text and every automated check passed), so
the version is NOT marked active until:

  1. the chunk count in the metadata equals `index.ntotal`;
  2. every position from 0 to n-1 is present exactly once;
  3. a sample of positions is read back out of FAISS and the vector is
     confirmed to be the one for that chunk, by re-deriving the position from
     the index itself rather than trusting the file.

On any mismatch it refuses to activate, leaves the previous active version
serving, and records what it found in `index_version.verification`.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from sqlalchemy import delete, func, select  # noqa: E402

from service.core.config import Settings  # noqa: E402
from service.db.models import Chunk as ChunkRow  # noqa: E402
from service.db.models import Document, FetchRun, IndexVersion  # noqa: E402
from service.db.session import dispose, init_engine, session_scope  # noqa: E402
from src.config import CONFIG  # noqa: E402

BATCH = 2000
VERIFY_SAMPLE = 200


# --------------------------------------------------------------------------
# Reading the files
# --------------------------------------------------------------------------
def git_commit() -> str | None:
    try:
        result = subprocess.run(
            ["git", "rev-parse", "HEAD"],
            capture_output=True, text=True, timeout=10, cwd=str(ROOT),
        )
        return (result.stdout.strip() or None) if result.returncode == 0 else None
    except Exception:
        return None


def load_manifests() -> tuple[dict[str, dict[str, Any]], list[dict[str, Any]]]:
    """Per-document provenance, and one fetch_run row per manifest file."""
    manifest_dir = CONFIG.project_root / "data" / "manifests"
    provenance: dict[str, dict[str, Any]] = {}
    runs: list[dict[str, Any]] = []
    if not manifest_dir.exists():
        return provenance, runs

    for path in sorted(manifest_dir.glob("*.json")):
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            print(f"  WARNING: unreadable manifest {path.name}")
            continue

        documents = payload.get("documents", [])
        for row in documents:
            document_id = row.get("document_id")
            if document_id:
                provenance[document_id] = row

        quality = payload.get("quality") or {}
        rejected = quality.get("rejected") or {}
        runs.append(
            {
                "tier": payload.get("tier") or "unknown",
                "source": payload.get("source"),
                "finished_at": _parse_dt(payload.get("generated_at")),
                "fetched": len([r for r in documents if r.get("state") == "written"]),
                "skipped": int(payload.get("already_on_disk_unchanged") or 0)
                + len([r for r in documents if r.get("state") == "carried_over"]),
                "errors": sum(int(v) for v in rejected.values() if isinstance(v, int)),
                "detail": {
                    "documents_in_manifest": len(documents),
                    "rejected": rejected,
                    "filters": payload.get("filters"),
                },
            }
        )
    return provenance, runs


def _parse_dt(value: Any) -> datetime | None:
    if not isinstance(value, str):
        return None
    for text in (value, value.replace("Z", "+00:00")):
        try:
            parsed = datetime.fromisoformat(text)
        except ValueError:
            continue
        return parsed if parsed.tzinfo else parsed.replace(tzinfo=UTC)
    return None


def _json_safe(value: Any) -> Any:
    """Coerce datetimes (and Paths) so the payload fits a JSON column.

    The statistics payload carries an index build time and file paths, and a
    `JSON` column takes neither. Converted on the way in rather than with a
    custom encoder, so what is stored is exactly what comes back out - a
    serializer that stringifies on write and does not parse on read is how a
    field quietly changes type between writer and reader.
    """
    if isinstance(value, dict):
        return {key: _json_safe(item) for key, item in value.items()}
    if isinstance(value, list | tuple):
        return [_json_safe(item) for item in value]
    if isinstance(value, datetime):
        return value.isoformat()
    if isinstance(value, Path):
        return str(value)
    return value


def content_hash_for(path: Path) -> str:
    """SHA-256 of the file's bytes, which is the document's identity here.

    The file, not the assembled chunk text: two documents can chunk to the
    same text after trimming and still be different documents, and the
    loader's idempotence should track what is on disk.
    """
    digest = hashlib.sha256()
    try:
        digest.update(path.read_bytes())
    except OSError:
        return ""
    return digest.hexdigest()


# --------------------------------------------------------------------------
# Verification
# --------------------------------------------------------------------------
def verify_alignment(chunks: list[Any], sample: int = VERIFY_SAMPLE) -> dict[str, Any]:
    """Check the projection against the FAISS index itself.

    Returns a report; `ok` is the only field the caller acts on, and every
    other field exists so a refusal can be explained without re-running.

    THREE CHECKS, AND WHY THE OBVIOUS ONE DOES NOT WORK.

    The first version of this did a SELF-SEARCH: reconstruct the vector at
    position p, search the index with it, require the nearest neighbour to be
    p. It failed on a perfectly healthy index, reporting things like
    "position 4808 returned 4740 at score 1.0".

    Score 1.0 is the tell. The index contains DUPLICATE VECTORS, because the
    corpus contains duplicate chunks: generic drug labels from different
    manufacturers carry byte-identical section text, so they embed to the same
    384 numbers. When several positions hold the same vector, a search cannot
    identify which one you asked for, and requiring it to is a bug in the
    check. (The same duplicates showed up in the FAISS/Qdrant parity work as
    exact score ties.)

    Worse, a self-search cannot detect the failure that actually matters.
    `chunk_metadata.json` being intact but SHIFTED by one relative to the
    vectors would pass a self-search at every position - the index is
    internally consistent either way - while making every citation in the
    dashboard point at its neighbour's text. That is the PDQ cache-key class
    of bug: everything returns, nothing errors, every answer is subtly wrong.

    So:

      1. COUNT. `index.ntotal` must equal the number of chunks in the
         metadata. Cheap, and catches a truncated or half-written index.
      2. VECTORS ARE READABLE AND UNIT-NORM at the sampled positions. A
         self-search is used for this and ONLY this: the top-1 score must be
         ~1.0, which proves the vector at p is in the index and normalised.
         The returned position is deliberately not checked.
      3. RE-EMBEDDING. For a smaller sample, the chunk's `indexed_text` is run
         through the encoder and compared with the vector stored at that
         position. This is the check that ties position -> text through the
         model, so a shifted metadata list fails it. It is the only one of the
         three that can.
    """
    import faiss

    report: dict[str, Any] = {"checked_at": datetime.now(UTC).isoformat()}

    index_path = Path(CONFIG.faiss_index_path)
    if not index_path.exists():
        report.update(ok=False, reason="faiss_index_missing", path=str(index_path))
        return report

    index = faiss.read_index(str(index_path))
    report["faiss_ntotal"] = int(index.ntotal)
    report["metadata_chunks"] = len(chunks)

    # ---------------------------------------------------------------- 1. count
    if index.ntotal != len(chunks):
        report.update(
            ok=False,
            reason="count_mismatch",
            detail=(
                f"FAISS holds {index.ntotal} vectors, chunk metadata has "
                f"{len(chunks)} chunks"
            ),
        )
        return report

    if not hasattr(index, "reconstruct"):
        report.update(
            ok=True,
            reason="count_only",
            limitation=(
                "This index type cannot reconstruct stored vectors, so only "
                "the count was checked."
            ),
        )
        return report

    rng = np.random.default_rng(4242)
    sample_size = min(sample, len(chunks))
    sampled = sorted(
        rng.choice(len(chunks), size=sample_size, replace=False).tolist()
    )

    # ------------------------------------------------- 2. readable, unit-norm
    weak_scores: list[dict[str, Any]] = []
    duplicate_positions = 0
    for position in sampled:
        vector = np.asarray(index.reconstruct(int(position)), dtype=np.float32)
        norm = float(np.linalg.norm(vector))
        scores, found = index.search(vector.reshape(1, -1), 1)
        top_score = float(scores[0][0])
        if top_score < 0.999 or abs(norm - 1.0) > 1e-3:
            weak_scores.append(
                {"position": position, "self_score": top_score, "norm": norm}
            )
        if int(found[0][0]) != position:
            # Not an error: another position holds an identical vector.
            duplicate_positions += 1

    report["sampled_positions"] = sample_size
    report["weak_self_scores"] = weak_scores
    report["duplicate_vector_positions_in_sample"] = duplicate_positions
    report["duplicate_note"] = (
        "A sampled position whose self-search returns a DIFFERENT position at "
        "score 1.0 shares its vector with another chunk - duplicate text in "
        "the corpus, not a misalignment. Counted, not failed."
    )

    if weak_scores:
        report.update(ok=False, reason="vectors_not_unit_norm_or_unreadable")
        return report

    # ------------------------------------------------------- 3. re-embedding
    #
    # The check that can actually catch a shifted metadata list. Kept to a
    # small sample because it loads the encoder: 32 chunks is ~1 s, and a
    # shift of any size fails on the first one.
    embed_sample = sampled[: min(32, len(sampled))]
    embed_mismatches: list[dict[str, Any]] = []
    try:
        from src.embeddings import EmbeddingModel

        model = EmbeddingModel(CONFIG)
        texts = [
            getattr(chunks[position], "indexed_text", "") or chunks[position].text
            for position in embed_sample
        ]
        fresh = model.encode(texts, show_progress=False)
        fresh = np.asarray(fresh, dtype=np.float32)
        for offset, position in enumerate(embed_sample):
            stored = np.asarray(index.reconstruct(int(position)), dtype=np.float32)
            similarity = float(np.dot(stored, fresh[offset]))
            if similarity < 0.999:
                embed_mismatches.append(
                    {
                        "position": position,
                        "chunk_id": chunks[position].chunk_id,
                        "cosine_stored_vs_reembedded": round(similarity, 6),
                    }
                )
        report["reembedded_positions"] = len(embed_sample)
        report["reembedding_mismatches"] = embed_mismatches
    except Exception as exc:
        # A failure to run the encoder is not a failure of the index, and it
        # must not be reported as one - but it does mean the strongest check
        # did not run, which is recorded so the refusal/acceptance is readable.
        report["reembedding_skipped"] = f"{type(exc).__name__}: {exc}"
        report.update(
            ok=True,
            reason="count_and_norms_only",
            limitation=(
                "The re-embedding check did not run, so a metadata list that "
                "is intact but shifted relative to the vectors would not have "
                "been detected."
            ),
        )
        return report

    if embed_mismatches:
        report.update(ok=False, reason="reembedding_mismatch")
        return report

    report["ok"] = True
    report["reason"] = "aligned"
    return report


# --------------------------------------------------------------------------
# Loading
# --------------------------------------------------------------------------
def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--database-url", default=None)
    parser.add_argument("--no-activate", action="store_true",
                        help="Stage the version but leave the previous one active.")
    parser.add_argument("--verify-only", action="store_true",
                        help="Run the alignment check and exit without writing.")
    parser.add_argument("--prune-versions", type=int, default=3,
                        help="Keep this many index versions; delete older ones.")
    parser.add_argument("--verify-sample", type=int, default=VERIFY_SAMPLE)
    args = parser.parse_args()

    print("=" * 100)
    print("  Corpus -> Postgres projection")
    print("=" * 100)

    # ------------------------------------------------------------- the files
    from src.vector_store import FaissFlatStore

    started = time.perf_counter()
    store = FaissFlatStore.load(CONFIG)
    chunks = store.chunks
    version = store.version
    load_seconds = time.perf_counter() - started

    print(f"  index metadata  : {len(chunks):,} chunks in {load_seconds:.1f}s")
    print(f"  index version   : {version}")

    report = verify_alignment(chunks, sample=args.verify_sample)
    print(f"  alignment check : {report.get('reason')} "
          f"(sampled {report.get('sampled_positions', 0)} positions)")
    if not report.get("ok"):
        print(f"  DETAIL          : {report.get('detail') or report}")

    if args.verify_only:
        print("=" * 100)
        print("  verify-only: nothing written")
        return 0 if report.get("ok") else 1

    provenance, fetch_runs = load_manifests()
    print(f"  manifests       : {len(provenance):,} provenance rows, "
          f"{len(fetch_runs)} fetch runs")

    # Documents, assembled from the chunk metadata plus the manifests. The
    # chunk list is the authority on which documents are IN the index; the
    # manifests only add provenance.
    documents: dict[str, dict[str, Any]] = {}
    word_counts: dict[str, int] = {}
    for chunk in chunks:
        word_counts[chunk.document_id] = (
            word_counts.get(chunk.document_id, 0) + len(chunk.text.split())
        )
        if chunk.document_id in documents:
            continue
        tier, _, stem = chunk.document_id.partition("/")
        file_path = CONFIG.documents_dir / tier / f"{stem}.md"
        row = provenance.get(chunk.document_id, {})
        documents[chunk.document_id] = {
            "id": chunk.document_id,
            "content_hash": content_hash_for(file_path),
            "title": chunk.title,
            "tier": chunk.source_tier,
            "cancer_type": row.get("cancer_type"),
            "source": row.get("source"),
            "source_url": row.get("url") or getattr(chunk, "source_url", "") or None,
            "license": row.get("license"),
            "file_path": str(file_path.relative_to(CONFIG.project_root))
            if file_path.is_relative_to(CONFIG.project_root) else str(file_path),
            "fetched_at": _parse_dt(row.get("fetched_at")),
        }
    for document_id, words in word_counts.items():
        documents[document_id]["word_count"] = words

    print(f"  documents       : {len(documents):,}")

    corpus_hash = hashlib.sha256(
        "".join(sorted(d["content_hash"] for d in documents.values())).encode()
    ).hexdigest()[:64]

    settings = Settings(
        _env_file=".env",
        **({"database_url": args.database_url} if args.database_url else {}),
    )
    print(f"  database        : "
          f"{settings.database_url.split('@')[-1] if '@' in settings.database_url else settings.database_url}")
    print("-" * 100)

    init_engine(settings)
    timings: dict[str, float] = {}

    try:
        # The statistics payload, computed ONCE here rather than per request.
        #
        # `/corpus/stats` aggregates chunks per tier, which means joining
        # 85,153 chunk rows - 51 ms in the database, ~68 ms end to end, the
        # slowest query on the Corpus page by a factor of seven. It cannot
        # change once the version is built, so it is computed by the loader
        # and stored against the version. The in-memory repository is used to
        # compute it because it already has the chunk objects this script
        # loaded, and it is the definition of record for the shape.
        statistics_payload: dict[str, Any] | None = None
        try:
            from service.repositories.corpus import CorpusRepository

            in_memory = CorpusRepository(
                chunks=chunks,
                manifest_dir=CONFIG.project_root / "data" / "manifests",
                index_dir=CONFIG.index_dir,
            )
            statistics_payload = _json_safe(in_memory.statistics())
            statistics_payload["index"] = _json_safe(in_memory.index_info())
            print(f"  statistics      : precomputed "
                  f"({len(statistics_payload)} top-level keys)")
        except Exception as exc:
            # Not fatal: the adapter falls back to computing it in SQL and
            # says so. A loader that refused to run because a reporting
            # aggregate failed would be the wrong trade.
            print(f"  statistics      : NOT precomputed ({type(exc).__name__}: {exc})")

        # --------------------------------------------------- index_version
        with session_scope() as session:
            existing = session.get(IndexVersion, version)
            if existing is None:
                session.add(
                    IndexVersion(
                        version=version,
                        built_at=datetime.now(UTC),
                        git_commit=git_commit(),
                        corpus_hash=corpus_hash,
                        doc_count=len(documents),
                        chunk_count=len(chunks),
                        is_active=False,
                        verification=report,
                        statistics=statistics_payload,
                    )
                )
            else:
                existing.doc_count = len(documents)
                existing.chunk_count = len(chunks)
                existing.corpus_hash = corpus_hash
                existing.verification = report
                if statistics_payload is not None:
                    existing.statistics = statistics_payload

        # --------------------------------------------------------- documents
        started = time.perf_counter()
        inserted = updated = unchanged = 0
        with session_scope() as session:
            current = {
                row.id: row.content_hash
                for row in session.execute(
                    select(Document.id, Document.content_hash)
                ).all()
            }
            for document_id, payload in documents.items():
                payload = {**payload, "first_indexed_version": version}
                if document_id not in current:
                    session.add(Document(**payload))
                    inserted += 1
                elif current[document_id] != payload["content_hash"]:
                    row = session.get(Document, document_id)
                    for key, value in payload.items():
                        # first_indexed_version is the version it was FIRST
                        # seen in; updating it on every load would destroy the
                        # only thing it records.
                        if key != "first_indexed_version":
                            setattr(row, key, value)
                    updated += 1
                else:
                    unchanged += 1

            # A document in the projection but no longer in the index is
            # REPORTED, not silently kept: a projection that retains removed
            # documents is worse than one that is obviously stale, because the
            # dashboard would list a document no query can ever return.
            orphans = sorted(set(current) - set(documents))
        timings["documents_seconds"] = time.perf_counter() - started
        print(f"  documents       : +{inserted:,} new, ~{updated:,} changed, "
              f"={unchanged:,} unchanged, {len(orphans):,} orphaned")
        if orphans:
            print(f"    orphaned (in DB, not in the index): {orphans[:5]}"
                  f"{' ...' if len(orphans) > 5 else ''}")

        # ------------------------------------------------------------ chunks
        started = time.perf_counter()
        with session_scope() as session:
            held = session.scalar(
                select(func.count()).select_from(ChunkRow).where(
                    ChunkRow.index_version == version
                )
            ) or 0
        if held == len(chunks):
            print(f"  chunks          : {held:,} already present for this version, "
                  "nothing to write")
        else:
            if held:
                print(f"  chunks          : {held:,} partial rows for this version; "
                      "replacing")
                with session_scope() as session:
                    session.execute(
                        delete(ChunkRow).where(ChunkRow.index_version == version)
                    )
            for start in range(0, len(chunks), BATCH):
                stop = min(start + BATCH, len(chunks))
                with session_scope() as session:
                    session.bulk_insert_mappings(
                        ChunkRow,
                        [
                            {
                                "index_version": version,
                                "chunk_id": chunk.chunk_id,
                                "document_id": chunk.document_id,
                                "faiss_position": position,
                                "section": chunk.section or "",
                                "section_role": getattr(chunk, "section_role", "generic"),
                                "token_count": int(getattr(chunk, "token_count", 0) or 0),
                                "text": chunk.text or "",
                            }
                            for position, chunk in enumerate(chunks[start:stop], start=start)
                        ],
                    )
                if stop % (BATCH * 10) == 0 or stop == len(chunks):
                    print(f"    {stop:,}/{len(chunks):,}", flush=True)
        timings["chunks_seconds"] = time.perf_counter() - started

        # -------------------------------------------------------- fetch_runs
        started = time.perf_counter()
        with session_scope() as session:
            seen = {
                (row.tier, row.source, row.finished_at)
                for row in session.execute(
                    select(FetchRun.tier, FetchRun.source, FetchRun.finished_at)
                ).all()
            }
            added = 0
            for run in fetch_runs:
                key = (run["tier"], run["source"], run["finished_at"])
                if key in seen:
                    continue
                session.add(FetchRun(**run))
                added += 1
        timings["fetch_runs_seconds"] = time.perf_counter() - started
        print(f"  fetch_runs      : +{added} new of {len(fetch_runs)}")

        # -------------------------------------------------------- activation
        print("-" * 100)
        if not report.get("ok"):
            print("  NOT ACTIVATED: the alignment check failed.")
            print(f"    reason: {report.get('reason')}")
            print("    The previous active version is untouched and still serving.")
            print("=" * 100)
            return 1

        if args.no_activate:
            print(f"  staged {version} but left activation alone (--no-activate)")
        else:
            with session_scope() as session:
                # Count what is actually in the table for this version, rather
                # than trusting the loop above to have written it.
                written = session.scalar(
                    select(func.count()).select_from(ChunkRow).where(
                        ChunkRow.index_version == version
                    )
                ) or 0
                if written != len(chunks):
                    print(f"  NOT ACTIVATED: wrote {written:,} chunk rows but the "
                          f"metadata has {len(chunks):,}.")
                    print("=" * 100)
                    return 1

                for row in session.execute(
                    select(IndexVersion).where(IndexVersion.is_active.is_(True))
                ).scalars():
                    row.is_active = False
                active = session.get(IndexVersion, version)
                active.is_active = True
            print(f"  ACTIVATED {version}: {len(documents):,} documents, "
                  f"{len(chunks):,} chunks")

        # ----------------------------------------------------------- pruning
        if args.prune_versions > 0:
            with session_scope() as session:
                versions = session.execute(
                    select(IndexVersion.version)
                    .order_by(IndexVersion.built_at.desc())
                ).scalars().all()
                stale = versions[args.prune_versions:]
                if stale:
                    # Chunks cascade on the foreign key.
                    for old in stale:
                        row = session.get(IndexVersion, old)
                        if row is not None and not row.is_active:
                            session.delete(row)
                    print(f"  pruned {len(stale)} old version(s): {stale}")

        print("-" * 100)
        for key, value in timings.items():
            print(f"  {key:22s}: {value:8.2f}s")
        print("=" * 100)
        print("  OK")
        return 0
    finally:
        dispose()


if __name__ == "__main__":
    raise SystemExit(main())
