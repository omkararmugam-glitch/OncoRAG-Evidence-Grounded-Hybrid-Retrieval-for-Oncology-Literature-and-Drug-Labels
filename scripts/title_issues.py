"""List every stored document title that looks incomplete (task 44, item 6).

  python scripts/title_issues.py

Writes evaluation/results/title_issues.md for the data-quality work. Titles are NEVER
changed here or at display time: the console shows the stored title with a "title may be
incomplete" marker. A title is flagged when it is cut off inside a parenthesis or
bracket, or when it repeats its own name (a run of two or more words twice, or a
parenthesis that repeats the word before it).
"""

from __future__ import annotations

import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.stdout.reconfigure(encoding="utf-8")

from src.config import CONFIG  # noqa: E402
from src.explain import title_issues  # noqa: E402
from src.source_labels import source_label  # noqa: E402

OUT = Path(CONFIG.project_root) / "evaluation" / "results" / "title_issues.md"


def main() -> int:
    chunks = json.loads(Path(CONFIG.metadata_path).read_text(encoding="utf-8"))["chunks"]
    titles: dict[str, tuple[str, str]] = {}
    for c in chunks:
        titles.setdefault(c["document_id"], (c["title"], c["source_tier"]))
    found: dict[str, list[tuple[str, str, str]]] = defaultdict(list)
    for doc_id, (title, tier) in titles.items():
        for issue in title_issues(title):
            found[issue].append((doc_id, title, source_label(None, doc_id, tier)))
    by_source = Counter((issue, label) for issue, rows in found.items() for _, _, label in rows)
    lines = ["# Stored titles that look incomplete", "",
             "Found by `scripts/title_issues.py` over every indexed document. **No title was changed**: the console shows "
             "each title exactly as stored, with a \"title may be incomplete\" marker. Fixing them belongs to the "
             "data-quality re-index, which is not approved.", "",
             f"{len(titles):,} documents checked; {len({d for rows in found.values() for d, _, _ in rows}):,} flagged.", "",
             "| Reason | Documents | By source type |", "|---|---:|---|"]
    for issue, rows in sorted(found.items()):
        mix = ", ".join(f"{label} {n}" for (i, label), n in sorted(by_source.items()) if i == issue)
        lines.append(f"| `{issue}` | {len(rows):,} | {mix} |")
    for issue, rows in sorted(found.items()):
        lines += ["", f"## `{issue}`: {len(rows):,} documents", "",
                  "| Document id | Stored title | Source type |", "|---|---|---|"]
        for doc_id, title, label in sorted(rows)[:400]:
            lines.append(f"| `{doc_id}` | {title.replace('|', '\\|')} | {label} |")
        if len(rows) > 400:
            lines.append(f"\n_{len(rows) - 400:,} more not listed; rerun the script for the full list._")
    OUT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"wrote {OUT}: {sum(len(r) for r in found.values())} flags in {len(titles):,} documents")
    for issue, rows in sorted(found.items()):
        print(f"  {issue}: {len(rows)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
