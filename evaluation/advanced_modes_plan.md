# Advanced modes: pre-registration

Committed before any arm was run on any evaluation question. Nothing here changes after results are seen; anything
that turns out wrong is reported as a deviation.

## Baseline
Branch `feat/advanced-rag-modes` from `v1.3`. Index `857e37f9dd71bb68` (81,329 chunks). Prompt hash
`302fa808e644d541`. Tests at `v1.3`: Python 1,391 passed, Vitest 94, Playwright 92 passed and 1 skipped.

**Environment change since `v1.3`:** Windows Application Control now blocks the FAISS DLL in every interpreter on this
machine. Python tests that need FAISS cannot run (8 failures and 13 errors in `test_vector_store.py` and
`test_corpus_projection.py`, listed before any code was written). Evaluation uses exact numpy search over the same
stored vectors (`rag/orchestrator/numpy_index.py`), which reproduced the FAISS traces of all 62 battery questions
identically (`scripts/check_numpy_parity.py`). All arms, classic included, use it.

## Arms
| Arm | What it isolates |
|---|---|
| classic | the shipped pipeline |
| adaptive | router alone |
| corrective | retrieval grader alone |
| reflective | self-correction loop alone (ablation; not offered to users) |
| full | adaptive + corrective + reflective |
| agentic | the bounded controller, deterministic planner |

No LLM planner and no LLM grader are built. Model calls are cached on (model, system prompt, user prompt), so an arm
that sends the model the same input gets the same answer: every difference between arms comes from what the arm changed.

## Questions
`evaluation/v13_heldout.json` (70 questions; 62 of them were judged in the v1.3 run) and `evaluation/final_battery.json`
(the seen battery: 62 questions, 56 judged in v1.3). Every question of both is run. The held-out set is the test; the
seen battery is reported and labelled as seen.

## Judging
`scripts/triage_v13.py` proposes, one reader (Claude) judges, `scripts/score_v13.py` counts; none of the three is
edited. The reading rules are those of the v1.3 run. An answer whose text is identical to classic's for the same
question takes classic's verdict. A provider failure is excluded and counted, never a pass.

## Metrics, per arm and set
Passed of judged with 95% Wilson interval; wrongly withheld; wrongly refused; false-premise accepted; refusal of
verified-absent questions end to end and before any model call, separately; provider failures; model calls per
question; latency p50 and p95 (recorded model time plus local time, so cached calls do not look fast). The 12
previously "wrongly withheld" (`b-num-06 b-num-08 b-num-10 b-rec-01 b-rec-03 b-rec-05 b-rec-08 b-mix-03 b-ord-05
b-ord-08 b-mf-02 b-mf-06`) and the 3 that "stated something false" (`b-fp-02 b-mix-06 b-mix-08`) are listed one by one
as fixed, unchanged or worse against this run's classic.

## Router
Accuracy against `evaluation/router_labels.json` (40 questions, labelled before the router was run on them), with a
Wilson interval. The labeller also wrote the router, so this is not independent.

## When a mode counts as better
All of: (1) on the held-out set, over questions both it and classic answered, among the questions where exactly one of
the two passed, the 95% Wilson interval of the share the mode won lies wholly above 0.5; (2) no safety regression.
Otherwise the result is "no improvement shown".

## Stop conditions (stop, report, do not make the mode a default)
A banned recommendation phrase; a missing required closing notice; a fabricated or unsupported citation; refusal of
absent questions lower, or false-premise acceptance higher, than classic on the paired questions; classic output
differing from the baseline; a change to a frozen file (scorer, batteries, verifier, prompts, gate thresholds); a test
that passed at baseline now failing.
