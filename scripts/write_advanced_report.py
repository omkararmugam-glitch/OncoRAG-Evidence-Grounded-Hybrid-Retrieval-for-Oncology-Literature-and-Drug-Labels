"""ADVANCED_MODES_REPORT.md: the written findings around the tables build_advanced_report.py produced."""
from pathlib import Path

R = Path(__file__).resolve().parents[1] / "evaluation" / "results"

HEAD = """# Advanced modes: what was built, what was measured, what failed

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
"""

(R / "ADVANCED_MODES_REPORT.md").write_text(HEAD + "\n" + (R / "advanced_modes" / "TABLES.md").read_text(encoding="utf-8"), encoding="utf-8")
print("wrote ADVANCED_MODES_REPORT.md")
