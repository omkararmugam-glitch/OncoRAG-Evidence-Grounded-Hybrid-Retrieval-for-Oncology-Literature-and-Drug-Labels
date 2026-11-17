"""Stage C: store DailyMed titles as the source states them.

  python scripts/restore_source_titles.py            # dry run: report only
  python scripts/restore_source_titles.py --apply    # rewrite the H1 line of each stored label

The source is the title in DailyMed's own listing (`spls.json`, cached under data/cache/dailymed),
matched on the label's SPL set id. ONLY the first line of the document (`# title`) is rewritten;
the script asserts every other byte is unchanged and refuses a file where that does not hold.
Labels whose listing title is not in the cache keep their title (reported).
"""

from __future__ import annotations

import argparse
import glob
import gzip
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.stdout.reconfigure(encoding="utf-8")

from src.config import CONFIG  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    args = ap.parse_args()
    source = {}
    for f in glob.glob(str(ROOT / "data/cache/dailymed/*/list__*")):
        try:
            for row in json.loads(gzip.open(f).read().decode("utf-8")).get("data", []):
                source[row["setid"]] = re.sub(r"\s+", " ", row["title"]).strip()
        except Exception:
            continue
    manifest = json.loads((ROOT / "data/manifests/clinical_reference__dailymed.json").read_text(encoding="utf-8"))
    docs = [d for v in manifest.values() if isinstance(v, list) for d in v if isinstance(d, dict) and d.get("document_id")]
    changed = same = missing = 0
    for d in docs:
        path = Path(CONFIG.documents_dir) / f"{d['document_id']}.md"
        title = source.get(d.get("set_id"))
        if not title or not path.exists():
            missing += 1
            continue
        raw = path.read_bytes().decode("utf-8")
        nl = "\r\n" if "\r\n" in raw else "\n"
        first, sep, rest = raw.partition(nl)
        if not first.startswith("# "):
            missing += 1
            continue
        if first[2:] == title:
            same += 1
            continue
        new = f"# {title}{sep}{rest}"
        assert new.partition(nl)[2] == rest and new.count(nl) == raw.count(nl), path.name   # nothing but line 1 moved
        changed += 1
        if args.apply:
            path.write_bytes(new.encode("utf-8"))
    print(f"labels {len(docs)}: titles rewritten {changed}, already as source {same}, no source title or file {missing}"
          + ("" if args.apply else "  (dry run)"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
