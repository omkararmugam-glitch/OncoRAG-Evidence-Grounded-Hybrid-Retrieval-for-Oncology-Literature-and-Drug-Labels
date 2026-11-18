# Close-out report (task 48): every item, its status, its evidence

State at close: index `857e37f9dd71bb68`, 81,329 chunks, 4,170 documents, prompt hash `302fa808e644d541` (unchanged), tag `v1.3`. Status words: **done**, **measured and documented** (measured, deliberately not shipped or not fixed, with the numbers), **backlog**. One reader (Claude) made every judgement in this project; no clinician or independent reviewer has seen any of it.

## Stage 0: state check
| Item | Status | Evidence |
|---|---|---|
| Active index, corpus hash, branch, tags | done | `release_manifest.json` (index `857e37f9dd71bb68`, corpus `c787676ce34a0545`); tags `pre-final-closeout`, `v1.2.1-pre`, `v1.2.1`, `v1.2.2`; `v1.1` was never created |
| Results saved before the close-out | done | `evaluation/baseline_pre_final/` (82 files), tag `pre-final-closeout` |

## Stage A: display, label and answer-path fixes
| Item | Status | Evidence |
|---|---|---|
| A1 trastuzumab contraindications at Medium and Large | done (task 46; retrieval-only stand-in for the cited chunks) | `STAGE_A_REPORT.md` section 1, `scripts/stage_a_item1.py` |
| A2 short real sections exempt ("None.") | done, tested | `tests/test_explain.py` (Kanjinti test), `STAGE_A_REPORT.md` |
| A3 cancer-type scope | done: 10 of 20 sampled were wrongly withheld, so the rule changed | `stage_a_withheld_sample.json`, `STAGE_A_REPORT.md` section 3 |
| A4 loosely related passages | done: 31 fit, 9 loosely related, 0 off-topic of 40 (spot-check selected by Claude) | `stage_a_loosely_related.md` |
| A5 source-type labels from metadata | done (task 44) | `src/source_labels.py`, `tests/test_answer_display.py` |
| A6 citation labels, duplicated citations, duplicate disclaimers | done | `tests/test_withhold_path.py`, `src/closing_lines.py`, `src/explain.py` (M1/L1) |
| A7 closing notices before Sources; non-treatment line not enabled | done; the new line awaits your approval | `src/answer_display.py`, `notice_proposal.md` |
| A8 summary box never empty; toggle off by default | done | `web/src/explain/ExplainView.tsx`, `tests/test_explain.py` |
| A9 tag and suites | done: `v1.2.1-pre` | `STAGE_A_REPORT.md` section 7 |

## Stage B: verifier false positives and the number-in-wrong-context gap
| Item | Status | Evidence |
|---|---|---|
| B1 recount of the "wrongly withheld" answers | done: of 13 withheld on the battery, 10 wrongly, 2 defensibly, 1 partly right | `FINAL_REPORT.md` limitations item 3, `withheld_recount_findings.json` |
| B2 denial, hierarchical stage, dash/NBSP comparison fixes | done and shipped: held-out wrongful withholding 41 of 44 to 14 of 17; 0 of 5 known true positives lost; passed-sentence miss rate 0/40 (design sample 2/40) | `verifier_fix_heldout.json`, `verifier_fix_review.md` |
| B3 dose-context detector | **measured and documented, not shipped**: precision 2 of 5 flags (40%, 95% Wilson 11.8% to 76.9%) against the 90% bar; 0 of 40 passed sentences read as wrong-context; it flags `b-fp-02` | `dose_context_report.md`, `evaluation/dose_context_labels.json`, `docs/V1_1_BACKLOG.md` section 8b |
| B3 sample sizes | **gap**: the brief asks for 40 flagged and 40 passed hand labels; only 5 sentences were flagged in all stored answers, so 5 flagged and 40 passed were labelled | `dose_context_report.md` |
| B4 ship criteria | B2 criteria met; B3 fails its precision criterion, so B3 stays off | `dose_context_report.md` |
| B5 offline replay | done | `quantity_fix_replay.json`, `disclaimer_scan_replay.json` |

## Stage C: corpus defects
| Item | Status | Evidence |
|---|---|---|
| C1 defect classes measured per source and tier | done (task 42 and 46); also found 71 documents naming no oncology term in their first 6,000 characters (46 labels of non-cancer drugs, 24 concept articles, 1 off-topic article `california_state_route_125`) | `DATA_QUALITY_REPORT.md`, `STAGE_B_REPORT.md`, `offtopic_documents.json`, `title_issues.md` |
| C2 header-only chunks in the final context | done: 19 of 82 questions (23.2%), against the 2% stop line, so C3 to C5 ran | `STAGE_B_REPORT.md`, `header_chunks.json` |
| C3 cleaner fixes and the ingestion gate | done: provenance stanza out of indexed text, titles as the source states them; `corpus_lint`/`quality_gate` run in `build_index.py` and in CI | `STAGE_C_REPORT.md`, `.github/workflows/ci.yml` |
| C4 re-index and proofs | done: 34 minutes (estimate was 20 for embedding alone); 0 unrecoverable chunks, 0 vector or BM25 mismatches, 0 body words lost, no provenance-only chunk left | `STAGE_C_REPORT.md`, `v121_integrity.log`, `v121_preservation.json` |
| C5 retrieval regression | done: 1 of 200 lost (0.5%; limit 5%) | `index_regression_compare.json` |
| C6 tag | done: `v1.2.1` (also tagged `v1.2.1-data`) | git tags |

## Stage D: baseline comparison and opt-in self-correction
| Item | Status | Evidence |
|---|---|---|
| D1 self-correct toggle, off by default, corrections panel, restored notices | done. **Deviation:** the help text does not use `30.6% to 4.2%` as the headline, because that run is the first A/B on the design set, before the verifier fix, and `SELF_CORRECTION_REPORT.md` marks it superseded as a decision. It quotes the held-out run, a re-run of it and the design-set run, each labelled | `web/src/components/SelfCorrectToggle.tsx`, `src/evidence_data.py`, `ab_criteria.md` (unchanged) |
| D2 four arms, same questions and model | done: no arm is ahead on any answer measure except disjoint-interval rows (arm B has fewer unsupported sentences than D; arms A and B write no notices by design); retrieval-only: answer-bearing value in the top 5 for 13/24 (A), 19/24 (B), 18/24 (C and D), intervals overlap | `DIFFERENTIATION_REPORT.md`, `compare_arms_scores.json` |
| D2 assertion that arm A uses none of the excluded parts | done | `tests/test_baseline_arms.py` |
| D3 blind review | written (30 shuffled pairs, 10 with per-sentence labels); **labels not returned**, so answer metrics stay provisional | `blind_review.md` (key kept in a separate file) |

## Stage E: final evaluation
| Item | Status | Evidence |
|---|---|---|
| E1 new held-out set (70, seven categories) committed before running | done | `evaluation/v13_heldout.json`, first committed in `d570675`, before any question was run |
| E1 at least 100 sampled chunks with one generated question each | done: 125, labelled synthetic | `v13_synthetic_cache.json`, `v13_synthetic_results.json` |
| E1 30 low-confidence questions for you | written, **not filled in** | `human_audit_sample_v13.md` |
| E1 invalid item replaced in a NEW set; Claude-authored label | done | `evaluation/gate_calibration_set_v2.json`, `gate_calibration_v2_result.json` |
| E2 re-run of the seen battery | done: 36/56 judged (64.3%, 95% Wilson 51.2% to 75.5%); 6 of 62 run incomplete (provider) | `STAGE_E_REPORT.md`, `v13_rerun_scores.json`, `v13_rerun_failures.md` |
| E2 new held-out set | done: 47/62 judged (75.8%, 63.8% to 84.8%); 7 run incomplete, 1 excluded as a construction defect | `STAGE_E_REPORT.md`, `v13_heldout_scores.json`, `v13_heldout_failures.md` |
| E2 reconcile the 26 non-passing | done: 20 judged failures plus 6 run-incomplete = 26 of 62 | `STAGE_E_REPORT.md` section 1 |
| E2 gate-only vs end-to-end refusal | done: gate-only 0/14 and 0/16; end to end 12/14 and 16/16 (verified-absent questions) | `STAGE_E_REPORT.md` section 3 |
| E2 every failure in full beside its cited chunks | done | the two `*_failures.md` files |
| E2 STOP check | none open: 0 banned phrasing, 0 missing notice, 5 numbers that are the question's own figure in a denial | `STAGE_E_REPORT.md` section 4 |
| E3 5 x 5 consistency | done: 25 runs, 6 incomplete (provider), 1 of 5 questions changed kind of outcome | `v13_consistency_summary.json` |

## Stage F: limitations and evidence
| Item | Status | Evidence |
|---|---|---|
| F1 the twelve limitations, each with its rate | done, generated once and written to both documents | `src/limitations_data.py`, `FINAL_REPORT.md` (top), README section 11 |
| F2 earlier gate figures labelled | done: README, `relevance_gate_history.md`, `SUMMARY.md`, `RESULTS.md` carry the 516/760-chunk labels | those files |
| F3 "What this project does differently" | done: README section 1b, Reference page `what-is-different`, build lint for unsupported superlatives (it caught 3 existing claims and 1 of mine) | `docs/reference/what-is-different.large.md`, `src/claims_lint.py`, `tests/test_claims_lint.py` |
| F4 glossary: 14 undefined terms | done: 4 defined from a chunk, 4 expansion only, 3 partial, 3 no definition available | `glossary_undefined_terms.md`, `glossary_status.md` |

## Stage G: one source of truth, then freeze
| Item | Status | Evidence |
|---|---|---|
| G1 regenerate reports | done for README, FINAL_REPORT, DIFFERENTIATION_REPORT, STAGE_*_REPORT, the Reference and the dashboard Evaluation page (`v13-final` run); `AUDIT_REPORT`, `SCALE_REPORT`, `SELF_CORRECTION_REPORT`, `SUMMARY`, `RESULTS` are NOT re-run and now carry a banner saying which build they describe | the banners; `INDEX.md` |
| G2 full suites | done: Python 1,391 passed (174 integration tests deselected by default, 2 xfailed); vitest 94; Playwright 92 passed, 1 skipped, axe included; `tsc` and lint clean; `api:check` run under Node 22.23.5 | this report |
| G2 diff against the previous tag | done: since `v1.2.2` no retrieval, fusion, reranking, gate, prompt, chunking or config file changed (`git diff --stat v1.2.2 HEAD -- <those files>` is empty); the only `src/` and `service/` changes are `arm_metrics.py`, `dose_context.py` (not wired in), `limitations_data.py` and a dashboard registry entry | git |
| G3 demo script | done: 7 of the 8 pre-chosen questions passed on the final build; `b-mf-01` was withheld, so its pre-committed alternate `b-mf-04` is shown with a note; `b-fp-02` is shown as the known failure | `docs/DEMO_SCRIPT.md`, `evaluation/demo_selection.json`, `docs/COMMANDS.md` |
| G4 tag | `v1.3`: no STOP condition is open | git tag |

## Remaining open items (none is a STOP condition)
1. **Blind review labels** (30 pairs) are with you; until they are returned the four-arm answer metrics are provisional.
2. **Two audit samples** (`human_audit_sample_v12.md`, `human_audit_sample_v13.md`) are unfilled.
3. **Provider-failed answers**: 6 of 62 in the battery re-run, 7 of 70 in the new set, 6 of 25 in the consistency check and 19 of 240 in the four-arm comparison were never generated. They are counted, never scored as passes, and could be re-run when the provider is healthy.
4. **Only part of each run was read**: answers passed on the mechanical rule (23 in the battery re-run, 32 in the new set) were not individually read.
5. **B3** is not shipped (precision 2 of 5); its idea is in `docs/V1_1_BACKLOG.md`.
6. **Corpus scope**: 71 documents name no oncology term in their first 6,000 characters, among them one article that does not belong (`wikipedia_general/california_state_route_125`); removing it needs a re-index and was not done.
7. **The non-treatment closing line** (`notice_proposal.md`) is not enabled and needs your approval.
8. **Summaries**: only about 3 of 30 planned finished; they stay off by default.
9. **No independent expert review** of anything, and every verdict is one reader's.
10. The `v1.1` tag was never created (your earlier decision); `v1.3` supersedes it.
