"""
Part 1(b): do the tables survive as tables, with their rows and columns intact?

WHY THIS CHECK IS SEPARATE FROM THE WORD AUDIT. A flattened table passes a
word-preservation check perfectly - every word is still there - while meaning
something different. "Stage IIIA | T0 | N2 | M0" flattened to a sentence reads
"Stage IIIA T0 N2 M0", and the next row's "Stage IIIB | T4 | N0 | M0" runs on
after it; a reader, or a language model, can pair the wrong stage with the
wrong descriptor. That is the single most dangerous transform available to a
cleaner on this corpus, because staging and dosing are exactly what tables are
used for.

So this script rebuilds each raw HTML table as a FILLED GRID - expanding
rowspan and colspan the way a browser does - and compares it with the markdown
table in the cleaned document, cell by cell.

WHAT EACH SOURCE DOES WITH TABLES, measured rather than assumed, is printed in
the report: PDQ keeps them as markdown grids, DailyMed and Europe PMC drop them
whole, ClinicalTrials.gov has none, and Wikipedia drops them with the rest of
its wikitext tables.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.config import CONFIG  # noqa: E402
from src.fidelity import (  # noqa: E402
    cleaned_documents,
    load_cleaned,
    resolve_raw,
    source_of,
)
from src.pdq_cleaner import _TreeBuilder, inline_text  # noqa: E402

RESULTS = CONFIG.project_root / "evaluation" / "results"

def _cells_in_order(row) -> list:
    """The row's own cells, left to right.

    `find_all("td") + find_all("th")` reorders a mixed row - a row-header
    followed by data cells becomes data-then-header - which silently scrambles
    exactly the staging tables this check exists for.
    """
    return [child for child in row.children
            if not isinstance(child, str) and child.tag in ("td", "th")]


_MD_ROW_RE = re.compile(r"^\s*\|(.+)\|\s*$")
_MD_SEPARATOR_RE = re.compile(r"^\s*\|[\s:|-]+\|\s*$")


@dataclass
class Grid:
    caption: str
    rows: list[list[str]] = field(default_factory=list)
    legends: list[str] = field(default_factory=list)

    @property
    def columns(self) -> int:
        return max((len(row) for row in self.rows), default=0)


def raw_grids(payload: bytes) -> list[Grid]:
    """Every HTML table in the page, as a browser would lay it out.

    rowspan and colspan are expanded into repeated cells, which is what the
    PDQ cleaner does and what a reader sees, so a cell carried down three rows
    compares equal in all three.
    """
    builder = _TreeBuilder()
    builder.feed(payload.decode("utf-8", "replace"))
    builder.close()

    grids: list[Grid] = []
    for table in builder.root.find_all("table"):
        caption = next((inline_text(c) for c in table.find_all("caption")), "")
        layout: list[list[str | None]] = []
        pending: dict[tuple[int, int], str] = {}
        row_index = 0
        # Rows in document order, whether or not the table bothers with a
        # <thead>/<tbody> wrapper, but never from <tfoot>: that row is the
        # legend, and the cleaner lifts it out to a "Table notes:" line after
        # the table. Counting it as data put every comparison one row out.
        footnote_rows = {id(tr) for section in table.iter()
                         if section.tag == "tfoot"
                         for tr in section.find_all("tr")}
        for tr in table.find_all("tr"):
            if id(tr) not in footnote_rows:
                row: list[str | None] = []
                column = 0
                for cell in _cells_in_order(tr):
                    while (row_index, column) in pending:
                        row.append(pending.pop((row_index, column)))
                        column += 1
                    text = inline_text(cell).strip()
                    try:
                        across = max(1, int(cell.attrs.get("colspan") or 1))
                        down = max(1, int(cell.attrs.get("rowspan") or 1))
                    except (TypeError, ValueError):
                        across = down = 1
                    for offset in range(across):
                        row.append(text)
                        for extra in range(1, down):
                            pending[(row_index + extra, column + offset)] = text
                    column += across
                while (row_index, column) in pending:
                    row.append(pending.pop((row_index, column)))
                    column += 1
                layout.append(row)
                row_index += 1
        rows = [[cell or "" for cell in row] for row in layout if any(row)]
        # A colspan footnote fills the whole row with one repeated string once
        # the grid is expanded - but so does a mid-table SECTION HEADER
        # ("Tumors of the cranial and paraspinal nerves" in the WHO grades
        # table). Only a trailing run of such rows is a legend; dropping the
        # interior ones shortened the raw grid and shifted every comparison
        # after them.
        def spans_row(row: list[str]) -> bool:
            return len(row) > 1 and len(set(row)) == 1 and len(row[0]) > 40

        legends = []
        while rows and spans_row(rows[-1]):
            legends.insert(0, rows.pop()[0])
        if rows:
            grids.append(Grid(caption.strip(), rows, legends))
    return grids


def markdown_grids(text: str) -> list[Grid]:
    """Every markdown table in the cleaned document, with its bold caption."""
    grids: list[Grid] = []
    lines = text.splitlines()
    index = 0
    while index < len(lines):
        if not _MD_ROW_RE.match(lines[index]):
            index += 1
            continue
        caption = ""
        for back in range(index - 1, max(-1, index - 4), -1):
            stripped = lines[back].strip()
            if stripped.startswith("**") and stripped.endswith("**"):
                caption = stripped.strip("*").strip()
                break
        rows: list[list[str]] = []
        while index < len(lines) and _MD_ROW_RE.match(lines[index]):
            if not _MD_SEPARATOR_RE.match(lines[index]):
                body = _MD_ROW_RE.match(lines[index]).group(1)
                rows.append([cell.strip() for cell in body.split("|")])
            index += 1
        if rows:
            grids.append(Grid(caption, rows))
    return grids


def _normalise(cell: str) -> str:
    return re.sub(r"\s+", " ", cell).strip().lower()


def compare(raw: Grid, rendered: Grid, truncated: bool,
            document_text: str = "") -> dict:
    """Column count, row count and cell text, in that order of severity."""
    issues: list[str] = []

    if rendered.columns != raw.columns:
        issues.append(
            f"column count {rendered.columns} != raw {raw.columns}"
        )

    # A row shortfall is only acceptable when the document says it cut the
    # table. A row SURPLUS never is.
    if len(rendered.rows) > len(raw.rows):
        issues.append(f"row count {len(rendered.rows)} > raw {len(raw.rows)}")
    elif len(rendered.rows) < len(raw.rows) and not truncated:
        issues.append(
            f"row count {len(rendered.rows)} < raw {len(raw.rows)} with no "
            "truncation marker"
        )

    mismatched = 0
    compared = 0
    for row_index, rendered_row in enumerate(rendered.rows):
        if row_index >= len(raw.rows):
            break
        raw_row = raw.rows[row_index]
        for column, cell in enumerate(rendered_row):
            if column >= len(raw_row):
                continue
            compared += 1
            if _normalise(cell) != _normalise(raw_row[column]):
                mismatched += 1
                if mismatched <= 3:
                    issues.append(
                        f"r{row_index}c{column}: {cell!r} != raw {raw_row[column]!r}"
                    )
    for legend in raw.legends:
        head = _normalise(legend)[:60]
        if head and head not in document_text:
            issues.append(f"legend dropped: {legend[:70]!r}")
    return {
        "caption": rendered.caption or raw.caption,
        "raw_rows": len(raw.rows),
        "rendered_rows": len(rendered.rows),
        "raw_columns": raw.columns,
        "rendered_columns": rendered.columns,
        "cells_compared": compared,
        "cells_mismatched": mismatched,
        "issues": issues,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--documents", type=int, default=40,
                        help="PDQ documents to examine (they are the only tier "
                             "that keeps tables)")
    args = parser.parse_args()

    source_treatment: dict[str, dict] = {}
    comparisons: list[dict] = []
    examined = 0

    for path in cleaned_documents():
        doc = load_cleaned(path)
        source = source_of(doc)
        entry = source_treatment.setdefault(
            source, {"documents": 0, "documents_with_markdown_tables": 0,
                     "markdown_tables": 0, "raw_tables": 0}
        )
        entry["documents"] += 1

        text = path.read_text(encoding="utf-8")
        rendered = markdown_grids(text)
        if rendered:
            entry["documents_with_markdown_tables"] += 1
            entry["markdown_tables"] += len(rendered)

        if source != "pdq" or examined >= args.documents or not rendered:
            continue

        raw = resolve_raw(doc)
        if raw is None:
            continue
        grids = raw_grids(raw.payload)
        entry["raw_tables"] += len(grids)
        if not grids:
            continue

        truncated = "(table truncated)" in text
        by_caption = {_normalise(grid.caption): grid for grid in grids if grid.caption}
        for grid in rendered:
            match = by_caption.get(_normalise(grid.caption))
            if match is None:
                # Fall back to the first raw table with the same width, which
                # is how an uncaptioned table has to be identified.
                candidates = [g for g in grids if g.columns == grid.columns]
                match = candidates[0] if candidates else None
            if match is None:
                comparisons.append({
                    "document": doc.name, "caption": grid.caption,
                    "issues": ["no raw table matched this rendered table"],
                    "cells_mismatched": 0, "cells_compared": 0,
                })
                continue
            result = compare(match, grid, truncated, _normalise(text))
            result["document"] = doc.name
            comparisons.append(result)
        examined += 1

    clean = [c for c in comparisons if not c["issues"]]
    report = {
        "tables_compared": len(comparisons),
        "documents_examined": examined,
        "tables_without_issues": len(clean),
        "cells_compared": sum(c["cells_compared"] for c in comparisons),
        "cells_mismatched": sum(c["cells_mismatched"] for c in comparisons),
        "source_treatment": source_treatment,
        "comparisons": comparisons,
    }
    (RESULTS / "table_integrity.json").write_text(
        json.dumps(report, indent=2), encoding="utf-8"
    )

    print(f"documents examined : {examined}")
    print(f"tables compared    : {len(comparisons)}")
    print(f"tables clean       : {len(clean)}")
    print(f"cells compared     : {report['cells_compared']:,}")
    print(f"cells mismatched   : {report['cells_mismatched']:,}")
    print()
    for source, entry in sorted(source_treatment.items()):
        print(f"  {source:16s} docs={entry['documents']:5d} "
              f"with_md_tables={entry['documents_with_markdown_tables']:5d} "
              f"md_tables={entry['markdown_tables']:5d}")
    print()
    lines: list[str] = []
    for comparison in comparisons:
        if comparison["issues"]:
            lines.append(f"  ISSUE {comparison['document']}: {comparison['caption'][:60]}")
            for issue in comparison["issues"][:4]:
                lines.append(f"        {issue}")
    (RESULTS / "table_integrity_issues.txt").write_text(
        chr(10).join(lines) + chr(10), encoding="utf-8"
    )
    # ASCII-safe: a staging table holding U+2212 MINUS SIGN killed this script
    # on a Windows console, which would have looked like a data defect.
    print(chr(10).join(lines[:60]).encode("ascii", "replace").decode())
    print(f"full issue list: {RESULTS / 'table_integrity_issues.txt'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
