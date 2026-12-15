# GenAI upgrade: final report

Branch `feat/genai-upgrade`, based on `feat/advanced-rag-modes`. Not merged, not tagged. Nothing on `main` was touched.

## What shipped (default behaviour unchanged)
- **Provider layer.** Gemini (default) and an experimental local model that is off unless `--allow-experimental` / `ALLOW_EXPERIMENTAL=1` (final pass below). Nothing falls back to the local model. On 132 questions the default path sends the same prompts and returns the same answers as `main` (re-run at the end of this task: 132 identical, 0 different).
- **Usage tracking.** Calls, tokens, latency, retries and provider failures per request, the Usage page and `GET /api/v1/usage`. Checked with real Gemini calls: [`GEMINI_SANITY.md`](GEMINI_SANITY.md) (4 questions, 5 calls, 32,378 input and 4,469 output tokens, the same totals on the API and the page). Cost shows 0 without a price table; a priced model was not exercised live; token counts were not compared with Google's console.
- **Results page** with the committed tables and every failed answer beside its cited passages.
- **Demo.** `docker compose -f docker-compose.demo.yml up --build` runs with no key and **generates nothing**: cited passages only. Built and run end to end on Docker Desktop, including the `rag/` fix (the corrective-mode trace came from the container). The demo took its provider from the project `.env` before; it now has its own `DEMO_LLM_PROVIDER` (default `none`), pinned by a test. [`DEMO_SCRIPT.md`](../../docs/DEMO_SCRIPT.md) has a two-minute script.
- **Self-correct display fix (first version, dashboard only; extended to the API and CLI in the final pass below).** Text from a Self-correct run is labelled **Unverified draft** (alert and badge) when its outcome is `skipped_no_quota` or `failed_not_withheld`, when the text still has blocking findings, or when its body cites a block the reader is never shown. Four Playwright tests cover it. Verifier rules, thresholds and prompts are untouched. **Not changed:** the API and CLI still return the text with its outcome field.

## What is opt-in and not recommended
- **Local model `qwen2.5:3b`** (off by default, see the final pass), marked "not recommended" in the CLI help, the API schema, the dashboard (option label and a warning that stays on screen) and the README. Held-out 29/69 against Gemini's 56/69; battery 24/62 against 43/62; 15 and 11 format failures. Not a default, not in the demo script's answers, in no screenshot of verified answers. [`PROVIDER_COMPARISON.md`](PROVIDER_COMPARISON.md) names the failure case **b-mf-06** with source and answer sentences (a reversal the verifier passed because it checks names, numbers and entities, not meaning).
- **Fine-tuned reranker** (`RERANKER=finetuned`). Source chunk in the top 5: 56/62 against 52/62 (4 gained, 0 lost); end to end on the held-out set 49/68 against 55/68 passed, no difference shown, five extra withheld answers. Rule met on a literal reading, not recommended. [`RESULT.md`](../reranker/RESULT.md).
- **Advanced modes** (previous branch): no mode beat classic.

## What failed or was found
1. **A reversed claim passed verification** (local model, b-mf-06). Led to the coverage scan below.
2. **Verified does not check meaning.** Offline scan of 1,215 stored answers (3,593 distinct cited sentences): 272 flagged by a negation/ordering/rank cue mismatch, every one read by hand: **3 reversals** (1 local; 2 Gemini, both shown to the reader), precision 1.1%, 95% Wilson 0.4 to 3.2. The two Gemini cases: a colonoscopy sentence that turned "no significant reduction" into "a smaller reduction", and a rectal-cancer list headed "before surgery" that includes surgery-first options. **Recall is unmeasured**, so 3 is a floor. [`VERIFIER_COVERAGE.md`](VERIFIER_COVERAGE.md); candidate NLI check in [`V1_1_BACKLOG.md`](../../docs/V1_1_BACKLOG.md) section 10. The heuristic was written after b-mf-06 was found; the table gives the rate with and without it.
3. **The demo would have used Gemini by default** on a machine whose `.env` sets `LLM_PROVIDER=gemini` (compose reads it). Fixed and tested.
4. **The API image had no `rag/`** and would not start; fixed earlier on this branch, re-checked through the demo image.
5. **Gemini 503 "high demand"** interrupted the reranker run twice.

## Calls used
- Local model (provider comparison): 247 calls over 132 questions.
- Gemini, this task: 5 (sanity check) plus 74 successful calls for the reranker end-to-end run (4 more answered from the cache), plus about 20 failed attempts (503 errors).
- Provider-failed in final results: provider comparison 0; reranker run 1 question (k-mf-07), excluded from every rate and never counted as a pass.
- Reranker data: 1,397 questions from the local model (87 min); training 77 min on CPU; no spend.

## Final pass (after the first report)
- **`verified` / `unverified_reason` on every API response**, from one rule (`src/answer_status.py`) that reads the verifier's existing outcome and the citations in the text. It is false when the model's text is shown but verification was off, ran out of calls (`skipped_no_quota`), still failed (`failed_not_withheld`), has blocking findings, or cites a passage that is not shown; true when no model text is returned (retrieval-only, gate refusal, withheld). It is computed in a response validator, so a cached response gets it too. The CLI prints an `UNVERIFIED DRAFT` header in the same cases; the dashboard now just repeats the API field (its own reading of the text is gone). Answer text, verifier rules, thresholds and prompts are unchanged. Honest consequence: the test suite's fake pipeline runs no verifier, so its answers report `verified: false` ("verification was off").
- **Local model off by default.** It is not a CLI choice (`--allow-experimental` adds it), the server answers 403 to `provider: "ollama"` and the dashboard does not offer it unless `ALLOW_EXPERIMENTAL=1` (new additive `experimental_providers` list on `/readyz`; also gates `LLM_PROVIDER=ollama`). The persistent "not recommended" warning stays. The comparison and reranker-data scripts set the flag themselves.
- New tests: 1 API test file (2 tests), 4 in `tests/test_providers.py` (flag, CLI choices, CLI header), 3 Playwright (unverified labels now from the API field, follows-the-API, local option hidden); 2 older Playwright cases were changed to send `verified` and to enable the option.

## Tests and checks (final pass, `.venv`, Python 3.11, 2026-12-16)
- **Python, default run:** 1,451 passed, 2 expected failures, 0 failed, 174 deselected by `pytest.ini` (the `integration` marker). This includes the 21 faiss tests, which run in `.venv` (the earlier block was on the system Python 3.12).
- **Python, integration (`-m integration`, 174 tests):** 163 passed, 7 skipped, 4 failed. **Not a full pass.** By name:
  - `tests/test_vector_store.py::test_qdrant_round_trip_matches_faiss_on_a_tiny_collection`, `::test_qdrant_payload_filter_matches_the_faiss_filter`, `::test_a_stale_qdrant_collection_is_detected_rather_than_served`, `::test_qdrant_count_is_exact_immediately_after_an_upsert`: **need a Qdrant server; not run** (they fail with "Qdrant is not reachable"). With Qdrant up (Docker) in an earlier pass all 5 tests in that file passed.
  - `tests/console/test_parity.py::test_disclaimers_match_and_are_present_in_the_text` failed for one or two of the multi-factor questions on each run, a different one each time (stage III colon; HER2-positive); it also fails on `main` (3 of 20 runs), so it is not from this branch. Cause: when the verifier withholds an answer, the pipeline keeps the discarded draft's `disclaimers_added`, while the API reports `[]` for withheld answers. Test-only fix: withheld answers are now asserted separately (notice present, no draft text, empty disclaimer list). It passes now.
  - The closing-notice drop on the regenerate path: see "Bug found and fixed" below.
  - Skipped (7): 5 in `tests/console/test_corpus_projection.py` (lines 606 to 670, "Postgres not reachable"), 2 in `tests/console/test_parity.py` (a question was not refused by the gate, so nothing deterministic to compare).
- **Web:** Vitest 99 passed; Playwright 100 passed, 1 skipped; `tsc`, lint, build and `api:check` clean.
- Web suites not re-run, no web code changed (after the closing-notice fix and checks; the counts above are from the final pass).
- **Default parity against `main`:** 132 identical, 0 different (re-run in this pass). Frozen files (scorer, triage, `final_battery.json`, `v13_heldout.json`, verifier, tier selection, prompts, notices, thresholds) unchanged against `main`.

## Bug found and fixed: closing notice dropped on regenerated answers (2026-12-16, commit `5a521f2`)
- **What:** when the verifier rejected the first draft and the regenerated draft was shown, the closing notices were rebuilt from the tiers that have passages in the context, not from the sections the answer was written for. A section can be included with no passage left (CAR-T: patient and clinical-reference sections, research and trial passages only), so the medical line ("This describes documented treatment approaches, not a recommendation…") was dropped. The API still listed it as required.
- **Found:** seen once on `main` in the parity test, then 3 of 40 live CAR-T runs (all 3 `regenerated`; 2 of them LLM refusals). Records: `evaluation/results/notice_hunt/`.
- **Fix:** `_verify_answer` gets the first draft's tiers (`sections_included or context_tiers(context)`) for the second draft. Verifier rules, prompts, thresholds and notice text unchanged.
- **Live confirmation after the fix:** 50 runs with the cache bypassed (40 CAR-T, 10 questions that regenerated most in earlier battery runs). **0 of 46 missing** a required notice (shown and withheld answers checked); 4 provider failures (Gemini 503) excluded. 7 runs regenerated, 3 of them in the exact bug shape (sections without passages), all with the medical line. The API's `required` list matched the pipeline's on every shown answer, and the API text equalled the pipeline text on all 50. Records: `evaluation/results/notice_confirm/`; script: `evaluation/scripts/notice_confirm.py`.
- **Every retry path audited:**
  - Regenerate-once (default): the bug; fixed.
  - Self-correct loop: puts back every notice the first draft carried, so the bug cannot happen there; no change.
  - Adaptive, corrective, agentic modes: go through `pipeline.answer`, so they get the fix.
  - Reflective-mode fail-closed (`rag/orchestrator/__init__.py:112`): builds the withheld notice from the context's passage tiers. This is the same rule as the default withheld path (`withheld_answer_text(context_tiers(...))`), which by design carries notices only for the passages still shown, and the API reports no obligation for withheld answers. Not changed; if you want withheld answers to carry the lines for empty sections too, that changes default output and is your call.
- **Tests** (`tests/test_notice_retry_paths.py`, 7, run with a section that has no passages): regenerated answer, regenerated LLM refusal, adaptive, corrective and agentic modes on a regenerated answer (these 5 fail on the old code); the self-correct loop (fails if the loop's restore is removed); a first-draft LLM refusal (permanent guard; that path never had the bug). Plus `tests/test_withhold_path.py::test_a_regenerated_answer_keeps_lines_for_sections_with_no_blocks`.
- **Identity check:** 132 identical, 0 different. Its stand-in model never regenerates, so the live run above is the evidence for this path, not this check.

## README number check (2026-12-16)
Every README line with a fraction, decimal, percentage or comma-separated count was matched mechanically against committed files; the 7 lines whose numbers did not all appear in one file, and the claims that come from live model runs, were checked by hand. Fixed:
- Wikipedia tier "54% … (178,843 raw words → 82,315 clean)": in no committed file (only in the README since its first commit). Numbers removed.
- "Answerable questions wrongly refused: 2/60, q39 by the gate (−3.18)": the committed measurement is 1/59 (q39 at −3.58; −3.18 is q50) in `gate_scores.json` and `CARRY_OVER_VERIFICATION.md`; q32's model refusal has no kept output. Corrected to 1/59, q32 not counted.
- q32's answering chunk "passed the gate at −6.41": no committed record. Number removed.
- Test counts "1,344" and "1,308": stale. Now 1,451 (this report).
Limit: the mechanical match shows a number appears in a committed file, not that it means the same thing there; lines that passed it were not all read by hand.

## Not tested
- Hosting on any provider: `DEPLOY.md` was not followed on a free host (none available here); only Docker Desktop on this laptop.
- A priced `LLM_PRICE_TABLE`; the local model without a GPU; Postgres or Redis with the new usage table (the migration ran on SQLite only).
- Every label was one reader (Claude), not a clinician.

## Open items for you
1. Merge or not: your decision. Nothing here needs `main`.
2. The Self-correct toggle still returns the text as generated; the API, CLI and dashboard now label it. Nothing withholds it.
3. The model-call cache stores answer text under `data/cache/llm/` by default, including in the API service (`LLM_CACHE=0` turns it off).
4. Postgres and Qdrant tests that need those servers running (listed by name above).
5. Withheld answers carry notices only for tiers with shown passages; changing it would alter default output; left unchanged; open item.
