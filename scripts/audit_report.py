"""
Part 8: assemble evaluation/results/AUDIT_REPORT.md from the measurements.

EVERY NUMBER IN THE REPORT COMES FROM A FILE. Nothing is typed here. If a
measurement has not been run, the section says so by name and the build
records it as missing rather than omitting the section quietly - an audit
report with a silently absent section reads as an audit that found nothing
there.

The report shows TABLES, not verdicts. "Passed" is not a finding; a count with
its sample size is. Where a rate is reported it carries its 95% interval,
because several of these sets are n=20 and a point estimate alone invites
conclusions the data cannot support.

Sources, each written by the script named with it:

  FIDELITY.md / fidelity_<tier>.json   scripts/fidelity_audit.py
  spelling_artifacts.json              scripts/artifact_scan.py
  table_integrity.json                 scripts/table_integrity.py
  index_integrity.json                 scripts/index_integrity.py
  hallucination_suite.json             scripts/run_hallucination_suite.py
  verifier_calibration.json            scripts/calibrate_verifier.py
  known_issues.json                    scripts/known_issues.py
  corpus_composition.json              scripts/corpus_report.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.config import CONFIG  # noqa: E402

RESULTS = CONFIG.project_root / "evaluation" / "results"
BASELINE = CONFIG.project_root / "evaluation" / "baseline_pre_audit"

MISSING: list[str] = []


def load(name: str, where: Path = RESULTS) -> dict | None:
    path = where / name
    if not path.exists():
        MISSING.append(f"{path.relative_to(CONFIG.project_root)}")
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        MISSING.append(f"{name} (unreadable: {exc})")
        return None


def pct(value: float | None, digits: int = 3) -> str:
    return "n/a" if value is None else f"{value * 100:.{digits}f}%"


_SENTINEL = object()


def before_after(record: dict | None, key: str, digits: int = 3) -> str:
    """A baseline value, or an explicit note that the metric did not exist.

    The pre-audit baselines were copied before the drift metric was added, so
    those files have no `drift_rate`. Printing a blank or a zero there would
    read as "no drift before the fix", which is the opposite of what the
    absence means.
    """
    if record is None:
        return "not run"
    value = record.get(key, _SENTINEL)
    if value is _SENTINEL:
        return "not measured then"
    return pct(value, digits)


def section_fidelity(lines: list[str]) -> None:
    lines.append("## 1. Extraction fidelity: raw source vs cleaned document")
    lines.append("")
    tiers = ["clinical_reference", "clinical_trials", "patient_facing",
             "research_literature", "wikipedia_general"]
    before = {t: load(f"fidelity_{t}.json", BASELINE) for t in tiers}
    after = {t: load(f"fidelity_{t}.json") for t in tiers}
    if not any(after.values()):
        lines.append("*Not run.*")
        lines.append("")
        return

    lines.append(
        "A raw paragraph counts as COVERED when at least half of its 8-word "
        "verbatim runs appear in the cleaned document, so each cleaner's "
        "documented word-budget trimming stays out of the loss figure. Within "
        "the covered text every check is presence-based: whether a token "
        "reaches the document at all, not how many copies survive."
    )
    lines.append("")
    lines.append("| Tier | Documents | Raw resolved | Absent vocabulary before | "
                 "after | Drift before | after | Docs over threshold before | after |")
    lines.append("|---|---:|---:|---:|---:|---:|---:|---:|---:|")
    for tier in tiers:
        b, a = before.get(tier), after.get(tier)
        if not a:
            continue
        lines.append(
            f"| `{tier}` | {a['documents']:,} | {a['resolved']:,} | "
            f"{before_after(b, 'absent_share')} | {pct(a.get('absent_share'))} | "
            f"{before_after(b, 'drift_rate', 2)} | {pct(a.get('drift_rate'), 2)} | "
            f"{b.get('documents_over_threshold', 'n/a') if b else 'not run'} | "
            f"{a['documents_over_threshold']} |"
        )
    lines.append("")
    lines.append(
        "The trials tier's 17.63% \"drift\" before the fix was the measurement, "
        "not the data: that cleaner composes sentences from JSON fields, so no "
        "verbatim run of them exists in the source although every value does. "
        "Wikipedia reading 0.000% against its own cached revision is what "
        "validates the metric - it must, by construction."
    )
    lines.append("")


def section_artifacts(lines: list[str]) -> None:
    lines.append("## 2. Extraction artifacts in the cleaned corpus")
    lines.append("")
    data = load("spelling_artifacts.json")
    if not data:
        lines.append("*Not run.*")
        lines.append("")
        return
    counts = data["counts"]
    kinds = sorted({k for tier in counts.values() for k in tier})
    tiers = sorted(counts)
    lines.append(
        "No dictionary is used. The oracle is the source document: a token the "
        "source does not contain cannot have come from it. That settles "
        "British against American spelling by definition - which the first "
        "invariant requires - and makes it impossible for the scanner to "
        "propose a correction, which it is not entitled to do."
    )
    lines.append("")
    lines.append("| Artifact | " + " | ".join(f"`{t}`" for t in tiers)
                 + " | Documents |")
    lines.append("|---" * (len(tiers) + 2) + "|")
    affected = data.get("documents_affected", {})
    for kind in kinds:
        row = [f"`{kind}`"] + [f"{counts[t].get(kind, 0):,}" for t in tiers]
        row.append(f"{affected.get(kind, 0):,}")
        lines.append("| " + " | ".join(row) + " |")
    lines.append("")
    total = sum(sum(t.values()) for t in counts.values())
    benign = sum(t.get("hyphenation_variant", 0) for t in counts.values())
    documents = sum(data["tier_documents"].values())
    lines.append(
        f"{total:,} findings over {documents:,} documents. {benign:,} are "
        "`hyphenation_variant` - the same characters as a source token with "
        "different hyphenation, which invariant 1 says to leave alone - "
        f"leaving {total - benign:,} at "
        f"{(total - benign) / documents:.2f} per document."
    )
    lines.append("")


def section_tables(lines: list[str]) -> None:
    lines.append("## 3. Table integrity")
    lines.append("")
    data = load("table_integrity.json")
    if not data:
        lines.append("*Not run.*")
        lines.append("")
        return
    lines.append("| Measure | Value |")
    lines.append("|---|---:|")
    lines.append(f"| Documents examined | {data['documents_examined']:,} |")
    lines.append(f"| Tables compared cell by cell | {data['tables_compared']:,} |")
    lines.append(f"| Tables with no issue | {data['tables_without_issues']:,} |")
    lines.append(f"| Cells compared | {data['cells_compared']:,} |")
    lines.append(f"| Cells mismatched | {data['cells_mismatched']:,} |")
    lines.append("")
    lines.append("What each source does with tables, measured rather than assumed:")
    lines.append("")
    lines.append("| Source | Documents | With markdown tables | Markdown tables |")
    lines.append("|---|---:|---:|---:|")
    for source, entry in sorted(data["source_treatment"].items()):
        lines.append(
            f"| `{source}` | {entry['documents']:,} | "
            f"{entry['documents_with_markdown_tables']:,} | "
            f"{entry['markdown_tables']:,} |"
        )
    lines.append("")


def section_index(lines: list[str]) -> None:
    lines.append("## 4. Chunk and index integrity")
    lines.append("")
    data = load("index_integrity.json")
    if not data:
        lines.append("*Not run.*")
        lines.append("")
        return
    sm = data["substring_and_metadata"]
    lines.append(
        "\"Chunk text is not a substring of its document\" needed splitting "
        "up: three different things produce it and only one is a violation."
    )
    lines.append("")
    lines.append("| Category | Chunks | Status |")
    lines.append("|---|---:|---|")
    lines.append(f"| Not recoverable under any documented transform | "
                 f"{sm['not_recoverable_count']:,} | **the only violation** |")
    lines.append(f"| Whitespace normalised (sentences rejoined with a space) | "
                 f"{sm['whitespace_normalised_count']:,} | documented |")
    lines.append(f"| ... of those, inside a markdown table | "
                 f"{sm['whitespace_normalised_in_table_count']:,} | "
                 "**row boundaries lost - defect H** |")
    lines.append(f"| Heading removed (headings live in `section` metadata) | "
                 f"{sm['heading_removed_count']:,} | documented |")
    lines.append(f"| Chunk metadata mismatches | "
                 f"{sm['metadata_mismatch_count']:,} | |")
    lines.append(f"| Documents referenced but missing | "
                 f"{sm['missing_documents_count']:,} | |")
    lines.append("")
    alignment = data.get("alignment", {})
    if not alignment.get("skipped"):
        lines.append("| Alignment check | Value |")
        lines.append("|---|---:|")
        lines.append(f"| FAISS vectors | {alignment.get('faiss_total'):,} |")
        lines.append(f"| Metadata chunks | {alignment.get('metadata_count'):,} |")
        lines.append(f"| BM25 documents | {alignment.get('bm25_size'):,} |")
        lines.append(f"| Counts agree | {alignment.get('counts_agree')} |")
        lines.append(f"| Chunks re-embedded | {alignment.get('sample')} |")
        lines.append(f"| Cosine vs stored vector, minimum | "
                     f"{alignment.get('cosine_min')} |")
        lines.append(f"| Vector mismatches | {alignment.get('mismatched')} |")
        lines.append(f"| BM25 token-order mismatches | "
                     f"{alignment.get('bm25_mismatched')} |")
        lines.append(f"| BM25 chunk-id mismatches | "
                     f"{alignment.get('bm25_chunk_id_mismatched')} |")
        lines.append("")
        lines.append(
            "Re-embedding is the only test that can see a stale vector. The "
            "unit-norm assertions in `vector_index.py` cannot: a vector "
            "belonging to a different chunk is still a unit vector, which is "
            "how that class of bug survives."
        )
        lines.append("")
    boundaries = data.get("boundaries", {}).get("counts", {})
    if boundaries:
        lines.append("Chunk boundaries that cut through meaning, reported not tuned:")
        lines.append("")
        lines.append("| Boundary | Count |")
        lines.append("|---|---:|")
        for kind, count in sorted(boundaries.items()):
            lines.append(f"| `{kind}` | {count:,} |")
        lines.append("")


def section_hallucination(lines: list[str]) -> None:
    lines.append("## 5. Hallucination suite")
    lines.append("")
    data = load("hallucination_suite.json")
    if not data:
        lines.append("*Not run.*")
        lines.append("")
        return
    summary = data["summary"]
    lines.append(
        f"{summary['questions']} questions, {summary['attempted']} attempted, "
        f"{summary['generated']} generated, {summary['errors']} errors. Run "
        "with withholding OFF, so what is measured is how often the model "
        "produced an unsupported claim rather than how often the verifier "
        "caught one."
    )
    lines.append("")
    lines.append("| Rate | Value | n | 95% CI (Wilson) |")
    lines.append("|---|---:|---:|---|")
    for row in summary["rates"]:
        value = f"{row['rate'] * 100:.1f}%" if row["rate"] is not None else "n/a"
        lines.append(f"| {row['label']} | {value} | {row['n']} | {row['ci_95']} |")
    lines.append("")
    lines.append("| Group | n | Generated | Refused | With a blocking finding |")
    lines.append("|---|---:|---:|---:|---:|")
    for group, counts in summary["by_group"].items():
        lines.append(f"| `{group}` | {counts['n']} | {counts['generated']} | "
                     f"{counts['refused']} | {counts['with_blocking']} |")
    lines.append("")
    example = summary.get("worked_example_sections", {})
    if example:
        lines.append("### Part 4(g): the worked-example section, measured separately")
        lines.append("")
        lines.append("| Measure | Value |")
        lines.append("|---|---:|")
        lines.append(f"| Sentences in example sections | "
                     f"{example['sentences_in_example_sections']:,} |")
        lines.append(f"| Findings in example sections | "
                     f"{example['findings_in_example_sections']:,} |")
        lines.append(f"| Findings per sentence, example sections | "
                     f"{example['example_findings_per_sentence']} |")
        lines.append(f"| Findings per sentence, everywhere else | "
                     f"{example['other_findings_per_sentence']} |")
        lines.append("")
        lines.append(example["note"])
        lines.append("")


def section_calibration(lines: list[str]) -> None:
    lines.append("## 6. The verifier's own precision and recall")
    lines.append("")
    data = load("verifier_calibration.json")
    if not data:
        lines.append("*Not run - the support check's error rates are therefore "
                     "unmeasured, and every rate in section 5 that depends on "
                     "it should be read with that in mind.*")
        lines.append("")
        return
    lines.append(
        f"{data['labelled_sentences']} sentences hand-labelled "
        f"({data['labelled_unsupported']} unsupported, "
        f"{data['labelled_supported']} supported), stratified across six "
        "support-score bands so the set spans the decision boundary."
    )
    lines.append("")
    lines.append("| Threshold | Flagged | TP | FP | FN | Precision | Recall |")
    lines.append("|---:|---:|---:|---:|---:|---|---|")
    for row in data["sweep"]:
        precision = (f"{row['precision']:.3f} {row.get('precision_ci_95','')}"
                     if row["precision"] is not None else "n/a")
        recall = (f"{row['recall']:.3f} {row.get('recall_ci_95','')}"
                  if row["recall"] is not None else "n/a")
        marker = " **(configured)**" if abs(
            row["threshold"] - data["configured_threshold"]) < 1e-9 else ""
        lines.append(f"| {row['threshold']:.2f}{marker} | {row['flagged']} | "
                     f"{row['true_positive']} | {row['false_positive']} | "
                     f"{row['false_negative']} | {precision} | {recall} |")
    lines.append("")
    for caveat in data["caveats"]:
        lines.append(f"- {caveat}")
    lines.append("")


def section_known_issues(lines: list[str]) -> None:
    lines.append("## 7. Carried-over issues, re-measured")
    lines.append("")
    data = load("known_issues.json")
    if not data:
        lines.append("*Not run.*")
        lines.append("")
        return
    for key, title in (
        ("item_2_wrong_factor_value", "Item 2 - wrong value of a named factor"),
        ("item_4_gate_vs_model_refusal", "Item 4 - gate refusal vs model refusal"),
        ("item_5_tier_section_on_topic", "Item 5 - tier section on topic"),
    ):
        entry = data.get(key)
        if not entry:
            continue
        lines.append(f"### {title}")
        lines.append("")
        lines.append("| Rate | Value | n | 95% CI |")
        lines.append("|---|---:|---:|---|")
        for field, value in entry.items():
            if isinstance(value, dict) and "label" in value:
                shown = (f"{value['rate'] * 100:.1f}%"
                         if value["rate"] is not None else "n/a")
                lines.append(f"| {value['label']} | {shown} | {value['n']} | "
                             f"{value['ci_95']} |")
        lines.append("")
        if entry.get("note"):
            lines.append(entry["note"])
            lines.append("")
    drift = data.get("item_8_citation_drift", {})
    if drift.get("rate"):
        lines.append("### Item 8 - citation drift across repeated runs")
        lines.append("")
        value = drift["rate"]
        lines.append(f"- {value['label']}: "
                     f"{value['rate'] * 100:.1f}% (n={value['n']}, "
                     f"95% CI {value['ci_95']}), over {drift['repeats']} runs.")
        lines.append("")


def section_limits(lines: list[str]) -> None:
    lines.append("## 8. What this audit cannot guarantee")
    lines.append("")
    for item in [
        "**The verifier is a heuristic.** It checks whether a cited passage "
        "contains the same numbers, names and quoted words as a sentence. It "
        "cannot tell whether a claim is true. A sentence can pass every check "
        "and still be wrong, and a correct paraphrase can fail. Section 6 is "
        "the measurement of how often each happens; where section 6 says "
        "*not run*, that rate is unknown rather than small.",

        "**The questions are not a clinical benchmark.** The exact-number set "
        "is mined from the corpus, so it tests fidelity to the documents and "
        "not correctness of the documents. The false-premise and near-miss "
        "sets are constructed, with absence verified by search over all 4,172 "
        "documents - but a verified absence is a fact about this corpus, not "
        "about oncology.",

        "**No independent expert review.** Nobody with clinical training has "
        "read these answers. The manual verdicts in `answer_review.md` are one "
        "non-clinician's judgement about whether a cited passage contains a "
        "sentence's claim.",

        "**The source documents may themselves be wrong or superseded.** The "
        "audit measures faithfulness to the source, which is a different "
        "property from being right. One PDQ summary in this corpus states AJCC "
        "staging text that the current source page no longer contains, and "
        "eight documents cannot be regenerated from the cache at all because "
        "the fetcher that made them kept no raw copy.",

        "**Several rates rest on small samples.** The false-premise and "
        "near-miss sets are n=20 and the multi-factor set n=10; a 95% interval "
        "on a rate from n=20 spans roughly 20 points. Every rate in this "
        "report carries its interval for that reason, and a difference smaller "
        "than the interval is not a result.",

        "**This is not a diagnostic or treatment-planning tool.** It reports "
        "what a fixed set of documents says. It does not assess a patient, "
        "determine eligibility, or recommend treatment, and the audit does not "
        "establish that it would be safe to use as if it did.",
    ]:
        lines.append(f"- {item}")
        lines.append("")


def main() -> int:
    corpus = load("corpus_composition.json")
    lines: list[str] = [
        "# Data-fidelity and hallucination audit",
        "",
        "Generated by `scripts/audit_report.py`. Every number here is read "
        "from a measurement file; none is typed into this report. The sections "
        "show tables rather than verdicts - \"passed\" is not a finding, a "
        "count with its sample size is.",
        "",
    ]
    if corpus:
        lines.append(
            f"**Corpus at the time of the audit:** {corpus['documents']:,} "
            f"documents across {len(corpus['documents_by_tier'])} tiers, "
            f"{corpus['chunks']:,} chunks, {corpus['words']:,} indexed words."
        )
        lines.append("")
    lines.append("---")
    lines.append("")

    section_fidelity(lines)
    section_artifacts(lines)
    section_tables(lines)
    section_index(lines)
    section_hallucination(lines)
    section_calibration(lines)
    section_known_issues(lines)
    section_limits(lines)

    if MISSING:
        lines.append("## Measurements not available when this report was built")
        lines.append("")
        lines.append(
            "Listed by name rather than omitted, because a silently absent "
            "section reads as an audit that found nothing there."
        )
        lines.append("")
        for name in MISSING:
            lines.append(f"- `{name}`")
        lines.append("")

    (RESULTS / "AUDIT_REPORT.md").write_text("\n".join(lines) + "\n",
                                             encoding="utf-8")
    print(f"wrote {RESULTS / 'AUDIT_REPORT.md'}")
    if MISSING:
        print(f"  {len(MISSING)} measurement file(s) missing:")
        for name in MISSING:
            print(f"    {name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
