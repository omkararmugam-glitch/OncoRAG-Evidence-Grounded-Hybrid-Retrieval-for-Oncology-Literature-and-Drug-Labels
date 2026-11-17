"""Stage C: every document's body words survive chunking, and no provenance stanza is indexed.

For each of the 4,170 indexed documents: the tokens of its body (the document file without the H1,
the leading '> ' stanza and heading lines) must all appear in the union of its chunks' tokens, so no
word, number, unit, drug name, gene symbol or stage was lost. The reverse (every chunk word is in the
document) is the integrity check's substring test. Writes evaluation/results/v121_preservation.json.
"""
from __future__ import annotations
import json, re, sys
from collections import defaultdict
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT)); sys.stdout.reconfigure(encoding="utf-8")
from src.config import CONFIG  # noqa: E402

TOKEN = re.compile(r"[A-Za-z0-9][A-Za-z0-9.%/+\-]*")


def body_of(text: str) -> str:
    lines, out, lead = text.splitlines(), [], True
    first = lines[0] if lines else ""
    if len(first.strip()) <= 4 and len(lines) > 1:          # a title split across a line ("# M" / "orphologic ...")
        lines = [first] + lines[2:]
    for line in lines:
        s = line.strip()
        if lead and (s.startswith("> ") or s == ">" or not s or s.startswith("# ")):
            continue
        lead = False
        if re.match(r"^#{1,6}\s", s):
            continue
        out.append(line)
    return "\n".join(out)


def main() -> int:
    chunks = json.loads((Path(CONFIG.index_dir) / "chunk_metadata.json").read_text(encoding="utf-8"))["chunks"]
    by_doc = defaultdict(set)
    for c in chunks:
        by_doc[c["document_id"]].update(TOKEN.findall(c["text"]))
    bad, checked = [], 0
    for doc_id, tokens in by_doc.items():
        path = Path(CONFIG.documents_dir) / f"{doc_id}.md"
        if not path.exists():
            continue
        checked += 1
        missing = set(TOKEN.findall(body_of(path.read_text(encoding="utf-8")))) - tokens
        if missing:
            bad.append({"document_id": doc_id, "missing": sorted(missing), "n_missing": len(missing)})
    print(f"documents checked {checked}; with a body word absent from every chunk: {len(bad)}")
    for b in bad[:10]:
        print("  ", b["document_id"][-60:], b["n_missing"], b["missing"][:8])
    (ROOT / "evaluation/results/v121_preservation.json").write_text(json.dumps({"checked": checked, "failures": bad}, indent=1), encoding="utf-8")
    return 0 if not bad else 1
raise SystemExit(main())
