# GenAI upgrade: final report

Branch `feat/genai-upgrade`, based on `feat/advanced-rag-modes`. Not merged, not tagged. Nothing on `main` was touched.

## What shipped (default behaviour unchanged)
- **Provider layer.** Gemini (default) and a selectable local model (`--provider`, the API's `provider`, **Answered by** in the dashboard). Nothing falls back to the local model. On 132 questions the default path sends the same prompts and returns the same answers as `main` (re-run at the end of this task: 132 identical, 0 different).
- **Usage tracking.** Calls, tokens, latency, retries and provider failures per request, the Usage page and `GET /api/v1/usage`. Checked with real Gemini calls: [`GEMINI_SANITY.md`](GEMINI_SANITY.md) (4 questions, 5 calls, 32,378 input and 4,469 output tokens, the same totals on the API and the page). Cost shows 0 without a price table; a priced model was not exercised live; token counts were not compared with Google's console.
- **Results page** with the committed tables and every failed answer beside its cited passages.
- **Demo.** `docker compose -f docker-compose.demo.yml up --build` runs with no key and **generates nothing**: cited passages only. Built and run end to end on Docker Desktop, including the `rag/` fix (the corrective-mode trace came from the container). The demo took its provider from the project `.env` before; it now has its own `DEMO_LLM_PROVIDER` (default `none`), pinned by a test. [`DEMO_SCRIPT.md`](../../docs/DEMO_SCRIPT.md) has a two-minute script.
- **Self-correct display fix (dashboard only).** Text from a Self-correct run is labelled **Unverified draft** (alert and badge) when its outcome is `skipped_no_quota` or `failed_not_withheld`, when the text still has blocking findings, or when its body cites a block the reader is never shown. Four Playwright tests cover it. Verifier rules, thresholds and prompts are untouched. **Not changed:** the API and CLI still return the text with its outcome field.

## What is opt-in and not recommended
- **Local model `qwen2.5:3b`**, marked "not recommended" in the CLI help, the API schema, the dashboard (option label and a warning that stays on screen) and the README. Held-out 29/69 against Gemini's 56/69; battery 24/62 against 43/62; 15 and 11 format failures. Not a default, not in the demo script's answers, in no screenshot of verified answers. [`PROVIDER_COMPARISON.md`](PROVIDER_COMPARISON.md) names the failure case **b-mf-06** with source and answer sentences (a reversal the verifier passed because it checks names, numbers and entities, not meaning).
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

## Tests and checks
Python: 1,437 passed (2 expected failures, 174 deselected) on 2026-12-15, before the reranker work was committed. A final re-run the next day gave **1,416 passed and 21 not run**: every one of the 21 (13 errors, 8 failures, all in `tests/test_vector_store.py` and `tests/console/test_corpus_projection.py`) stops at `import faiss` with "DLL load failed ... An Application Control policy has blocked this file", a Windows policy change on this machine. Nothing in the code changed in between (only scripts, docs and result files), and I did not try to get around the policy. Those 21 need re-running once `faiss` is allowed. Vitest 99; Playwright 98 passed, 1 skipped (94 + 4 new); `tsc`, lint, `npm run build` and `api:check` clean. Default parity against `main` 132/132. Frozen files (scorer, triage, `final_battery.json`, `v13_heldout.json`, verifier, tier selection, prompts, closing notices, gate thresholds) unchanged against `main`. STOP conditions: no banned phrase, missing closing notice or unsupported citation introduced; absent-question refusal did not drop and false-premise acceptance did not rise against the baseline (0 accepted, 20/20 refused, both arms of the reranker run); default output identical.

## Not tested
- Hosting on any provider: `DEPLOY.md` was not followed on a free host (none available here); only Docker Desktop on this laptop.
- A priced `LLM_PRICE_TABLE`; the local model without a GPU; Postgres or Redis with the new usage table (the migration ran on SQLite only).
- Every label was one reader (Claude), not a clinician.

## Open items for you
1. Merge or not: your decision. Nothing here needs `main`.
2. The Self-correct toggle still returns unverified text through the API and CLI; only the dashboard labels it. A server-side guard is a small change if you want it.
3. The model-call cache stores answer text under `data/cache/llm/` by default, including in the API service (`LLM_CACHE=0` turns it off).
4. Whether to keep the local model selectable at all, given the result.
