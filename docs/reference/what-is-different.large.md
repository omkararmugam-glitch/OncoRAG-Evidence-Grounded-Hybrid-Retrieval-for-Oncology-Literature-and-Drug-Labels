---
id: what-is-different
depth: large
title: "What this project does differently"
summary: "Each design choice, the file that measured it, the figure, and what the figure does not show."
audience: "engineers, reviewers and mentors"
last_verified: 2026-11-17
depends_on: [evaluation, limitations]
---

This is educational and research software and is not medical advice. This page lists what the project did
differently from a plain retrieval-and-answer setup, the file that holds the evidence for each choice, and the
figure that file contains. Every figure is resolved from its results file when the page is built. A choice is
listed with what its figure does not show, because a figure without its limits reads as more than it is. No
choice here is ranked against published systems: the only comparison made is to a naive baseline on this
corpus, in `evaluation/results/DIFFERENTIATION_REPORT.md`.

## 1. Batteries fixed before they were run

- **What it is.** The question files were written and committed before any output was generated, and a
  question is never edited after its result is seen.
- **Evidence.** `evaluation/final_battery.json`, `evaluation/results/final_battery_scores.json`.
- **Figure.** {{diff.battery_size}}; {{diff.battery_pass}}. Commit order: {{diff.battery_committed}}.
- **What it shows.** The verdict was not chosen after reading the answers, and the set was frozen first.
- **What it does not show.** That the pass rate carries over to other questions. One reader made every
  verdict. The set has since been re-run, so a re-run of it measures a seen set.

## 2. Hybrid retrieval with a hand-written fusion step

- **What it is.** Keyword search and meaning-based search run separately and are merged by reciprocal rank
  fusion, written in this repository (`src/rrf.py`) rather than taken from a library, then re-scored by a
  cross-encoder.
- **Evidence.** `evaluation/results/fusion_and_pool_experiments.json` (archived corpus),
  `evaluation/results/compare_arms_scores.json` (this corpus).
- **Figure.** On the archived corpus, {{diff.fusion_small}}. On this corpus, the answer-bearing value was in
  the top five for vector-only retrieval in {{diff.fusion_value_a}} and for hybrid with re-scoring in
  {{diff.fusion_value_b}}.
- **What it shows.** How each retrieval arm behaves on questions whose source document is known.
- **What it does not show.** That one arm is ahead: compare the two intervals before reading a difference into
  them, because they are wide at this sample size. The archived-corpus figure shows no difference between
  vector-only and hybrid at that size.

## 3. An answer verifier that checks, not only prompts

- **What it is.** After generation, code checks each number with its unit, each drug, gene symbol and stage,
  the scope of the question, quoted text and every citation against the retrieved passages, and withholds an
  answer it cannot tie to them.
- **Evidence.** `src/answer_verifier.py`, `evaluation/results/verifier_fix_heldout.json`,
  `evaluation/results/final_battery_failure_breakdown.json`.
- **Figure.** {{diff.verifier_heldout}}. {{diff.verifier_battery}}.
- **What it shows.** The checks run on every answer and their results are counted.
- **What it does not show.** A number passes when it appears in a cited passage, not when that passage answers
  the question asked. Many withheld drafts were hand-labelled as false alarms, so withholding costs good answers.

## 4. The split-gate finding, written with its dates

- **What it is.** A relevance gate whose floor was chosen on a small corpus. When the corpus grew, the same floor
  stopped separating answerable from absent questions. The history was recorded with the corpus size beside each
  measurement and the floor was left unchanged rather than tuned to look better.
- **Evidence.** `evaluation/results/relevance_gate_history.md`, `evaluation/results/gate_calibration_result.json`.
- **Figure.** {{diff.gate_inert}}. {{diff.gate_history}}.
- **What it shows.** That a threshold measured at one size cannot be assumed at another.
- **What it does not show.** A working gate. The figure is from the index before the latest rebuild.

## 5. A cross-domain leakage metric

- **What it is.** When a second domain (legal) shared the index, retrieval, context and citations were checked
  for answers drawing on the wrong domain. The legal domain is now archived and is not in the live index.
- **Evidence.** `evaluation/results/domain_leakage.json`.
- **Figure.** {{diff.leakage_rate}}.
- **What it shows.** The metric exists and was measured on that corpus.
- **What it does not show.** Leakage on the current corpus, which holds one domain.

## 6. A corpus lint and an ingestion quality gate

- **What it is.** Eleven detectors run over every document and chunk; defect classes are fixed once, in the
  cleaner that caused them, and only where a hand-labelled sample showed the detector to be at least 95% precise.
  A document that fails the ingestion gate is not indexed.
- **Evidence.** `evaluation/results/data_quality.json`, `src/corpus_lint.py`, `src/quality_gate.py`.
- **Figure.** {{diff.lint_words}}. After the last rebuild, {{diff.lint_regression}}.
- **What it shows.** The repairs are checked word by word against the raw download, and retrieval was
  re-measured after them.
- **What it does not show.** That every defect class is fixed. Classes whose detector was below the precision
  bar stay report-only, and the precision labels come from one reader.

## 7. Self-correction, measured and shipped as an opt-in

- **What it is.** A bounded loop that repairs an answer the verifier would withhold, with a visible list of
  every change. It is off by default and is switched on per request with the Ask page toggle.
- **Evidence.** `evaluation/results/ab_criteria.md` (written before the run),
  `evaluation/results/self_correction_ab_heldout.json`, `evaluation/results/self_correction_ab_heldout_rerun.json`,
  `evaluation/results/self_correction_ab.json`.
- **Figure.** Held-out run: whole-answer withholding {{diff.sc_heldout_withheld_before}} to
  {{diff.sc_heldout_withheld_after}}; meaning changed in {{diff.sc_heldout_meaning_changed}}; false corrections
  {{diff.sc_heldout_false_correction}}. Run again: {{diff.sc_rerun_withheld_before}} to
  {{diff.sc_rerun_withheld_after}} with {{diff.sc_rerun_changed}}. First run on the design set, which ran before
  the verifier fix and is superseded as a decision: {{diff.sc_design_withheld_before}} to
  {{diff.sc_design_withheld_after}}, meaning changed in {{diff.sc_design_meaning_changed}}.
- **What it shows.** The loop withholds fewer whole answers, and every change can be read.
- **What it does not show.** That the loop is safe to rely on. The false-correction bound the criteria asked for
  could not be reached ({{diff.sc_heldout_criterion_b}}), many repairs replace a section with a statement that
  the documentation lacks the information, and the rate of changed meaning is not shown to be zero.

## 8. Limitations written from measurements

- **What it is.** The limitations are taken from result files, each with its rate, including the case where the
  system passed a wrong answer.
- **Evidence.** `evaluation/results/FINAL_REPORT.md` (items 22 to 32), `evaluation/results/STAGE_C_REPORT.md`.
- **Figure.** {{diff.limits_shown_wrong}}.
- **What it shows.** Where the checks fail is recorded, not only where they work.
- **What it does not show.** That the list is complete. No clinician has reviewed it.

## What this page does not claim

It makes no ranking against any published system. The only comparison it makes is to a naive
baseline on this corpus, with synthetic and partly synthetic questions, one non-clinician reader, and no
independent expert review.
