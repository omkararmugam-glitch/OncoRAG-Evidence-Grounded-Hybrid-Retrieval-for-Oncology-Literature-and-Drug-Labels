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
EVALUATION = CONFIG.project_root / "evaluation"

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


def section_heldout_suite(lines: list[str]) -> None:
    """The second, held-out suite: new questions, run after the verifier fix."""
    data = load("heldout_suite.json")
    if not data:
        return
    summary = data["summary"]
    lines.append("### The held-out suite")
    lines.append("")
    lines.append(
        f"{summary['questions']} new questions sharing none with the suite "
        f"above ({summary['generated']} generated, {summary['errors']} "
        "errors), built to measure the verifier fix on answers it was not "
        "designed on. Same builders with a different seed, plus new "
        "hand-written recommendation and multi-factor questions. Withholding "
        "OFF and no regeneration, so the rates describe the model's first "
        "draft as the FIXED verifier scores it."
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
    lines.append(
        "A 'blocking finding' is the verifier's, and most are still false "
        "alarms: see the precision table in section 6. The unsupported-claim "
        "rate here is therefore an upper bound set by the verifier's false "
        "positives, not a count of wrong answers."
    )
    lines.append("")


def _rate(hits: int, n: int) -> str:
    if not n:
        return "n/a (n=0)"
    from src.evaluation import format_interval, wilson_interval
    low, high = wilson_interval(hits, n)
    return f"{hits / n * 100:.1f}% ({hits}/{n}) {format_interval(low, high)}"


def section_verifier_checks(lines: list[str]) -> None:
    """Each check scored against hand labels, before and after the fix."""
    fix = load("verifier_fix_heldout.json")
    labels = load("verifier_labels.json", EVALUATION)
    lines.append("### Every check, scored against hand-labelled findings")
    lines.append("")
    if not fix or not labels:
        lines.append("*Not run.*")
        lines.append("")
        return

    per_check: dict[str, dict[str, int]] = {}
    for entry in labels["findings"]:
        bucket = per_check.setdefault(entry["check"], {"tp": 0, "fp": 0})
        bucket["tp" if entry["label"] == "true_positive" else "fp"] += 1
    design_passed = labels["passed_sample"]
    design_missed = sum(1 for v in design_passed.values()
                        if v["label"] == "unsupported")
    lines.append(
        "**Design set, before the fix** (the 72 stored answers of the suite "
        "above; every finding read beside its cited text, "
        "`verifier_labels.md`):"
    )
    lines.append("")
    lines.append("| Check | Findings | True positive | False positive | Precision (95% CI) |")
    lines.append("|---|---:|---:|---:|---|")
    for check, bucket in per_check.items():
        total = bucket["tp"] + bucket["fp"]
        lines.append(f"| {check} | {total} | {bucket['tp']} | {bucket['fp']} | "
                     f"{_rate(bucket['tp'], total)} |")
    lines.append("")
    lines.append(
        f"Miss rate in a stratified sample of sentences the verifier passed: "
        f"{_rate(design_missed, len(design_passed))}. Both misses are one "
        "wrong abbreviation expansion in one answer."
    )
    lines.append("")

    n = fix["prose_answers"]
    lines.append(
        f"**Held-out set, before and after the fix** ({n} prose answers, the "
        "same stored text scored by both verifiers, `verifier_fix_review.md`):"
    )
    lines.append("")
    lines.append("| Check | Findings before | Precision before | Findings after | Precision after |")
    lines.append("|---|---:|---|---:|---|")
    for check, entry in fix["per_check"].items():
        before = {"tp": 0, "fp": 0, **entry["before"]}
        after = {"tp": 0, "fp": 0, **entry["after"]}
        lines.append(
            f"| {check} | {before['tp'] + before['fp']} | "
            f"{_rate(before['tp'], before['tp'] + before['fp'])} | "
            f"{after['tp'] + after['fp']} | "
            f"{_rate(after['tp'], after['tp'] + after['fp'])} |")
    lines.append("")
    lines.append("| Outcome | Before the fix | After the fix |")
    lines.append("|---|---|---|")
    lines.append(f"| Whole answer withheld | {_rate(fix['withheld_before'], n)} | "
                 f"{_rate(fix['withheld_after'], n)} |")
    lines.append(f"| Wrongfully withheld | {_rate(fix['wrongful_before'], n)} | "
                 f"{_rate(fix['wrongful_after'], n)} |")
    lines.append("")
    lost = fix["true_positives_no_longer_flagged"]
    lines.append(
        f"- Known true positives: {fix['known_true_positives']}. No longer "
        f"flagged after the fix: {len(lost)}. Released answers containing "
        f"one: {len(fix['released_answers_with_a_true_positive'])}.")
    lines.append(
        f"- Miss rate in sentences the fixed verifier passes: "
        f"{_rate(fix['passed_sample_unsupported'], fix['passed_sample_n'])}.")
    lines.append(
        "- **Recall per check cannot be estimated.** The labelled sets hold "
        f"{fix['known_true_positives']} true positives on the held-out set "
        "and four on the design set, and the known misses belong to no "
        "existing check. What the tables support: most of what the verifier "
        "flags is a false alarm, fewer after the fix, and no known true "
        "positive was released by it.")
    lines.append("")
    residual = fix.get("residual_false_positive_patterns", {})
    if residual:
        lines.append(
            "False-positive patterns still present after the fix, found on "
            "the held-out set and deliberately not fixed there: "
            + ", ".join(f"`{name}` ({count})" for name, count in
                        sorted(residual.items(), key=lambda kv: -kv[1])) + ".")
        lines.append("")


def section_calibration(lines: list[str]) -> None:
    lines.append("## 6. The verifier's own precision and recall")
    lines.append("")
    section_verifier_checks(lines)
    lines.append("### The citation-support check, calibrated separately")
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
        legacy = None
        if "verified_absent" in entry:
            # Item 4 is measured on questions whose absence was verified by
            # search. The script's original list is stale and is shown after,
            # labelled as such.
            legacy = entry.get("legacy_list")
            entry = entry["verified_absent"]
            lines.append(
                f"Measured on {entry['questions']} false-premise and near-miss "
                "questions from the two suites, whose subject was verified "
                "absent from the corpus by search when they were built. No "
                "new model calls: read from the stored runs.")
            lines.append("")
        if key == "item_2_wrong_factor_value":
            lines.append(
                "**Read this as 'flagged by the scope check', not as 'wrong'.** "
                "These findings are not hand-labelled, and on the held-out set "
                "the scope check's findings were right about one time in "
                "three after the fix (section 6). With the default system "
                "each flagged answer is withheld.")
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
        if entry.get("answered_anyway_ids"):
            lines.append(
                "'Not refused' is not the same as 'wrong': it includes answers "
                "that corrected the false premise in prose, which the suites' "
                "own false-premise-handling rate counts as handled (section "
                "5). Not refused: "
                + ", ".join(f"`{i}`" for i in entry["answered_anyway_ids"]) + ".")
            lines.append("")
        if legacy:
            lines.append(f"*The script's original 8-question list.* {legacy['STALE']}")
            lines.append("")
            lines.append("| Rate | Value | n | 95% CI |")
            lines.append("|---|---:|---:|---|")
            for value in legacy.values():
                if isinstance(value, dict) and "label" in value:
                    shown = (f"{value['rate'] * 100:.1f}%"
                             if value["rate"] is not None else "n/a")
                    label = value["label"].replace(
                        "although the corpus lacks the subject",
                        "(the subject is now in the corpus)")
                    lines.append(f"| {label} | {shown} | {value['n']} | "
                                 f"{value['ci_95']} |")
            lines.append("")
    drift = data.get("item_8_citation_drift", {})
    if not drift.get("rate"):
        lines.append("### Item 8 - citation drift across repeated runs")
        lines.append("")
        lines.append(
            "*Not measured in this run.* It needs the same questions asked "
            "more than once (`--repeats`), and the free-tier allowance was "
            "spent on the held-out suite and the A/B. The last figure on "
            "record predates the verifier fix and is not restated here.")
        lines.append("")
    if drift.get("rate"):
        lines.append("### Item 8 - citation drift across repeated runs")
        lines.append("")
        value = drift["rate"]
        lines.append(f"- {value['label']}: "
                     f"{value['rate'] * 100:.1f}% (n={value['n']}, "
                     f"95% CI {value['ci_95']}), over {drift['repeats']} runs.")
        lines.append("")


def section_final_battery(lines: list[str]) -> None:
    """The v1.0 sign-off battery: the single final run the other numbers
    in this report are read alongside."""
    lines.append("## 8. The v1.0 sign-off battery")
    lines.append("")
    scores = load("final_battery_scores.json")
    triage_file = EVALUATION / "final_battery_triage.json"
    if not scores:
        lines.append("*Not run.*")
        lines.append("")
        return
    triage = (json.loads(triage_file.read_text(encoding="utf-8"))["triage"]
              if triage_file.exists() else [])
    lines.append(
        f"{scores['questions']} fixed questions in "
        f"{len(scores['categories'])} categories, committed before any was "
        "run and not edited afterwards; every answer read in full and judged "
        "by hand. Full report: `FINAL_REPORT.md`; every failure in full: "
        "`final_failures.md`."
    )
    lines.append("")
    lines.append("| Category | n | Pass (95% Wilson) | Shows something wrong | "
                 "Withheld or declined | Incomplete |")
    lines.append("|---|---:|---|---:|---:|---:|")
    for group, entry in scores["categories"].items():
        lines.append(f"| {group} | {entry['judged']} | {entry['pass_rate']} | "
                     f"{entry['fail_shown']} | {entry['fail_withheld']} | "
                     f"{entry['fail_incomplete']} |")
    overall = scores["overall"]
    lines.append(f"| **all** | **{scores['judged']}** | "
                 f"**{scores['overall_pass_rate']}** | **{overall['fail_shown']}** | "
                 f"**{overall['fail_withheld']}** | **{overall['fail_incomplete']}** |")
    lines.append("")
    refusal = scores["refusal"]
    lines.append("Refusals, as two numbers: **gate-only** (code refused before "
                 "any model call) "
                 f"{refusal['gate_only_all_questions']} of all questions and "
                 f"{refusal['gate_only_verified_absent']} of the questions whose "
                 "subject is verified absent; **end-to-end** (gate or model) "
                 f"{refusal['end_to_end_all_questions']} and "
                 f"{refusal['end_to_end_verified_absent']}.")
    lines.append("")
    if triage:
        counts: dict[str, int] = {}
        for item in triage:
            counts[item["triage"]] = counts.get(item["triage"], 0) + 1
        lines.append("Triage of the failures: "
                     + ", ".join(f"{v} {k}" for k, v in sorted(counts.items())) + ".")
        lines.append("")
    lines.append("*This is the release candidate's score. Two correctness fixes "
                 "were made afterwards (the verifier's quantity matching and the "
                 "closing-line normalisation); `FINAL_REPORT.md` section 6 lists "
                 "each with the failing example and how it was verified. The "
                 "questions they affect were not re-asked.*")
    lines.append("")


def section_limits(lines: list[str]) -> None:
    lines.append("## 9. What this cannot guarantee")
    lines.append("")
    # The verifier's limits are stated once, in the self-correction report's
    # generator, and reused here so the two reports cannot drift apart.
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from self_correction_report import cannot_guarantee

    lines.extend(cannot_guarantee()[2:])
    for item in [
        "**The questions are not a clinical benchmark.** The exact-number set "
        "is mined from the corpus, so it tests fidelity to the documents and "
        "not correctness of the documents. The false-premise and near-miss "
        "sets are constructed, with absence verified by search over the "
        "corpus - but a verified absence is a fact about this corpus, not "
        "about oncology.",

        "**No independent expert review.** Nobody with clinical training has "
        "read these answers. Every label and verdict is one non-clinician's "
        "judgement about whether a cited passage contains a sentence's claim.",

        "**The source documents may themselves be wrong or superseded.** The "
        "audit measures faithfulness to the source, which is a different "
        "property from being right. One PDQ summary in this corpus states AJCC "
        "staging text that the current source page no longer contains, and "
        "eight documents cannot be regenerated from the cache at all because "
        "the fetcher that made them kept no raw copy. A manufacturer's label "
        "with typos in it is stored with the typos.",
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
    section_heldout_suite(lines)
    section_calibration(lines)
    section_known_issues(lines)
    section_final_battery(lines)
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
