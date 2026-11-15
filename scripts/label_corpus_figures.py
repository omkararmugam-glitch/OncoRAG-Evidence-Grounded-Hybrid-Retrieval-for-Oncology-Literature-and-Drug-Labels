"""
Task 39 Part 3: no number from a different corpus size appears unlabelled.

Appends a one-line note to every README paragraph (blank-line separated) that
carries a gate figure from an earlier corpus, saying which corpus and how many
chunks. Idempotent: a paragraph that already says `516 chunks` or `760 chunks`
is left alone, and each note carries a marker.

  * 516 chunks: the archived general-medical and legal corpus (59 documents).
    Gate figures n/7, 7 unanswerable questions, 59 answerable.
  * 760 chunks: the 23-document oncology corpus. Gate figures n/8.

Also rewrites the two reader-visible sentences outside the README that quote
the old figures (docs/reference/glossary.yml) and the dashboard run labels of
the pre-scale runs (service/repositories/evaluation.py KNOWN_RUNS labels,
strings only).
"""
import io
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
README = ROOT / "README.md"
MARK = "<!-- corpus-label -->"

FIG_516 = re.compile(r"(?<![\d./])[0-7]/7(?![\d/])|\b\d+ of (?:7|59)\b|(?<![\d./])[01]/59(?![\d/])|\b(?:43|57)%")
FIG_760 = re.compile(r"(?<![\d./])[0-8]/8(?![\d/])")

NOTE_516 = (MARK + "*Corpus label: the gate figures in this paragraph (x/7, 43%, 57%, x/59) were measured at "
            "516 chunks on the archived 59-document general-medical and legal corpus, not on the current "
            "85,328-vector index. See `evaluation/results/FINAL_REPORT.md` for the current gate figures.*")
NOTE_760 = (MARK + "*Corpus label: the gate figures in this paragraph (x/8) were measured at 760 chunks on the "
            "23-document oncology corpus, not on the current 85,328-vector index. See "
            "`evaluation/results/FINAL_REPORT.md` for the current gate figures.*")


def label_readme() -> int:
    text = README.read_text(encoding="utf-8")
    paras = text.split("\n\n")
    out, changed, in_block = [], 0, False
    for p in paras:
        if "<!-- final-run:" in p and ":begin -->" in p and ":end -->" not in p:
            in_block = True
        skip = in_block or "<!-- final-run:" in p or MARK in p or "516 chunks" in p or "760 chunks" in p
        if p.rstrip().endswith("-->") and ":end -->" in p:
            in_block = False
        if not skip and p.lstrip().startswith("#"):
            skip = True  # a heading, not a figure paragraph
        note = None
        if not skip:
            if FIG_516.search(p):
                note = NOTE_516
            elif FIG_760.search(p) and ("gate" in p.lower()):
                note = NOTE_760
        if note and "gate" in p.lower():
            p = p.rstrip("\n") + "\n\n" + note
            changed += 1
        out.append(p)
    README.write_text("\n\n".join(out), encoding="utf-8", newline="\n")
    return changed


def swap(path: Path, old: str, new: str) -> None:
    s = path.read_text(encoding="utf-8")
    if new in s:
        return
    assert s.count(old) == 1, (path.name, old[:50], s.count(old))
    path.write_text(s.replace(old, new), encoding="utf-8", newline="\n")


def main() -> int:
    n = label_readme()
    print("README paragraphs labelled:", n)
    swap(ROOT / "docs/reference/glossary.yml",
         "earlier write-ups reported 7/7, 4/7 and 3/7 for what were different\n      measurements of these two layers,",
         "earlier write-ups reported 7/7, 4/7 and 3/7 (measured at 516 chunks, on the archived\n      corpus, not on the current index) for what were different\n      measurements of these two layers,")
    ev = ROOT / "service/repositories/evaluation.py"
    swap(ev, '"Pre-scale oncology evaluation (multi-factor and refusal)"',
         '"Pre-scale oncology evaluation, 23 documents, 760 chunks (multi-factor and refusal)"')
    swap(ev, '"Archived corpus: method, chunking and top-k experiments"',
         '"Archived corpus (59 documents, 516 chunks): method, chunking and top-k experiments"')
    swap(ev, '"Archived corpus: RRF-k, convex alpha and pool-size sweeps"',
         '"Archived corpus (59 documents, 516 chunks): RRF-k, convex alpha and pool-size sweeps"')
    swap(ev, '"Index build cost for the 24-document pre-scale corpus"',
         '"Index build cost for the 24-document pre-scale corpus"')
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
