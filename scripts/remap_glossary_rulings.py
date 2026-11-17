"""Remap the curated chunk ids in the glossary rulings after the v1.2.1 re-index (ids shifted by one).

For each curated entry the verbatim quote is searched in the chunks of the SAME document; the entry is
moved to the chunk that contains it. A quote found nowhere stops the script (nothing is guessed)."""
import json, re, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.stdout.reconfigure(encoding="utf-8")
sq = lambda t: re.sub(r"\s+", " ", t).strip()
chunks = json.loads((ROOT / "data/indexes/chunk_metadata.json").read_text(encoding="utf-8"))["chunks"]
by_doc = {}
for c in chunks: by_doc.setdefault(c["document_id"], []).append(c)
path = ROOT / "docs/reference/glossary_clinical_rulings.json"
r = json.loads(path.read_text(encoding="utf-8"))
for term, e in r["curated"].items():
    doc = e["chunk_id"].split("::")[0]
    hit = [c["chunk_id"] for c in by_doc.get(doc, []) if sq(e["quote"]) in sq(c["text"])]
    if not hit:
        raise SystemExit(f"quote for {term!r} not found in any chunk of {doc}")
    print(term, e["chunk_id"], "->", hit[0]); e["chunk_id"] = hit[0]
path.write_text(json.dumps(r, indent=2, ensure_ascii=False), encoding="utf-8")
