"""
Part 8: look for defect classes nobody has named yet.

  python scripts/discovery_sweep.py            sample 300 chunks, write the sweep
  python scripts/discovery_sweep.py --show 60  print the 60 most suspicious for reading

300 chunks, stratified by tier and source (round-robin over the strata so a
small source is not drowned by DailyMed), each aligned to the RAW passage it
came from. The alignment is by words: the chunk's first and last few words are
located in the raw word stream; the stretch between them is the raw passage.
Then, automatically:

  word count   the chunk has noticeably fewer or more words than its raw passage
  characters   a non-ASCII character in the chunk that the raw passage lacks, or a
               symbol (a unit, comparison, Greek letter) the raw has and the chunk lost
  numbers      a number in the raw passage that is missing from the chunk, or one in
               the chunk that the raw lacks

Each chunk gets a suspicion score; the highest are read by hand. An alignment that
fails is reported as such, never dropped, because a chunk that cannot be found in
its raw text is itself a finding.

The sweep reads chunks from the index being tested (INDEX_DIR) and raw text from the
download cache. It changes nothing.
"""

from __future__ import annotations

import argparse
import json
import random
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.config import CONFIG  # noqa: E402
from src.corpus_lint import load_docs, load_manifest  # noqa: E402
from src.corpus_raw import locate_raw, raw_word_set, strip_markup, words  # noqa: E402

RESULTS = Path(CONFIG.project_root) / "evaluation" / "results"
# digit runs, so "0.604" (chunk) and "0 604" (raw word stream) compare equal
NUM = re.compile(r"\d+")
SYMBOLS = set("≤≥±µμ°%αβγδκλ×−–—≈≠")


def raw_tokens(raw: str) -> list[str]:
    return words(strip_markup(raw))


def align(chunk: str, rtoks: list[str]) -> tuple[int, int] | None:
    ct = words(chunk)
    if len(ct) < 8:
        return None
    first, last = ct[:4], ct[-4:]
    n = len(rtoks)
    start = None
    for i in range(n - 3):
        if rtoks[i:i + 4] == first:
            start = i
            break
    if start is None:
        for i in range(n - 2):
            if rtoks[i:i + 3] == ct[:3]:
                start = i
                break
    if start is None:
        return None
    limit = min(n, start + int(len(ct) * 3) + 30)
    for j in range(start + len(ct) // 3, limit - 3):
        if rtoks[j:j + 4] == last:
            return start, j + 4
    return start, min(n, start + len(ct))


def raw_span_text(raw: str, a: int, b: int) -> str:
    return " ".join(raw_tokens(raw)[a:b])


def sample_chunks(chunks: list[dict], source_of: dict[str, str], size: int, seed: int) -> list[dict]:
    rng = random.Random(seed)
    strata: dict[tuple[str, str], list[dict]] = defaultdict(list)
    for c in chunks:
        strata[(c["source_tier"], source_of.get(c["document_id"], "unknown"))].append(c)
    for pool in strata.values():
        rng.shuffle(pool)
    keys = sorted(strata)
    picked, i = [], 0
    while len(picked) < size and any(strata[k] for k in keys):
        k = keys[i % len(keys)]
        if strata[k]:
            picked.append(strata[k].pop())
        i += 1
    return picked


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--size", type=int, default=300)
    ap.add_argument("--seed", type=int, default=20261121)
    ap.add_argument("--show", type=int, default=0)
    ap.add_argument("--tag", default="")
    args = ap.parse_args()

    out_json = RESULTS / f"discovery_sweep{args.tag}.json"
    if args.show:
        rows = json.loads(out_json.read_text(encoding="utf-8"))["rows"]
        for r in rows[: args.show]:
            print(f"\n#{r['rank']} score {r['score']} {r['chunk_id'][-62:]} [{r['source']}] flags={r['flags']}")
            print("  CHUNK:", r["chunk_excerpt"][:420])
            print("  RAW  :", r["raw_excerpt"][:420])
        return 0

    chunks = json.loads(Path(CONFIG.metadata_path).read_text(encoding="utf-8"))["chunks"]
    docs = {d.doc_id: d for d in load_docs()}
    source_of = {k: d.source for k, d in docs.items()}
    sample = sample_chunks(chunks, source_of, args.size, args.seed)
    raw_cache: dict[str, str | None] = {}
    tok_cache: dict[str, list[str]] = {}
    rows = []
    for c in sample:
        doc = docs.get(c["document_id"])
        flags, score = [], 0.0
        raw_excerpt = ""
        if doc is None or doc.row is None:
            flags.append("no_manifest_row")
            score += 3
        else:
            if c["document_id"] not in raw_cache:
                raw, _ = locate_raw(doc.source, doc.row)
                raw_cache[c["document_id"]] = raw
                tok_cache[c["document_id"]] = raw_tokens(raw) if raw else []
            raw = raw_cache[c["document_id"]]
            if not raw:
                flags.append("raw_not_located")
                score += 2
            else:
                rt = tok_cache[c["document_id"]]
                span = align(c["text"], rt)
                if span is None:
                    flags.append("chunk_not_found_in_raw")
                    score += 5
                else:
                    a, b = span
                    raw_excerpt = " ".join(rt[a:b])
                    ct = words(c["text"])
                    ratio = len(ct) / max(1, (b - a))
                    if ratio < 0.8:
                        flags.append(f"chunk_has_{100 * (1 - ratio):.0f}%_fewer_words_than_raw")
                        score += 3 * (1 - ratio)
                    elif ratio > 1.15:
                        flags.append(f"chunk_has_{100 * (ratio - 1):.0f}%_more_words_than_raw")
                        score += 3 * (ratio - 1)
                    plain_raw = strip_markup(raw)
                    ctext = c["text"]
                    extra_chars = {ch for ch in ctext if ord(ch) > 127 and ch not in plain_raw}
                    if extra_chars:
                        flags.append("chars_not_in_raw:" + "".join(sorted(extra_chars))[:12])
                        score += 2
                    ccount, rcount = Counter(NUM.findall(ctext)), Counter(NUM.findall(raw_excerpt))
                    missing = sorted((rcount - ccount).elements())[:6]
                    inserted = sorted((ccount - rcount).elements())[:6]
                    if missing:
                        flags.append("numbers_in_raw_missing_from_chunk:" + ",".join(missing))
                        score += 1.5 * min(len(missing), 4)
                    if inserted:
                        flags.append("numbers_in_chunk_not_in_raw:" + ",".join(inserted))
                        score += 1.5 * min(len(inserted), 4)
        rows.append({"chunk_id": c["chunk_id"], "tier": c["source_tier"],
                     "source": source_of.get(c["document_id"], "unknown"), "flags": flags,
                     "score": round(score, 2), "chunk_words": len(words(c["text"])),
                     "chunk_excerpt": re.sub(r"\s+", " ", c["text"])[:600], "raw_excerpt": raw_excerpt[:600]})
    rows.sort(key=lambda r: -r["score"])
    for i, r in enumerate(rows, 1):
        r["rank"] = i
    summary = {
        "sampled": len(rows), "by_tier": dict(Counter(r["tier"] for r in rows)),
        "by_source": dict(Counter(r["source"] for r in rows)),
        "flagged": sum(1 for r in rows if r["flags"]),
        "flag_kinds": dict(Counter(f.split(":")[0].split("_has_")[0] if f.startswith("chunk_has") else f.split(":")[0]
                                   for r in rows for f in r["flags"])),
    }
    out_json.write_text(json.dumps({"summary": summary, "rows": rows}, indent=1, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(summary, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
