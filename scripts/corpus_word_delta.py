"""Words removed and inserted by the v1.2 corpus repairs, measured on EVERY
document: the pre-data-quality backup (data/cache/documents_pre_data_quality.zip)
against the documents now on disk, as multisets of words.

  python scripts/corpus_word_delta.py

Writes evaluation/results/corpus_word_delta.json. A word counted as "inserted" is
one the repair added; the invariant is that this is zero apart from a short,
documented list (a superscript restored as a power: `10^9`, `m2` units).
"""

from __future__ import annotations

import json
import sys
import zipfile
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.config import CONFIG  # noqa: E402
from src.corpus_lint import load_docs  # noqa: E402
from src.corpus_raw import words  # noqa: E402

ZIP = Path(CONFIG.project_root) / "data" / "cache" / "documents_pre_data_quality.zip"
OUT = Path(CONFIG.project_root) / "evaluation" / "results" / "corpus_word_delta.json"


def main() -> int:
    z = zipfile.ZipFile(ZIP)
    old = {n[len("documents/"):-3]: n for n in z.namelist() if n.startswith("documents/") and n.endswith(".md")}
    docs = {d.doc_id: d for d in load_docs()}
    per_source: dict[str, dict] = defaultdict(lambda: {"documents": 0, "changed": 0, "removed": 0, "inserted": 0})
    removed_tokens: dict[str, Counter] = defaultdict(Counter)
    inserted_tokens: dict[str, Counter] = defaultdict(Counter)
    only_new = [i for i in docs if i not in old]
    only_old = [i for i in old if i not in docs]
    for doc_id, d in docs.items():
        if doc_id not in old:
            continue
        before = Counter(words(z.read(old[doc_id]).decode("utf-8")))
        after = Counter(words(d.path.read_text(encoding="utf-8")))
        rem, ins = before - after, after - before
        s = per_source[d.source]
        s["documents"] += 1
        if rem or ins:
            s["changed"] += 1
        s["removed"] += sum(rem.values())
        s["inserted"] += sum(ins.values())
        removed_tokens[d.source].update(rem)
        inserted_tokens[d.source].update(ins)
    out = {
        "documents_compared": sum(v["documents"] for v in per_source.values()),
        "only_in_new": only_new, "only_in_old": only_old,
        "per_source": per_source,
        "total_removed": sum(v["removed"] for v in per_source.values()),
        "total_inserted": sum(v["inserted"] for v in per_source.values()),
        "top_removed": {s: c.most_common(15) for s, c in removed_tokens.items() if c},
        "top_inserted": {s: c.most_common(15) for s, c in inserted_tokens.items() if c},
    }
    OUT.write_text(json.dumps(out, indent=1, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({k: v for k, v in out.items() if k not in ("top_removed", "top_inserted")}, indent=1, ensure_ascii=False)[:2400])
    print("top removed:", json.dumps(out["top_removed"], ensure_ascii=False)[:1400])
    print("top inserted:", json.dumps(out["top_inserted"], ensure_ascii=False)[:900])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
