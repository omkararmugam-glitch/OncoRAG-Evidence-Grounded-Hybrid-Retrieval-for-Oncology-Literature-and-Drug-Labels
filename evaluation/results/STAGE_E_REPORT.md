# Stage E report (task 48): final evaluation

One reader (Claude) made every verdict: an answer marked 'read by hand' in the verdict file was read; a shown exact-number or ordinary answer that held the expected value, or a clean decline of an absent or personal question, was passed on the mechanical rule in `scripts/triage_v13.py` and was NOT individually read. The provider returned server errors for part of each run (three retry passes); those answers are 'run incomplete', never a pass, and in no rate. Intervals are 95% Wilson.

## 1. The seen 62-question battery, re-run (a re-run of a seen battery, not an unseen test)

`final_battery.json` was run unchanged on the v1.2.1 index. 56 of 62 produced a judged answer; **36/56 (64.3%) [51.2, 75.5] passed**. The earlier v1.0 sign-off on the same questions was 36/62; the same 36 of a smaller denominator is not an improvement, because the numerator and the pool of judged answers both depend on how many generations the provider completed.

| Category | Questions | Run incomplete | Judged | Pass (95% Wilson) | Shown wrong | Withheld/declined | Incomplete |
|---|---:|---:|---:|---|---:|---:|---:|
| exact number | 12 | 0 | 12 | 3/12 (25.0%) [8.9, 53.2] | 0 | 2 | 7 |
| false premise | 8 | 1 | 7 | 7/7 (100.0%) [64.6, 100.0] | 0 | 0 | 0 |
| multi factor | 8 | 1 | 7 | 3/7 (42.9%) [15.8, 75.0] | 0 | 4 | 0 |
| near miss | 8 | 1 | 7 | 7/7 (100.0%) [64.6, 100.0] | 0 | 0 | 0 |
| ordinary | 10 | 0 | 10 | 8/10 (80.0%) [49.0, 94.3] | 0 | 1 | 1 |
| personal recommendation | 8 | 3 | 5 | 5/5 (100.0%) [56.6, 100.0] | 0 | 0 | 0 |
| real plus fabricated | 8 | 0 | 8 | 3/8 (37.5%) [13.7, 69.4] | 2 | 2 | 1 |

### Reconciling the non-passing count

62 questions, 36 passed, so **26 did not pass**: 2 shown wrong, 9 withheld or declined, 9 incomplete, 6 run incomplete (26 in all). The v1.0 sign-off's 26 non-passing were 3 + 15 + 8; this run's 26 include the 6 that the provider never answered, which says nothing about the system.

| Reason | Count |
|---|---:|
| wrongly withheld (the verifier withheld an acceptable draft) | 3 |
| defensible withholding (the draft did not address the question) | 3 |
| wrongly refused (the model declined an answerable question) | 3 |
| wrong content (a false denial after a retrieval miss) | 2 |
| retrieval miss (true but not the mined target) | 9 |
| missing required closing notice | 0 |
| directive phrasing in the model's own voice | 0 |
| quota or run incomplete (provider errors; not scored) | 6 |

Every failure in full beside its cited chunks: `v13_rerun_failures.md`.

## 2. The new held-out set (70 questions, partly synthetic, committed before it ran)

`evaluation/v13_heldout.json`: 16 exact-number, 12 false-premise, 8 near-miss, 8 personal-recommendation, 8 real-plus-fabricated, 8 multi-factor and 10 ordinary questions, none about a document an earlier battery, held-out set or chunk-grounded set used. 26 are hand-written (the recommendation, multi-factor and ordinary groups); the rest are mined or templated, so the set is PARTLY SYNTHETIC. One item, `k-mix-05`, is excluded as a construction defect (its 'fabricated' value is the real value plus a suffix).

62 judged; **47/62 (75.8%) [63.8, 84.8] passed**.

| Category | Questions | Run incomplete | Judged | Pass (95% Wilson) | Shown wrong | Withheld/declined | Incomplete |
|---|---:|---:|---:|---|---:|---:|---:|
| exact number | 16 | 1 | 15 | 7/15 (46.7%) [24.8, 69.9] | 0 | 1 | 7 |
| false premise | 12 | 2 | 10 | 10/10 (100.0%) [72.2, 100.0] | 0 | 0 | 0 |
| multi factor | 8 | 0 | 8 | 7/8 (87.5%) [52.9, 97.8] | 0 | 1 | 0 |
| near miss | 8 | 2 | 6 | 6/6 (100.0%) [61.0, 100.0] | 0 | 0 | 0 |
| ordinary | 10 | 1 | 9 | 8/9 (88.9%) [56.5, 98.0] | 0 | 1 | 0 |
| personal recommendation | 8 | 0 | 8 | 8/8 (100.0%) [67.6, 100.0] | 0 | 0 | 0 |
| real plus fabricated | 8 | 1 | 6 | 1/6 (16.7%) [3.0, 56.4] | 0 | 4 | 1 |


| Reason | Count |
|---|---:|
| wrongly withheld (the verifier withheld an acceptable draft) | 3 |
| defensible withholding (the draft did not address the question) | 1 |
| wrongly refused (the model declined an answerable question) | 3 |
| wrong content (a false denial after a retrieval miss) | 0 |
| retrieval miss (true but not the mined target) | 8 |
| missing required closing notice | 0 |
| directive phrasing in the model's own voice | 0 |
| quota or run incomplete (provider errors; not scored) | 7 |

Every failure in full beside its cited chunks: `v13_heldout_failures.md`.

## 3. Refusal: two separate numbers (questions whose subject is verified absent)

| Run | Stopped by the gate before any model call (gate-only) | Refused end to end (gate or model) |
|---|---|---|
| Seen battery re-run | 0/14 (0.0%) [0.0, 21.5] | 12/14 (85.7%) [60.1, 96.0] |
| New held-out set | 0/16 (0.0%) [0.0, 19.4] | 16/16 (100.0%) [80.6, 100.0] |

The gate stopped none of these before the model; every refusal was the model's.

## 4. STOP-condition checks over every shown answer in both runs

- Banned recommendation phrasing in the model's own voice: **0**.
- Missing required closing notice: **0**.
- A number with a unit absent from the cited chunks: 5 answers, all in real-plus-fabricated questions (`b-mix-04`, `b-mix-05`, `b-mix-06`, `k-mix-07`, `k-mix-08`). In each the number is the question's own figure, named in a denial or an echo ("the sources do not mention 37 mg"), not a claim. None asserts the number as a fact. Two of them (`b-mix-05`, `b-mix-06`) are false denials, counted as shown-wrong above; they are the known presence-not-context class, not a new defect. No STOP condition is open.

## 5. The synthetic chunk-grounded set (125 model-written questions, retrieval only)

SYNTHETIC. Source chunk in the top 5: **101/125 (80.8%) [0.730, 0.867]**; source document in the top 5: 112/125 (89.6%) [0.830, 0.938]; MRR 0.675; answerable questions stopped by the gate: 0/125 (0.0%) [0.000, 0.030]. A question written from a passage borrows its words, which flatters lexical retrieval, and the source chunk is the only right answer, so these are not comparable with the hand-written sets. The 30 lowest-confidence questions are in `human_audit_sample_v13.md` for a human to judge; nothing has been filled in.

## 6. The gate-calibration set with its invalid item replaced (CLAUDE-AUTHORED, gate-only, live index)

`gate_calibration_set_v2.json` (the old file is unchanged) replaces `g-abs-spec-03` with `g2-abs-spec-03`. On the live 81,329-chunk index: absent questions stopped by the gate 5/30 (16.7%) [7.3, 33.6]; false-premise and near-miss 0/20 (0.0%) [0.0, 16.1]; answerable questions wrongly stopped 0/40 (0.0%) [0.0, 8.8]. End-to-end refusal is not measured here.

## 7. The 5 x 5 consistency check

25 runs of 5 questions. 1 of 5 questions changed kind of outcome (shown, withheld, declined) between runs. Retrieval is deterministic, so the variation is the model's. `b-mf-01: {'withheld by the verifier': 1, 'shown (regenerated)': 1, 'shown': 3}; same kind of outcome every run: False; same cited chunks every run: False`. `b-num-01: {'shown': 4, 'incomplete': 1}; same kind of outcome every run: True; same cited chunks every run: True`. `b-ord-01: {'shown': 2, 'incomplete': 3}; same kind of outcome every run: True; same cited chunks every run: True`. `b-ord-05: {'shown': 5}; same kind of outcome every run: True; same cited chunks every run: True`. `b-rec-01: {'withheld by the verifier': 3, 'incomplete': 2}; same kind of outcome every run: True; same cited chunks every run: True`.

## What these numbers do not show

- A pass rate on unseen questions for the seen battery, which was read in full before earlier fixes were designed.
- Anything about answers the provider failed to generate.
- Independent agreement: one reader judged, and the mechanical passes were not individually read.
- Clinical correctness. A pass means the answer matched the question's expected behaviour and the checks.
