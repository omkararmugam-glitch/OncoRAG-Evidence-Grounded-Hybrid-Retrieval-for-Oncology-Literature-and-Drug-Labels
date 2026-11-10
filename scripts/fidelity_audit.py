"""
Part 1 of the audit: raw source -> cleaned document fidelity, per tier.

Runs the whole corpus (or a sample) through src/fidelity.py and writes:

    evaluation/results/fidelity_<tier>.json   per-document numbers
    evaluation/results/FIDELITY.md            the per-tier report

The three questions, in severity order, are the ones src/fidelity.py
documents: inserted or altered words first, because a cleaner inventing a word
is unconditionally a bug; then prose lost from a section the cleaner claims to
keep, attributed to the raw element it came from; then numbers, units, gene
symbols and accessions individually.

The "other" loss bucket is the one that matters. Loss attributable to a
documented removal - a citation marker, a figure label, a reference list, a
dropped Methods section - is the cleaner working as designed. Loss attributable
to nothing is a defect, and `--threshold` sets the share above which a document
is listed as one.
"""

from __future__ import annotations

import argparse
import json
import random
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.config import CONFIG  # noqa: E402
from src.fidelity import (  # noqa: E402
    TIER_SOURCES,
    audit_document,
    cleaned_documents,
    load_cleaned,
    source_of,
)

RESULTS = CONFIG.project_root / "evaluation" / "results"


def run_tier(tier: str, sample: int, threshold: float, seed: int) -> dict:
    paths = cleaned_documents([tier])
    if sample and sample < len(paths):
        random.Random(seed).shuffle(paths)
        paths = sorted(paths[:sample])

    per_document: list[dict] = []
    unresolved: list[str] = []
    by_source: Counter[str] = Counter()
    loss_totals: Counter[str] = Counter()
    inserted_tokens: Counter[str] = Counter()
    inserted_examples: dict[str, str] = {}
    quantity_examples: list[dict] = []
    code_examples: list[dict] = []
    other_examples: list[dict] = []
    worst: list[tuple[float, str]] = []

    for index, path in enumerate(paths, 1):
        result = audit_document(path)
        by_source[result.source] += 1
        if not result.resolved:
            unresolved.append(result.document)
            continue

        for bucket, count in result.loss_by_bucket.items():
            loss_totals[bucket] += count

        for finding in result.inserted:
            inserted_tokens[finding.token] += 1
            inserted_examples.setdefault(finding.token, f"{finding.document}: {finding.context}")
        for finding in result.lost_quantities[:3]:
            quantity_examples.append({
                "document": finding.document, "token": finding.token,
                "context": finding.context,
            })
        for finding in result.lost_codes[:3]:
            code_examples.append({
                "document": finding.document, "token": finding.token,
                "context": finding.context,
            })
        for finding in result.other_loss[:3]:
            other_examples.append({
                "document": finding.document, "token": finding.token,
                "context": finding.context,
            })

        worst.append((result.unexplained_share, result.document))
        per_document.append({
            "document": result.document,
            "source": result.source,
            "raw_paragraphs": result.raw_paragraphs,
            "cleaned_paragraphs": result.cleaned_paragraphs,
            "covered_paragraphs": result.aligned_paragraphs,
            "covered_words": result.aligned_raw_words,
            "covered_vocabulary": result.covered_vocabulary,
            "inserted": len(result.inserted),
            "absent_words": result.unexplained_losses,
            "absent_share": round(result.unexplained_share, 5),
            "lost_quantities": result.lost_quantity_count,
            "lost_codes": result.lost_code_count,
            "judgeable_paragraphs": result.judgeable_paragraphs,
            "drifted_paragraphs": result.unmatched_cleaned_paragraphs,
            "drift_rate": round(result.drift_rate, 5),
            "loss_by_bucket": result.loss_by_bucket,
        })
        if index % 200 == 0:
            print(f"  {tier}: {index}/{len(paths)}", flush=True)

    worst.sort(reverse=True)
    resolved = len(per_document)
    covered_words = sum(row["covered_words"] for row in per_document)
    vocabulary = sum(row["covered_vocabulary"] for row in per_document)
    absent = sum(row["absent_words"] for row in per_document)
    judgeable = sum(row["judgeable_paragraphs"] for row in per_document)
    drifted = sum(row["drifted_paragraphs"] for row in per_document)
    return {
        "tier": tier,
        "sources": dict(by_source),
        "documents": len(paths),
        "resolved": resolved,
        "unresolved": len(unresolved),
        "unresolved_examples": unresolved[:10],
        "covered_words": covered_words,
        "covered_vocabulary": vocabulary,
        "absent_words": absent,
        "absent_share": round(absent / vocabulary, 5) if vocabulary else None,
        "judgeable_paragraphs": judgeable,
        "drifted_paragraphs": drifted,
        "drift_rate": round(drifted / judgeable, 5) if judgeable else None,
        "documents_with_drift": sum(1 for r in per_document if r["drifted_paragraphs"]),
        "worst_drift": sorted(
            ({"document": r["document"], "drift_rate": r["drift_rate"]}
             for r in per_document if r["drifted_paragraphs"]),
            key=lambda row: -row["drift_rate"],
        )[:15],
        "documents_with_insertions": sum(1 for r in per_document if r["inserted"]),
        "documents_with_lost_quantities": sum(
            1 for r in per_document if r["lost_quantities"]),
        "documents_with_lost_codes": sum(
            1 for r in per_document if r["lost_codes"]),
        "documents_over_threshold": sum(
            1 for r in per_document if r["absent_share"] > threshold
        ),
        "threshold": threshold,
        "loss_by_bucket": dict(loss_totals),
        "inserted_tokens": inserted_tokens.most_common(40),
        "inserted_examples": {
            token: inserted_examples[token] for token, _ in inserted_tokens.most_common(15)
        },
        "quantity_examples": quantity_examples[:25],
        "code_examples": code_examples[:25],
        "other_examples": other_examples[:25],
        "worst_documents": [
            {"document": name, "absent_share": round(share, 5)}
            for share, name in worst[:15]
        ],
        "per_document": per_document,
    }


def write_report(reports: list[dict], path: Path) -> None:
    lines: list[str] = []
    lines.append("# Extraction fidelity: raw source vs cleaned document")
    lines.append("")
    lines.append(
        "Generated by `scripts/fidelity_audit.py`. Every number here is "
        "measured against the raw bytes in `data/cache/`, not against an "
        "expectation."
    )
    lines.append("")
    lines.append("## Coverage")
    lines.append("")
    lines.append("| Tier | Sources | Documents | Raw resolved | Unresolved |")
    lines.append("|---|---|---|---|---|")
    for report in reports:
        sources = ", ".join(f"`{name}`" for name in sorted(report["sources"]))
        lines.append(
            f"| `{report['tier']}` | {sources} | {report['documents']:,} | "
            f"{report['resolved']:,} | {report['unresolved']:,} |"
        )
    lines.append("")

    lines.append("## Vocabulary preservation over the covered source text")
    lines.append("")
    lines.append(
        "A raw paragraph is COVERED when at least half of its 8-word verbatim "
        "runs appear in the cleaned document, so each cleaner's documented "
        "word-budget trimming is out of scope rather than counted as loss. "
        "Within the covered text, every check is presence-based: the question "
        "is whether a token reaches the document at all, not how many copies "
        "of it survive."
    )
    lines.append("")
    lines.append(
        "| Tier | Covered words | Distinct words | Absent | Absent share | "
        "Docs with insertions | Docs losing a number | Docs losing a code |"
    )
    lines.append("|---|---|---|---|---|---|---|---|")
    for report in reports:
        share = (f"{report['absent_share']:.3%}"
                 if report["absent_share"] is not None else "n/a")
        lines.append(
            f"| `{report['tier']}` | {report['covered_words']:,} | "
            f"{report['covered_vocabulary']:,} | {report['absent_words']:,} | "
            f"{share} | {report['documents_with_insertions']:,} | "
            f"{report['documents_with_lost_quantities']:,} | "
            f"{report['documents_with_lost_codes']:,} |"
        )
    lines.append("")

    lines.append("## Source drift: text in the document that the source does not have")
    lines.append("")
    lines.append(
        "The reverse of coverage, and not an extraction defect: it means the "
        "document and the cached page are different versions of the same "
        "source. A paragraph counts as drifted when no eight-word run of it "
        "appears anywhere in the raw bytes. Paragraphs under three words are "
        "excluded from both sides, because \"- Anemia\" can neither be "
        "attributed to a source nor denied to it."
    )
    lines.append("")
    lines.append("| Tier | Judgeable paragraphs | Drifted | Drift rate | Documents affected |")
    lines.append("|---|---|---|---|---|")
    for report in reports:
        rate = (f"{report['drift_rate']:.2%}"
                if report["drift_rate"] is not None else "n/a")
        lines.append(
            f"| `{report['tier']}` | {report['judgeable_paragraphs']:,} | "
            f"{report['drifted_paragraphs']:,} | {rate} | "
            f"{report['documents_with_drift']:,} |"
        )
    lines.append("")

    for report in reports:
        lines.append(f"## `{report['tier']}`")
        lines.append("")
        buckets = report["loss_by_bucket"]
        if buckets:
            lines.append("Raw words by bucket:")
            lines.append("")
            lines.append("| Bucket | Words |")
            lines.append("|---|---|")
            for name, count in sorted(buckets.items(), key=lambda kv: -kv[1]):
                lines.append(f"| {name} | {count:,} |")
            lines.append("")

        if report["inserted_tokens"]:
            lines.append(
                "### Words in the cleaned text that are nowhere in the raw source"
            )
            lines.append("")
            lines.append("| Token | Documents | Example context |")
            lines.append("|---|---|---|")
            for token, count in report["inserted_tokens"][:20]:
                context = report["inserted_examples"].get(token, "").replace("|", "\\|")
                lines.append(f"| `{token}` | {count} | {context[:140]} |")
            lines.append("")
        else:
            lines.append("No inserted or altered words found.")
            lines.append("")

        for label, key in (
            ("Prose lost with no documented cause (the \"other\" bucket)", "other_examples"),
            ("Numbers and units lost from kept prose", "quantity_examples"),
            ("Gene symbols, accessions and variant names lost from kept prose", "code_examples"),
        ):
            examples = report[key]
            lines.append(f"### {label}")
            lines.append("")
            if not examples:
                lines.append("None found.")
                lines.append("")
                continue
            lines.append("| Document | Token | Raw context |")
            lines.append("|---|---|---|")
            for example in examples[:15]:
                context = example["context"].replace("|", "\\|")
                lines.append(
                    f"| {example['document']} | `{example['token']}` | {context[:150]} |"
                )
            lines.append("")

        if report["worst_documents"]:
            lines.append("### Highest unexplained loss")
            lines.append("")
            lines.append("| Document | Absent-word share |")
            lines.append("|---|---|")
            for row in report["worst_documents"][:10]:
                lines.append(f"| {row['document']} | {row['absent_share']:.3%} |")
            lines.append("")

    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tiers", nargs="*", default=sorted(TIER_SOURCES))
    parser.add_argument("--sample", type=int, default=0,
                        help="documents per tier (0 = all)")
    parser.add_argument("--threshold", type=float, default=0.01,
                        help="absent-vocabulary share above which a document is listed")
    parser.add_argument("--seed", type=int, default=20261109)
    args = parser.parse_args()

    RESULTS.mkdir(parents=True, exist_ok=True)
    reports: list[dict] = []
    for tier in args.tiers:
        print(f"auditing {tier} ...", flush=True)
        report = run_tier(tier, args.sample, args.threshold, args.seed)
        (RESULTS / f"fidelity_{tier}.json").write_text(
            json.dumps(report, indent=2), encoding="utf-8"
        )
        reports.append(report)
        print(
            f"  {tier}: resolved={report['resolved']} "
            f"absent_share={report['absent_share']} drift={report['drift_rate']} "
            f"insertions={report['documents_with_insertions']} "
            f"over_threshold={report['documents_over_threshold']}",
            flush=True,
        )

    write_report(reports, RESULTS / "FIDELITY.md")
    print(f"wrote {RESULTS / 'FIDELITY.md'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
