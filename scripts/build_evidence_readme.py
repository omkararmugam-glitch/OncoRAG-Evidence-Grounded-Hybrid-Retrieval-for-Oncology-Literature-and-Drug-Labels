"""Write the README's evidence section and section-12 paragraph from the Reference page, resolved.

  python scripts/build_evidence_readme.py          # rewrite the two marked blocks in README.md
  python scripts/build_evidence_readme.py --check  # fail if README.md is out of date

The README text is the Reference page `what-is-different.large.md` with every `{{placeholder}}` resolved from its
results file, so the README cannot hold a figure the page does not. The same superlative lint runs on the source.
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.claims_lint import find_unsupported  # noqa: E402
from src.reference_data import resolve  # noqa: E402

README = ROOT / "README.md"
PAGE = ROOT / "docs" / "reference" / "what-is-different.large.md"
PLACEHOLDER = re.compile(r"\{\{\s*([a-z_]+\.[^}]+?)\s*\}\}")

SECTION_12 = """\
**This project does not claim to outperform published systems.** The comparison made in the section above is to a naive
retrieval-and-answer baseline, on this corpus only ({{corpus.documents}} documents, {{corpus.chunks}} chunks), on a
held-out question set that is partly synthetic, with every answer judged by mechanical checks that share ideas with this
system's own verifier unless a human label file says otherwise. No independent expert has reviewed any of it. A published
result on a different corpus, model or question set cannot be set beside these figures."""


def render(text: str) -> str:
    return PLACEHOLDER.sub(lambda m: resolve(m.group(1)).text, text)


def evidence_block() -> str:
    raw = PAGE.read_text(encoding="utf-8")
    body = raw.split("---", 2)[2].strip()
    bad = find_unsupported(body)
    if bad:
        raise SystemExit("unsupported claim word(s) in the evidence page: " + "; ".join(f"line {n}: {w}" for n, w, _ in bad))
    body = re.sub(r"^## (?:\d+\. )?", "### ", body, flags=re.MULTILINE)   # unnumbered: the README numbers its own sections
    head = ("## 1b. What this project does differently (and what the evidence does not show)\n\n"
            "Generated from [`docs/reference/what-is-different.large.md`](docs/reference/what-is-different.large.md); every figure is "
            "resolved from the results file named beside it. Figures measured on an earlier corpus size say so. The comparison "
            "arms are in [`evaluation/results/DIFFERENTIATION_REPORT.md`](evaluation/results/DIFFERENTIATION_REPORT.md).\n\n")
    return head + render(body)


def replace_block(text: str, tag: str, content: str, anchor: str | None = None) -> str:
    begin, end = f"<!-- {tag}:begin -->", f"<!-- {tag}:end -->"
    block = f"{begin}\n{content.strip()}\n{end}"
    if begin in text:
        return re.sub(re.escape(begin) + r".*?" + re.escape(end), lambda _m: block, text, flags=re.DOTALL)
    if anchor is None or anchor not in text:
        raise SystemExit(f"{tag}: no markers in README and no anchor to insert before")
    return text.replace(anchor, block + "\n\n" + anchor, 1)


def v13_status() -> str:
    import json

    d = json.loads((ROOT / "evaluation" / "results" / "v13_summary.json").read_text(encoding="utf-8"))

    def c(x: dict) -> str:
        return f"{x['k']}/{x['n']} ({x['rate'] * 100:.1f}%) [{x['wilson95'][0] * 100:.1f}%, {x['wilson95'][1] * 100:.1f}%]"

    s, h = d["seen_battery_rerun"], d["heldout_v13"]
    return ("> **v1.3: final close-out.** Index `" + d["index_version"] + "`, {:,} chunks. Re-run of the seen 62-question battery (not an unseen test): **".format(d["chunks"])
            + c(s["pass"]) + "** of the " + str(s["judged"]) + " answers the provider completed passed (" + str(s["run_incomplete"]) + " run incomplete, never scored as passes). "
            "New partly-synthetic held-out set of 70 questions, committed before it ran: **" + c(h["pass"]) + "** of " + str(h["judged"]) + " judged (" + str(h["run_incomplete"]) + " run incomplete). "
            "Synthetic chunk-grounded set (retrieval only, model-written questions): source chunk in the top 5 for " + d["synthetic_chunk_hit_at_5"] + ". "
            "One reader judged everything; the answers passed on a mechanical rule were not individually read. "
            "Every item of the close-out with its status and evidence: [`CLOSEOUT_REPORT.md`](evaluation/results/CLOSEOUT_REPORT.md). Details, the twelve limitations and the failures in full: [`STAGE_E_REPORT.md`](evaluation/results/STAGE_E_REPORT.md), "
            "[`FINAL_REPORT.md`](evaluation/results/FINAL_REPORT.md), [`DIFFERENTIATION_REPORT.md`](evaluation/results/DIFFERENTIATION_REPORT.md).")


def build() -> str:
    text = README.read_text(encoding="utf-8")
    nl = "\r\n" if "\r\n" in text else "\n"
    text = text.replace("\r\n", "\n")
    text = replace_block(text, "v13-status", v13_status(), anchor="<!-- v121:status:begin -->")
    text = replace_block(text, "diff-evidence", evidence_block(), anchor="## 2. Architecture")
    text = replace_block(text, "diff-s12", render(SECTION_12), anchor="This project is not a research contribution and does not claim to outperform")
    return text.replace("\n", nl)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args()
    new = build()
    current = README.read_text(encoding="utf-8")
    if args.check:
        if new != current:
            print("README.md is out of date: run python scripts/build_evidence_readme.py")
            return 1
        print("README evidence blocks are current")
        return 0
    README.write_text(new, encoding="utf-8", newline="")
    print("wrote README.md evidence blocks")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
