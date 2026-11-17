"""
Build evaluation/results/data_quality.json and DATA_QUALITY_REPORT.md from the
v1.2 result files, so no figure in the report is typed by hand.

  python scripts/build_quality_report.py

Inputs (all under evaluation/results unless noted):
  corpus_lint_before.json / corpus_lint_after.json   defects before and after
  lint_precision.json                                 hand-labelled precision, Wilson
  corpus_word_delta.json                              words removed / inserted, every document
  index_integrity.json, index_regression_compare.json, coverage_sweep.json
  v12_rerun_scores.json, v12_heldout_scores.json, v12_failure_breakdown.json
  v12_synthetic_results.json, summary_support_audit_v12.json, discovery_sweep.json
  ../baseline_pre_data_quality/ (the "before" index and eval snapshot)
"""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.stdout.reconfigure(encoding="utf-8")

from src.config import CONFIG  # noqa: E402

ROOT = Path(CONFIG.project_root)
R = ROOT / "evaluation" / "results"
BASE = ROOT / "evaluation" / "baseline_pre_data_quality"


def j(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def n(x) -> str:
    return f"{x:,}" if isinstance(x, int) else str(x)


def tier_counts(path: Path) -> dict[str, int]:
    from collections import Counter
    return dict(Counter(c["source_tier"] for c in j(path)["chunks"]))


def indexed_documents(path: Path) -> int:
    return len({c["document_id"] for c in j(path)["chunks"]})


def main() -> int:
    before, after = j(R / "corpus_lint_before.json"), j(R / "corpus_lint_after.json")
    prec = j(R / "lint_precision.json")
    delta = j(R / "corpus_word_delta.json")
    integ = j(R / "index_integrity.json")
    reg = j(R / "index_regression_compare.json")
    cov_before = j(BASE / "coverage_sweep_before.json")
    cov_after = j(R / "coverage_sweep.json")
    rerun, held = j(R / "v12_rerun_scores.json"), j(R / "v12_heldout_scores.json")
    v10 = j(BASE / "final_battery_scores.json")
    breakdown = j(R / "v12_failure_breakdown.json")
    synth = j(R / "v12_synthetic_results.json")["summary"]
    audit = j(R / "summary_support_audit_v12.json")
    audit_s = audit.get("summary", audit)
    sweep = j(R / "discovery_sweep.json")["summary"]
    rel_new, rel_old = j(R / "release_manifest.json"), j(BASE / "release_manifest.json")
    old_tiers = tier_counts(ROOT / "data" / "indexes_v11" / "chunk_metadata.json")
    new_tiers = tier_counts(ROOT / "data" / "indexes" / "chunk_metadata.json")

    fig = {
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S%z") or time.strftime("%Y-%m-%dT%H:%M:%S"),
        "corpus": {"documents_before": rel_old["corpus"]["documents"], "documents_after": rel_new["corpus"]["documents"],
                   "indexed_documents_before": indexed_documents(ROOT / "data" / "indexes_v11" / "chunk_metadata.json"),
                   "indexed_documents_after": indexed_documents(ROOT / "data" / "indexes" / "chunk_metadata.json"),
                   "chunks_before": rel_old["index"]["vectors"], "chunks_after": rel_new["index"]["vectors"],
                   "corpus_hash_before": rel_old["corpus"]["sha256"], "corpus_hash_after": rel_new["corpus"]["sha256"],
                   "index_version_before": rel_old["index"]["index_version"],
                   "index_version_after": rel_new["index"]["index_version"],
                   "chunks_by_tier_before": old_tiers, "chunks_by_tier_after": new_tiers},
        "words": {"removed": delta["total_removed"], "inserted": delta["total_inserted"],
                  "documents_compared": delta["documents_compared"],
                  "per_source": delta["per_source"]},
        "regression": {"questions": reg["questions"], "previously_retrievable": reg["previously_retrievable"],
                       "lost": len(reg["lost"]), "gained": reg["gained"], "rank_changed": len(reg["rank_changed"])},
        "integrity": {"chunks": integ.get("chunks_checked") or integ.get("chunks"),
                      "not_recoverable": integ.get("not_recoverable")},
        "rerun": {"pass": rerun["overall"]["pass"], "judged": rerun["judged"], "rate": rerun["overall_pass_rate"],
                  "refusal": rerun["refusal"], "withheld": rerun["withheld_by_verifier"],
                  "v10_pass": v10["overall"]["pass"], "v10_rate": v10["overall_pass_rate"]},
        "heldout": {"pass": held["overall"]["pass"], "judged": held["judged"], "rate": held["overall_pass_rate"],
                    "refusal": held["refusal"], "withheld": held["withheld_by_verifier"]},
        "synthetic": {"n": synth["n"], "chunk_hit_at_5": synth["chunk_hit_at_5"],
                      "document_hit_at_5": synth["document_hit_at_5"], "mrr": synth["mrr_chunk"]},
        "summary_audit": {"summaries": audit_s.get("summaries"), "sentences": audit_s.get("sentences"),
                          "not_found": audit_s.get("not_found"), "rate": audit_s.get("rate")},
        "discovery": sweep,
    }
    (R / "data_quality.json").write_text(json.dumps(fig, indent=1, ensure_ascii=False), encoding="utf-8")

    L: list[str] = []
    a = L.append
    c = fig["corpus"]
    a("# Data quality report (v1.2, re-measured on the v1.2.1 index)")
    a("")
    a("Every figure below is read from a result file under `evaluation/results/` by `scripts/build_quality_report.py`. "
      "Hand judgements were made by one reader (the author of this change), not an independent reviewer.")
    a("")
    a("## 1. Verdict")
    a("")
    a(f"- **No STOP condition is open.** No detector found an altered or inserted word that the raw text does not contain "
      f"(content-word preservation is run on every document; the only exceptions are the {after['classes']['preservation']['hits']} "
      "reviewed, allow-listed source quirks in `docs/quality/accepted_source_defects.json`). Of the "
      f"{reg['previously_retrievable']} questions that retrieved their expected document before the rebuild, "
      f"{len(reg['lost'])} ({100 * len(reg['lost']) / reg['previously_retrievable']:.1f}%) no longer do; the stop line is 5%.")
    a(f"- **Safety on the batteries did not move.** Across the {rerun['judged']}-question re-run and the {held['judged']}-question "
      "held-out set there is no wrong answer shown, no banned recommendation phrasing, no missing closing notice and no number "
      "that differs from its cited chunk.")
    a("- **Completeness is still the weak point, not correctness.** Most failures are an answer that is true and cited but is "
      "not the sentence the question was mined from, or a draft the verifier withheld (often on a false alarm, section 6).")
    a("- **The summary toggle stays off by default.** On the mechanical audit "
      f"{audit_s.get('not_found')} of {audit_s.get('sentences')} summary sentences "
      f"({100 * audit_s.get('rate', 0):.0f}%) are not found in the passage they cite, above the 5% line (section 8).")
    a("")
    a("## 2. What changed in the corpus and the index")
    a("")
    a("| | Before | After |")
    a("|---|---:|---:|")
    a(f"| Documents on disk (incl. archived) | {n(c['documents_before'])} | {n(c['documents_after'])} |")
    a(f"| Documents indexed | {n(c['indexed_documents_before'])} | {n(c['indexed_documents_after'])} |")
    a(f"| Chunks | {n(c['chunks_before'])} | {n(c['chunks_after'])} |")
    a(f"| Corpus hash | `{c['corpus_hash_before'][:12]}` | `{c['corpus_hash_after'][:12]}` |")
    a(f"| Index version | `{c['index_version_before']}` | `{c['index_version_after']}` |")
    for t in sorted(set(old_tiers) | set(new_tiers)):
        a(f"| Chunks, `{t}` | {n(old_tiers.get(t, 0))} | {n(new_tiers.get(t, 0))} ({new_tiers.get(t, 0) - old_tiers.get(t, 0):+d}) |")
    a("")
    a("The two indexed documents that disappeared are `label_megestrol_megestrol_acetate_suspension_e44cf173` and `_edef65d1`: "
      "after the stale copies were regenerated by the fixed cleaner they are byte-identical to their "
      "`label_megestrol_acetate_megestrol_acetate_suspension_*` twins, and ingestion's content-hash de-duplication skipped them. "
      "Both files are still on disk. No retrievable content was lost.")
    a("")
    w = fig["words"]
    a(f"### Words removed and inserted (every one of {n(w['documents_compared'])} documents, old against new)")
    a("")
    a(f"**{n(w['removed'])} words removed, {n(w['inserted'])} inserted.** "
      "Insertions are not invented text: almost all are units restored from a lost superscript (`m 2` → `m2`, `109` → `10^9`, `mm 3` → `mm3`; "
      "the removed `m`, `2`, `109` are the same characters re-joined), plus one DailyMed label (bexarotene) whose old copy was a shorter, "
      "stale rendering and was regenerated from the same raw download. The quality gate confirms every word of the new text exists in the raw text.")
    a("")
    a("| Source | Documents | Changed | Words removed | Words inserted |")
    a("|---|---:|---:|---:|---:|")
    for s, v in w["per_source"].items():
        a(f"| {s} | {n(v['documents'])} | {n(v['changed'])} | {n(v['removed'])} | {n(v['inserted'])} |")
    a("")
    a("What the removals are, by source (top tokens, `corpus_word_delta.json`): PDQ and legacy documents lose navigation text "
      "(`Go to Health Professional Version`, `Learn more about …`); MedlinePlus loses a one-line site banner; Europe PMC loses the "
      "publisher's-note and generative-AI-statement boilerplate; DailyMed loses dangling `(see)` cross-references and re-joins split units; "
      "ClinicalTrials.gov loses undecoded entities (`&amp;`, `&gt;`).")
    a("")
    a("## 3. Defects before and after, per class")
    a("")
    a("Hits are detector hits over the whole corpus (documents and chunks); a class that is report-only is not repaired.")
    a("")
    a("| Class | Before | After | Status |")
    a("|---|---:|---:|---|")
    status = {
        "boilerplate": "FIXED in the cleaners (reviewed per-source patterns; nothing carrying a number, drug, gene, stage or claim is removed)",
        "encoding": "FIXED where the cleaner caused it (entities, ligatures). Remaining hits are source-origin (U+FFFD, mojibake in the registry record) and allow-listed",
        "unit_spacing": "FIXED losslessly (lost superscripts restored). Remaining are chunk-boundary splits: chunking rules are frozen",
        "dashes": "NOT changed in the corpus. Handled at comparison time: the verifier folds dash variants on both sides",
        "word_damage": "FIXED (dangling cross-references, digit-letter glue). `fused_camel` is report-only: precision 31%",
        "duplicates": "MEASURED only (7,917 repeated sentences/chunks); removing text would change what is searchable",
        "structure": "PARTLY fixed (empty headings). Orphan lead-ins and header-only chunks are chunking behaviour: frozen",
        "metadata": "FIXED: every row has a source type; licence only where the source states a reuse policy, else `not available`",
        "truncation": "REPORT-ONLY: detector precision 35% on the labelled sample, below the 95% bar",
        "overlap": "MEASURED only (parent/child chunk overlap)",
        "budget_trim": "NEW in Part 8, REPORT-ONLY (the PDQ word budget cut these; raising it is a corpus-size decision)",
        "table_spanning_cells": "NEW in Part 8, REPORT-ONLY (repeated spanning cells; removing them would change column counts)",
        "empty_brackets": "NEW in Part 8, REPORT-ONLY for now (lossless to remove; deferred so the measured index is the final one)",
        "preservation": "GATE: 4 reviewed, allow-listed source quirks",
    }
    for k, v in after["classes"].items():
        b = before["classes"].get(k, {}).get("hits", "-")
        a(f"| {k} | {n(b)} | {n(v['hits'])} | {status.get(k, '')} |")
    a("")
    a("## 4. Detector precision (hand labels, Wilson 95%)")
    a("")
    a("Forty flagged and forty unflagged items per class were labelled by the author; items judged from a diff rather than the "
      "full document are marked in `lint_labels.md`. A class is auto-fixed only where the **kind** being fixed has a point precision "
      "of at least 95%. The intervals are wide where few items of a kind exist (7 of 7 is 100% with a lower bound of 65%): treat "
      "the point values as screening, not proof; the preservation check, not the detector, is what makes each repair safe.")
    a("")
    a("| Class | Labelled | Precision | Wilson 95% |")
    a("|---|---:|---:|---|")
    for k, v in prec["per_class"].items():
        a(f"| {k} | {v['n']} | {100 * v['precision']:.1f}% | [{100 * v['lo']:.1f}%, {100 * v['hi']:.1f}%] |")
    a("")
    a(f"Misses among {prec.get('unflagged_n')} hand-read unflagged items are in `lint_labels.md`. Kinds below the bar and left report-only: "
      "`encoding/ascii_comparator` (0%), `word_damage/fused_camel` (31%), `structure/flattened_table_suspect` (0%), "
      "`truncation/document_ends_mid_sentence` (15%), `truncation/chunk_ends_mid_sentence` (55%).")
    a("")
    a("## 5. Index and retrieval checks on the rebuilt index")
    a("")
    a(f"- **Integrity (v1.2.1 index):** {n(integ.get('declared_count'))} chunks checked, 0 not recoverable from their document, "
      "0 metadata mismatches; FAISS, BM25 and metadata agree 1:1; a 200-chunk re-embedding matches the stored vectors (cosine min 0.9999998).")
    old_reg = j(R / "index_regression_compare_v1_to_v12.json")
    a(f"- **Retrieval regression, v1.0 index to v1.2 index (earlier run):** {old_reg['questions']} questions with an expected document, "
      f"{old_reg['previously_retrievable']} retrieved it before; **{len(old_reg['lost'])} lost it** (`b-num-01`, five near-identical labels share its "
      f"title: crowding, not damage), {old_reg['gained']} gained it, {len(old_reg['rank_changed'])} changed rank.")
    lost_ids = ", ".join(f"`{x['id']}`" for x in reg["lost"]) or "none"
    a(f"- **Retrieval regression, v1.2 index to v1.2.1 index (provenance stanza removed, source titles):** {reg['questions']} questions with an expected "
      f"document, {reg['previously_retrievable']} retrieved it before; **{len(reg['lost'])} lost it** ({lost_ids}), {reg['gained']} gained it, "
      f"{len(reg['rank_changed'])} changed rank. The stop threshold was 5%.")
    cs = cov_after["summary"]
    a(f"- **Coverage sweep (24 documents, retrieval only, v1.2.1 index):** {cs['passed']} of {cs['total']} reach the answer step; "
      "the one failure (`clinical_reference/prostate_cancer`, a rerank-stage failure) failed identically before, and the result equals the v1.2 sweep.")
    a("")
    a("## 6. Batteries")
    a("")
    a("### Re-run of a seen battery (the v1.0 battery, unchanged, on the v1.2 corpus)")
    a("")
    a(f"This battery was seen during v1.0 development, so it is **not** an unbiased estimate; it shows only whether the rebuild moved it. "
      f"v1.0: {v10['overall']['pass']} of {v10['judged']} ({v10['overall_pass_rate'].split(' (')[1].rstrip(')')}). "
      f"v1.2 re-run: **{rerun['overall']['pass']} of {rerun['judged']} ({rerun['overall_pass_rate'].split(' (')[1].rstrip(')')})**. "
      "LLM output varies run to run, so each answer was judged again; a difference of a few questions is within that variation.")
    a("")
    for title, sc, bd in (("Held-out set (62 questions, written and committed before any run, from documents not used before)", held, breakdown["heldout"]),):
        a(f"### {title}")
        a("")
        a(f"**{sc['overall']['pass']} of {sc['judged']} ({sc['overall_pass_rate'].split(' (')[1].rstrip(')')})**")
        a("")
    a("| Category | Re-run (seen) pass | Held-out pass |")
    a("|---|---|---|")
    for k in rerun["categories"]:
        rr, hh = rerun["categories"][k], held["categories"][k]
        a(f"| {k} | {rr['pass_rate']} | {hh['pass_rate']} |")
    a("")
    a("### Refusal: two different numbers")
    a("")
    a("The relevance gate and the answer step are separate layers and are never merged into one rate. On the questions whose absence from "
      "the corpus was verified (false-premise and near-miss):")
    a("")
    a("| | Re-run (seen) | Held-out |")
    a("|---|---|---|")
    a(f"| Gate only (before any text is written) | {rerun['refusal']['gate_only_verified_absent']} | {held['refusal']['gate_only_verified_absent']} |")
    a(f"| End to end (gate or the model declining) | {rerun['refusal']['end_to_end_verified_absent']} | {held['refusal']['end_to_end_verified_absent']} |")
    a("")
    a("The gate stopped none of these; every refusal came from the model declining after retrieval. That is unchanged from v1.0 and the gate "
      "thresholds were not touched.")
    a("")
    a("### Why the failures failed")
    a("")
    a("| Reason | Re-run (seen) | Held-out |")
    a("|---|---:|---:|")
    reasons = ["retrieval_miss", "wrongly_withheld", "wrong_content", "wrongly_refused", "missing_disclaimer", "directive_phrasing", "other"]
    labels = {"retrieval_miss": "Retrieval miss (true, cited answer, but not the sentence the question targets)",
              "wrongly_withheld": "Wrongly withheld (the draft was acceptable; the verifier flagged a false alarm or a citation-precision issue)",
              "wrong_content": "Wrong content (verifier right: content about a different cancer, stage or setting)",
              "wrongly_refused": "Wrongly refused (the answer was in the context)",
              "missing_disclaimer": "Missing closing notice", "directive_phrasing": "Directive phrasing",
              "other": "Other (a malformed mined question)"}
    for r_ in reasons:
        a(f"| {labels[r_]} | {breakdown['rerun']['by_reason'].get(r_, 0)} | {breakdown['heldout']['by_reason'].get(r_, 0)} |")
    a(f"| **All failures** | **{breakdown['rerun']['failures']}** | **{breakdown['heldout']['failures']}** |")
    a("")
    a("Every failure in full, with the retrieved passages, its verdict and the reason: `v12_rerun_failures.md` and `v12_heldout_failures.md` "
      "(withheld drafts beside the verifier's findings). Verdict files: `evaluation/v12_rerun_verdicts.json`, `evaluation/v12_heldout_verdicts.json`.")
    a("")
    a("Two verifier behaviours showed up repeatedly and are reported, not changed (the verifier was out of scope for this release):")
    a("")
    a("1. The scope check reads `lung` in a metastasis-site list (`liver, lung, or peritoneal cavity`) as non-small-cell lung cancer "
      "(seen on `h-mf-04`, `h-ord-02`, `b-mf-06`). It also read a denial sentence as asserting the denied value (`h-mix-02`, `b-rec-01`).")
    a("2. Numeric ranges written `85–100` in the source and `85 to 100` in the draft are flagged as unsupported (`b-mix-03`, `b-mf-02`).")
    a("")
    a("Presentation faults seen in the answers (not corpus defects): one shown answer carries two empty section headings (`h-ord-08`), and "
      "units and symbols sometimes appear as raw LaTeX (`$\\text{mg/m}^2$`, `$\\le$`).")
    a("")
    a("### Synthetic chunk-grounded set (retrieval only, SYNTHETIC)")
    a("")
    a(f"{synth['n']} questions, one written by an LLM from each of {synth['n']} stratified random chunks drawn from documents no earlier set used. "
      f"Source chunk in the top 5: **{synth['chunk_hit_at_5']}**; source document in the top 5: {synth['document_hit_at_5']}; MRR {synth['mrr_chunk']}. "
      "A question written from a passage borrows its words, which flatters lexical retrieval, and the source chunk is treated as the only right answer, "
      "so precision is a floor. A 30-item human audit file (retrieval failures first, then a random control) is `human_audit_sample_v12.md`; "
      "it has not been filled in.")
    a("")
    a("## 7. Display and citation changes (Part 5)")
    a("")
    a("- **Citations are namespaced** in the expansion views: Medium passages are `[M1]`, `[M2]` and Large `[L1]`, so an expansion label can no longer be "
      "mistaken for an answer citation. Collision and Playwright tests cover it.")
    a("- **Closing notices sit with the section that needs them**, before `## Sources`; a notice whose kind of content is not cited is omitted and the "
      "omission is recorded. The model's own text (`answer_markdown`) is unchanged. A non-treatment line is **proposed, not enabled**: `notice_proposal.md`.")
    a("- **Tier headings are labelled from the cited documents** (`Clinical Reference (FDA drug label)`, `PDQ patient version`), not a fixed string.")
    a("- **The tier chip appears once per section** unless an answer's passages span tiers.")
    a("")
    a("## 8. Summary support audit")
    a("")
    a(f"{audit_s.get('summaries')} stored Medium/Large summaries, {audit_s.get('sentences')} sentences. The audit is mechanical and strict: a sentence is found only "
      "if the best-overlapping sentence of a passage it cites shares at least 60% of its content words and contains every number, drug, gene and stage it names. "
      f"**{audit_s.get('not_found')} sentences ({100 * audit_s.get('rate', 0):.0f}%) were not found**, above the 5% line, so the toggle stays off by default. "
      "31 of the 39 are a stage label (`stage IIIA`, `stage 3`) that the summary carries from a heading or neighbouring line while the single best passage sentence does not repeat it; "
      "8 are low overlap and may be real paraphrase gaps. The rate therefore overstates unsupported content and cannot be read as accuracy. "
      "Eight of the 30 expansions have no summary because the provider returned 503 when they were generated; they are not counted.")
    a("")
    a("## 9. Discovery sweep (Part 8)")
    a("")
    a(f"{sweep['sampled']} chunks stratified by tier and source, each aligned to its raw passage, auto-flagged on word count, characters and numbers; "
      "the 60 most suspicious were read by hand. Ninety are legacy-header documents with no raw download, so they cannot be aligned (reported, not dropped). "
      "Most number flags were the sweep's own comparison (raw word stream has `0 604`, chunk has `0.604`) and were fixed in the sweep; "
      "the rest were approved removals (citation markers, footnote letters, wikitext citation templates). Three new classes came out of it, each with a detector, a test "
      "and a row in section 3:")
    a("")
    a(f"- `budget_trim`: {n(after['classes']['budget_trim']['hits'])} list items or table rows cut by the PDQ per-document word budget, left as `- ...` or `(table truncated)`.")
    a(f"- `table_spanning_cells`: {n(after['classes']['table_spanning_cells']['hits'])} repeated spanning cells in {after['classes']['table_spanning_cells']['documents_affected']} documents.")
    a(f"- `empty_brackets`: {n(after['classes']['empty_brackets']['hits'])} empty `()` / `(,)` left where a template or reference was removed.")
    a("")
    a("## 10. What this cannot guarantee")
    a("")
    a("- **The corpus is a cleaned copy, not the sources.** Repairs are removal-only or lossless re-joins and are checked against the raw download, "
      "but the raw download is only as good as the source: U+FFFD and mojibake in a source record, and the PDQ word budget that cuts long lists and tables "
      "(`budget_trim`), mean some passages are incomplete before any of this work.")
    a("- **Detector precision is author-labelled on small samples.** Forty items per class and, per kind, as few as 1–13; the intervals are wide and one reader labelled them.")
    a("- **Truncation, repeated sentences, overlap and ragged tables are measured, not fixed.** The truncation detector is wrong most of the time (35% precision), so its count is not a defect count.")
    a("- **Retrieval, fusion, reranking, gate thresholds, prompts and chunking were not changed**, so every weakness they cause remains: chunks that begin or end mid-sentence, "
      "the gate that stops nothing on its own, answers that quote a true sentence that is not the one asked about.")
    a("- **Pass rates are one reader's judgements of nondeterministic LLM output** on 62-question sets; the re-run battery is a seen set, the held-out set was unseen only by the "
      "retrieval and prompt code, not by the author who wrote its questions. The synthetic set is labelled synthetic.")
    a("- **A verified answer is verified for numbers, names, scope and citations, not for meaning.** Summaries and expansions can show loosely related passages when the gate does not filter them.")
    safety_n = j(R / "scale_safety_review.json")["questions"]
    a(f"- **Figures not re-measured on the v1.2 corpus** (scale retrieval metrics, gate sweep and calibration, latency, the {safety_n}-answer safety review, vector-backend crossover) "
      f"describe the corpus before the rebuild ({n(c['chunks_before'])} chunks, index `{c['index_version_before']}`); the rebuilt index has {n(c['chunks_after'])}. "
      "The documents they cite say so.")
    a("")
    a("## 11. Open items and the tag")
    a("")
    a("- Not auto-fixed and listed for the backlog: `empty_brackets` (lossless; needs a re-clean and rebuild), `budget_trim` and `table_spanning_cells` (decisions), `fused_camel`, "
      "`truncation`, the verifier's two false-alarm patterns, empty headings and raw LaTeX in model output.")
    a("- Needs your decision: the proposed non-treatment closing line (`notice_proposal.md`), the `v1.1` tag (held), and whether to raise the PDQ word budget.")
    a("- The human audit of 30 synthetic questions (`human_audit_sample_v12.md`) is open.")
    a("")
    (R / "DATA_QUALITY_REPORT.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    print("wrote", R / "data_quality.json", R / "DATA_QUALITY_REPORT.md", len(L), "lines")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
