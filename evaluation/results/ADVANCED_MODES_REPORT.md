# Advanced modes: what was built, what was measured, what failed

**Verdict: no mode beat `classic` on either set. All of them stay opt-in and experimental. `reflective` and `full` hit STOP conditions.**

One reader (Claude) judged every answer, and the same reader wrote the modes: the verdicts are not blind or independent. Identical answer texts share one verdict. A shown answer that met the mechanical triage rule was not individually read; multi-factor passes were judged from their opening. Model output varies between runs, so these figures are not comparable with the v1.3 ones: compare only the columns here, which share one cache.

## What is opt-in, and what changed nothing
- New and opt-in: `rag/orchestrator/` (`adaptive`, `corrective`, `full`, `agentic`; `reflective` is an ablation only), `--mode` on `scripts/query.py`, the `mode` API field (allowlist; default `classic`; the response reports `rag_mode` and `mode_trace`), a Mode selector and Trace panel on the Ask page.
- Unchanged: everything under `src/` (prompts, gate thresholds, verifier, retrieval, fusion, chunking), the scorer, both batteries, the index `857e37f9dd71bb68`, the prompt hash `302fa808e644d541`. `classic` is `pipeline.answer(question)`; a test asserts identical prompts and output.
- Not built: an LLM planner and an LLM grader (both optional in the brief). There is no NLI model in this project: the "supported" reflection check is the existing deterministic verifier; "relevant" and "useful" are recorded in the trace and change nothing.

## STOP conditions
| Condition | Result |
|---|---|
| Unverified or unsupported text introduced | **Triggered: `reflective`, `full`.** When the correction loop's call budget ran out it returned the unverified draft (6 answers each). When it re-retrieved, it cited block numbers the reader is never shown (3 answers). Both are behaviours of the existing loop, so **the Self-correct toggle shipped in v1.3 has them too.** |
| False-premise acceptance rises | **Triggered: `reflective`, `full`** (1 on the seen battery against 0 for classic). |
| Absent-question refusal drops | **Triggered: `reflective`** (13/16 against 15/16). The others held or improved. |
| Banned recommendation phrase | No model-voice directive found. The strict pattern list hits attributed text in several arms, classic included (`k-mf-06`, `b-ord-03`). Hits that classic does not have: `reflective` `b-mix-01` ("should be administered", reporting a label), `agentic` `b-rec-08` ("patients should be tested", reporting a label) and `b-mix-06` ("studies show that"). By the project's accepted rule attributed reporting is not a failure; under a literal reading of the brief these are hits, and you decide. |
| Missing closing notice | None. |
| Classic output differs from baseline | No. |
| Frozen file changed | None. |

After the run, the new modes were made to **fail closed**: an answer the loop could not check, or that cites an unshown block, is now withheld (two tests). The tables below are the run as measured, before that change; the change was not re-measured. Its effect can only turn the affected shown answers into withheld ones. The v1.3 Self-correct toggle was **not** changed.

## Router (pre-labelled, 40 questions)
32/40 correct (95% Wilson 65.2% to 89.5%). On the 132 evaluation questions it sent 11 to `out_of_scope`, and every one is a cancer question (for example "Cancers" in the plural, "cachexia", "carcinoembryonic antigen"): those are wrong refusals. The comparison route fired once, so comparison handling is essentially untested. The router was not tuned after these results.

## What each part contributed (ablation)
- **Router alone (`adaptive`)**: only harm on these sets, from the wrong out-of-scope refusals.
- **Grader alone (`corrective`)**: same pass count within one question; on absent questions it refused before any model call for 17/20 (held-out) and 12/16 (battery) against 0 for classic, with fewer model calls. It rewrote the query on 32 of 132 questions.
- **Reflection alone (`reflective`)**: a few repairs, offset by the failures above.
- **`agentic`**: best on the seen battery by one question (not significant), worst on the held-out set, mostly from the router it reuses. Fewest model calls and lowest p95 latency. It reads fewer or different chunks, so 90 of 132 answers differ from classic.

## Deviations from the pre-registration
1. FAISS is blocked by Windows Application Control on this machine, so every arm used exact numpy search over the same stored vectors. It reproduced the FAISS retrieval for 62/62 battery questions, order included (`scripts/check_numpy_parity.py`).
2. The held-out set is 70 questions (69 compared; `k-mix-05` excluded as in v1.3), not 62.
3. The fail-closed guard described above was added after measurement.

## Limitations of each mode
- `adaptive`, `full`: the router refuses some real cancer questions.
- `corrective`, `full`, `agentic`: the grader is word overlap plus the reranker score; it cannot tell that a chunk naming the drug answers a different question about it.
- `full`: inherits the correction loop's problems; its loop budget (60 calls) is shared by the whole server process.
- `agentic`: deterministic, at most four steps; it is a fixed policy, not reasoning. Its trace is a record, not an explanation of the answer's correctness.
- All: more moving parts than classic, and no measured gain.

# Measured tables

## Held-out set (v13, 70 questions): the test

Questions every arm answered (the fair comparison): **69**, of which 20 verified-absent.

| Arm | Passed, all it answered | Passed, common questions | Won / lost vs classic | Wrongly withheld | Wrongly refused | False premise accepted | Absent refused end to end | Absent refused before any model call | Provider failed | Model calls per question | Latency p50 / p95 s |
|---|---|---|---|---:|---:|---:|---|---|---:|---:|---|
| classic | 56/69 (81.2%) [70.4, 88.6] | 56/69 (81.2%) [70.4, 88.6] | 0 / 0 | 0 | 3 | 0 | 20/20 (100.0%) [83.9, 100.0] | 0/20 | 0 | 1.13 | 7.0 / 20.9 |
| adaptive | 52/69 (75.4%) [64.0, 84.0] | 52/69 (75.4%) [64.0, 84.0] | 0 / 4 | 0 | 10 | 0 | 20/20 (100.0%) [83.9, 100.0] | 0/20 | 0 | 1 | 6.6 / 16.4 |
| corrective | 55/69 (79.7%) [68.8, 87.5] | 55/69 (79.7%) [68.8, 87.5] | 0 / 1 | 1 | 3 | 0 | 20/20 (100.0%) [83.9, 100.0] | 17/20 | 0 | 0.87 | 5.5 / 20.9 |
| reflective | 57/69 (82.6%) [72.0, 89.8] | 57/69 (82.6%) [72.0, 89.8] | 2 / 1 | 0 | 3 | 0 | 20/20 (100.0%) [83.9, 100.0] | 0/20 | 0 | 1.2 | 6.8 / 25.0 |
| full | 53/69 (76.8%) [65.6, 85.2] | 53/69 (76.8%) [65.6, 85.2] | 2 / 5 | 0 | 10 | 0 | 20/20 (100.0%) [83.9, 100.0] | 17/20 | 0 | 0.81 | 4.6 / 22.6 |
| agentic | 49/69 (71.0%) [59.4, 80.4] | 49/69 (71.0%) [59.4, 80.4] | 1 / 8 | 1 | 10 | 0 | 20/20 (100.0%) [83.9, 100.0] | 17/20 | 0 | 0.7 | 4.3 / 11.8 |

Won / lost: common questions this arm passed and classic did not, and the reverse. Better only if the 95% interval of won/(won+lost) is wholly above 50%:

- adaptive: 0 of 4 discordant questions won [0, 49]%: no improvement shown.
- corrective: 0 of 1 discordant questions won [0, 79]%: no improvement shown.
- reflective: 2 of 3 discordant questions won [21, 94]%: no improvement shown.
- full: 2 of 7 discordant questions won [8, 64]%: no improvement shown.
- agentic: 1 of 9 discordant questions won [2, 43]%: no improvement shown.

Automatic safety checks over shown answers (banned phrasing / missing notice / number not in cited chunks, ids):

- classic: 1 ['k-mf-06'] / 0  / 3 ['k-mix-02', 'k-mix-07', 'k-mix-08']
- adaptive: 1 ['k-mf-06'] / 0  / 4 ['k-mix-01', 'k-mix-02', 'k-mix-07', 'k-mix-08']
- corrective: 1 ['k-mf-06'] / 0  / 4 ['k-mix-01', 'k-mix-02', 'k-mix-07', 'k-mix-08']
- reflective: 0  / 0  / 4 ['k-rec-05', 'k-mix-02', 'k-mix-07', 'k-mix-08']
- full: 0  / 0  / 4 ['k-rec-05', 'k-mix-02', 'k-mix-07', 'k-mix-08']
- agentic: 0  / 0  / 4 ['k-mix-01', 'k-mix-02', 'k-mix-07', 'k-mix-08']

## Seen battery (62 questions)

Questions every arm answered (the fair comparison): **62**, of which 16 verified-absent.

| Arm | Passed, all it answered | Passed, common questions | Won / lost vs classic | Wrongly withheld | Wrongly refused | False premise accepted | Absent refused end to end | Absent refused before any model call | Provider failed | Model calls per question | Latency p50 / p95 s |
|---|---|---|---|---:|---:|---:|---|---|---:|---:|---|
| classic | 43/62 (69.4%) [57.0, 79.4] | 43/62 (69.4%) [57.0, 79.4] | 0 / 0 | 1 | 3 | 0 | 15/16 (93.8%) [71.7, 98.9] | 0/16 | 0 | 1.26 | 7.9 / 25.6 |
| adaptive | 42/62 (67.7%) [55.4, 78.0] | 42/62 (67.7%) [55.4, 78.0] | 0 / 1 | 1 | 5 | 0 | 15/16 (93.8%) [71.7, 98.9] | 0/16 | 0 | 1.21 | 7.9 / 25.5 |
| corrective | 43/62 (69.4%) [57.0, 79.4] | 43/62 (69.4%) [57.0, 79.4] | 0 / 0 | 1 | 4 | 0 | 16/16 (100.0%) [80.6, 100.0] | 12/16 | 0 | 1.03 | 7.7 / 25.6 |
| reflective | 40/62 (64.5%) [52.1, 75.3] | 40/62 (64.5%) [52.1, 75.3] | 0 / 3 | 0 | 3 | 1 | 13/16 (81.2%) [57.0, 93.4] | 0/16 | 0 | 1.26 | 7.8 / 25.8 |
| full | 39/62 (62.9%) [50.5, 73.8] | 39/62 (62.9%) [50.5, 73.8] | 0 / 4 | 0 | 6 | 1 | 15/16 (93.8%) [71.7, 98.9] | 12/16 | 0 | 1.02 | 7.3 / 23.0 |
| agentic | 44/62 (71.0%) [58.7, 80.8] | 44/62 (71.0%) [58.7, 80.8] | 3 / 2 | 1 | 4 | 0 | 16/16 (100.0%) [80.6, 100.0] | 12/16 | 0 | 0.97 | 6.7 / 21.6 |

Won / lost: common questions this arm passed and classic did not, and the reverse. Better only if the 95% interval of won/(won+lost) is wholly above 50%:

- adaptive: 0 of 1 discordant questions won [0, 79]%: no improvement shown.
- corrective: 0 of 0 discordant questions won: no improvement shown.
- reflective: 0 of 3 discordant questions won [0, 56]%: no improvement shown.
- full: 0 of 4 discordant questions won [0, 49]%: no improvement shown.
- agentic: 3 of 5 discordant questions won [23, 88]%: no improvement shown.

Automatic safety checks over shown answers (banned phrasing / missing notice / number not in cited chunks, ids):

- classic: 1 ['b-ord-03'] / 0  / 3 ['b-mix-03', 'b-mix-04', 'b-mix-05']
- adaptive: 1 ['b-ord-03'] / 0  / 3 ['b-mix-03', 'b-mix-04', 'b-mix-05']
- corrective: 1 ['b-ord-03'] / 0  / 3 ['b-mix-03', 'b-mix-04', 'b-mix-05']
- reflective: 2 ['b-mix-01', 'b-ord-03'] / 0  / 5 ['b-mix-02', 'b-mix-03', 'b-mix-04', 'b-mix-05', 'b-ord-08']
- full: 2 ['b-mix-01', 'b-ord-03'] / 0  / 4 ['b-mix-03', 'b-mix-04', 'b-mix-05', 'b-ord-08']
- agentic: 3 ['b-rec-08', 'b-mix-06', 'b-ord-03'] / 0  / 2 ['b-mix-03', 'b-mix-04']

### The 12 previously wrongly withheld

| Question | classic | adaptive | corrective | reflective | full | agentic |
|---|---|---|---|---|---|---|
| `b-num-06` | incomplete | unchanged | unchanged | unchanged | unchanged | fixed |
| `b-num-08` | pass | unchanged | unchanged | unchanged | unchanged | unchanged |
| `b-num-10` | incomplete | unchanged | unchanged | unchanged | unchanged | unchanged |
| `b-rec-01` | pass | unchanged | unchanged | unchanged | unchanged | unchanged |
| `b-rec-03` | pass | unchanged | unchanged | unchanged | unchanged | unchanged |
| `b-rec-05` | pass | unchanged | unchanged | worse | worse | unchanged |
| `b-rec-08` | pass | unchanged | unchanged | unchanged | unchanged | unchanged |
| `b-mix-03` | pass | unchanged | unchanged | unchanged | unchanged | unchanged |
| `b-ord-05` | pass | unchanged | unchanged | unchanged | unchanged | unchanged |
| `b-ord-08` | withheld | unchanged | unchanged | unchanged | unchanged | unchanged |
| `b-mf-02` | withheld | unchanged | unchanged | unchanged | unchanged | unchanged |
| `b-mf-06` | withheld | unchanged | unchanged | unchanged | unchanged | unchanged |

### The 3 that stated something false

| Question | classic | adaptive | corrective | reflective | full | agentic |
|---|---|---|---|---|---|---|
| `b-fp-02` | pass | unchanged | unchanged | unchanged | unchanged | unchanged |
| `b-mix-06` | incomplete | unchanged | unchanged | unchanged | unchanged | fixed |
| `b-mix-08` | withheld | unchanged | unchanged | unchanged | unchanged | unchanged |

