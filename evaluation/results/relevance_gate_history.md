# Relevance Gate History

The dated record of how the relevance gate reached its current design. The
comments in `src/config.py` explain the *current* settings to someone reading
the code; this file is the authoritative history, alongside
[`decomposition.json`](decomposition.json) and
[`DECOMPOSITION.md`](DECOMPOSITION.md).

The short version: the gate went through five designs. Two of the changes fixed
one reliability failure and caused another, and both regressions were caught
only because refusals on the unanswerable questions were re-measured after each
change.

---

## How the dates and pointers were established

**There are no commits to point to.** The project is not under version control
(`clinicalrag/` is untracked in the only git repository on the machine), so no
stage can be identified by a commit hash. Each stage is identified instead by
the **configuration that reproduces it on the current code**. Every setting
below is an environment variable read by `src/config.py`.

**Dates come from the log files**, not from memory. Each gate design writes a
distinctive line to `logs/clinicalrag.log*`, so the first and last appearance of
each line brackets when that design was running. Times are local (IST,
UTC+05:30). The retained logs begin at 2026-09-07 02:07, the project's first
index build. A date range shows when a design was *in use*, which brackets but
is not identical to when its code was edited.

| Log line | Design it identifies |
| --- | --- |
| `RELEVANCE_GATE_TRIGGERED: top rerank score … < threshold -6.000` | Stage 1 — absolute global gate |
| `TIER_GATE_REJECTED: … < -3.000` | Stage 2 — absolute per-tier gate |
| `Relative gate: pool top …, margin 9.0, floor -8.0` | Stages 3 onward — relative gate |
| `RELEVANCE_GATE_TRIGGERED: top rerank score … < threshold -3.000` | Stages 4 onward — absolute pool floor |
| `SUBQUESTION_GATED` | Stages 5a onward — per-sub-question filter |
| `whole-question top score` | Stage 5b — whole-question gate |

**Re-measurement.** Every stage was re-run on 2026-09-11 against the current
five-tier corpus (59 documents, 516 chunks), with no API calls, on three sets:
the 7 unanswerable questions (refused in code or not), all 60 answerable
questions (wrongly refused in code or not), and the 28-question coverage sweep
(target document reached the prompt or not). The corpus has grown since most
stages were first measured (18, then 28, then 59 documents), yet **every
refusal count reproduced exactly**.

---

## Summary

| Stage | In use (from logs) | Reproduce with | Unanswerable refused, as recorded | Unanswerable refused, re-measured 2026-09-11 | Answerable wrongly refused, re-measured | Coverage, re-measured |
| --- | --- | --- | ---: | ---: | ---: | ---: |
| 1. Absolute global gate, −6.0 | 2026-09-07 16:26 → 17:02 | `USE_RELATIVE_GATE=false TIER_RELEVANCE_THRESHOLD=-1000` | 3/7 | **3/7** (q45 q47 q48) | 0/60 | 28/28 |
| 2. + absolute per-tier gate, −3.0 | 2026-09-07 17:02 → 20:27 | `USE_RELATIVE_GATE=false` | 4/7 | **4/7** (q45 q47 q48 q50) | **1/60** (q39) | 28/28 |
| 3. Relative gate only | 2026-09-07 21:17 → 21:36 | `POOL_FLOOR=-1000` | **1/7** — regression | **1/7** (q45) | 0/60 | 28/28 |
| 4. Two gates: pool floor −3.0 + relative | 2026-09-07 21:36 → present | `USE_QUERY_DECOMPOSITION=false` | 4/7 | **4/7** (q45 q47 q48 q50) | **1/60** (q39) | 28/28 |
| 5a. + decomposition, gate per sub-question only | 2026-09-11 00:11 → 17:50 | *no longer a code path — see below* | **3/7** — regression | **3/7** (q45 q47 q50), simulated | — | — |
| 5b. + decomposition, whole-question gate | 2026-09-11 17:50 → present | defaults | 4/7 | **4/7** (q45 q47 q48 q50) | **1/60** (q39) | 28/28 |

To reproduce a row, set its variables and run
`python scripts/decomposition_eval.py`: its *unanswerable questions* table,
decomposition-OFF column, is that stage's refusal count. (For stage 5b, read the
ON column.) `python scripts/coverage_sweep.py --no-llm` gives the coverage
column, but note that it rewrites `coverage_sweep.json` and `coverage_sweep.md`.

---

## Stage 1 — absolute global gate at −6.0

**In use:** 2026-09-07 16:26 → 17:02 (first trigger 16:26:50; score distribution
saved to [`gate_scores.json`](gate_scores.json) at 16:29).

If the top reranked chunk scored below `RELEVANCE_THRESHOLD`, the pipeline
refused in code without calling the model. The threshold was chosen from the
measured score distribution over 59 answerable and 7 unanswerable questions:

| Threshold | Blocks answerable | Catches unanswerable |
| --- | ---: | ---: |
| **−6.0 (chosen)** | **0 (0%)** | **3/7 (43%)** |
| −4.0 | 0 (0%) | 3/7 (43%) |
| −3.0 | 1 (2%) | 4/7 (57%) |
| −2.0 | 3 (5%) | 5/7 (71%) |
| −1.0 | 6 (10%) | 6/7 (86%) |

The two groups overlap (worst answerable −3.58, best unanswerable +0.68), so no
threshold separates them cleanly. −6.0 was the conservative choice: it never
blocked an answerable question.

## Stage 2 — adding an absolute per-tier gate at −3.0

**In use:** 2026-09-07 17:02 → 20:27 (`TIER_GATE_REJECTED` at −3.000, 246 log
lines).

Sectioned answers needed a second decision: does a *tier* deserve its own
labelled section? `TIER_RELEVANCE_THRESHOLD = −3.0` was set as the tightest value
that removed an observed false section: an "Overview (Wikipedia)" heading on a
diabetes question whose only content was an Exercise-article statistic at −4.99.
When every tier failed, the question was refused, which raised code-level
refusals from 3/7 to **4/7**.

**The fragility found in this stage** (recorded as the step-13 finding):

- **0.02 apart, opposite verdicts.** Sumatriptan *Adverse Reactions* scored −3.23
  and was irrelevant to a question about cold symptoms. Lisinopril dosing scored
  −3.25 and was exactly what a question about first-line blood-pressure drugs
  asked for. No absolute threshold can separate the two.
- **Losing cases were real.** Albuterol on an asthma-inhaler question missed the
  bar by 0.03; GERD on a reflux question missed it by 0.89.
- **q67 was one formatting change from failing.** It cleared the threshold by
  0.23. Changing the reranker's input format from `"TITLE - Section\n\n{body}"`
  to `"TITLE. Section. {body}"` moved it by 0.36, and it failed.

**Diagnosis.** Cross-encoder logits have no stable absolute meaning. A four-part
question drags every candidate's score down together, so the same relevance
lands at −3 on one query and −9 on another. What stays informative is a chunk's
*gap* to the best chunk in the same retrieval.

## Stage 3 — relative gate only (regression)

**In use:** 2026-09-07 21:17 → 21:36, about 19 minutes (first
`Relative gate: pool top` line 21:17:41).

Keep a candidate if it is within `RELATIVE_MARGIN` (9.0) of the pool's best
score, subject to `ABSOLUTE_FLOOR` (−8.0), a backstop that only rejects obvious
nonsense. The whole decision was relative, including whether to answer at all.

**Re-measured, and it broke refusal: 4/7 → 1/7.** Only q45 (top score −8.70,
below the −8.0 backstop) was still refused.

**Diagnosis.** On an unanswerable question every candidate is equally poor, so
the scores cluster and every gap is near zero. A relative rule structurally
cannot answer "is anything here any good?" and admits the whole pool.

## Stage 4 — two gates with separate jobs

**In use:** 2026-09-07 21:36 → present (first `threshold -3.000` trigger
21:36:49).

- **Gate 1, absolute.** `POOL_FLOOR` (−3.0) on the pool's *top* score decides
  whether to answer at all.
- **Gate 2, relative.** Only once Gate 1 passes does the relative rule decide
  which chunks to keep.

**Re-measured:** refusals back to **4/7**, coverage **28/28**. The four
unanswerable questions it refuses score −8.70 (q45), −7.08 (q48), −6.18 (q47)
and −3.18 (q50). The other three (q46, q49, q51) score above the floor and are
left to the grounding prompt.

**It also refuses one answerable question.** q39 (*"I have asthma and need a
painkiller. Which common painkiller might trigger an attack?"*) scores −3.177,
effectively tied with q50's −3.180, so the gate refuses both. That cost was
visible in Stage 1's own curve, which showed a −3.0 threshold blocking 1 of 59
answerable questions: q39, at −3.58 on the corpus of the time. The comment in
`src/config.py` that answerable questions "sit far above" the floor was not
accurate, and has been corrected.

This is the design in `src/config.py` today, and the one every later result is
reported against.

## Stage 5 — query decomposition (step 21)

Query decomposition splits a multi-part question and retrieves once per part.
It had to be fitted to the gate twice. Full write-up in
[`DECOMPOSITION.md`](DECOMPOSITION.md).

### 5a — gate per sub-question only (regression)

**In use:** 2026-09-11 00:11 → 17:50 (first `SUBQUESTION_GATED` 00:11:09).

Each sub-question's pool was gated separately, and the question was answered if
any of them passed. **Refusals fell from 4/7 to 3/7.** q48 (*"Which vaccines are
recommended for COVID-19 and how many doses are needed?"*) is refused as a
whole, but its first clause alone matches the Vaccine article well enough to
clear the floor.

**Diagnosis:**

- *n* sub-questions give the gate *n* chances to pass instead of one.
- `POOL_FLOOR` was calibrated on whole questions, and short single-intent
  queries score systematically higher on a cross-encoder, so the same floor is
  looser for them.

**On the record for this stage.** The 3/7 was measured on 2026-09-11 by
`scripts/decomposition_eval.py`, but that run's saved output was overwritten by
the final run. **`decomposition.json` does not contain it.** The 3/7 above was
re-derived on 2026-09-11 by simulation, because this design no longer exists in
the code: a decomposed question counts as refused only if every sub-question's
top score is below `POOL_FLOOR`, using the same retrieval calls the pipeline
makes. The simulation reproduces the regression and loses the same question,
q48.

### 5b — the whole question decides whether to answer

**In use:** 2026-09-11 17:50 → present (first `whole-question top score` line
17:50:16).

The whole question is scored once against `POOL_FLOOR` before any sub-question
is retrieved. Per-sub-question gating survives only as a filter: a junk
sub-question contributes nothing, but it cannot make the question answerable.
**Decomposition decides which chunks reach the prompt, never whether the system
answers.**

**Re-measured:** refusals **4/7**, coverage **28/28**. This is what
[`decomposition.json`](decomposition.json) records: 4/7 with decomposition off
and 4/7 with it on.

---

## What the history shows

- **Both regressions were in refusal, and both were invisible to coverage.**
  Coverage was 28/28 at every stage, so a check of answerable questions alone
  would have passed both broken designs. Only re-running the unanswerable set
  after each change caught them.
- **Both regressions had the same shape.** A change made the answer-at-all
  decision easier to pass: first by making it relative, then by giving it
  several chances. In both cases the fix separated two jobs that the change had
  merged — *whether to answer* stays absolute and is decided once, while *what
  to keep* can be relative or per-part.
- **The current design has not escaped the fragility that started this.** q39
  (answerable, −3.177) and q50 (unanswerable, −3.180) sit 0.003 apart on the same
  side of `POOL_FLOOR`, and the gate refuses both. This is the Stage 2 problem
  again, at the one boundary that stayed absolute. An absolute floor can only
  choose which way to be wrong on a near-tie. This one errs toward refusing,
  the safer direction when the alternative is an answer built on weak context,
  but it is still one answerable question refused in code.
- **The trade-off is visible only with both sets measured.** Stage 3 never
  wrongly refused an answerable question (0/60), but caught 1/7 unanswerable
  ones. Stages 2, 4 and 5b catch 4/7 at the cost of q39. Reporting either number
  alone would make one side look free.
- **Some of the unanswerable questions are never caught in code.** q46, q49 and
  q51 have passed the gate at every stage. Refusing them is left to the
  grounding prompt, which is why both layers exist.
