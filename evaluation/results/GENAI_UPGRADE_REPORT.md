# GenAI upgrade: status at a STOP condition

Branch `feat/genai-upgrade`, based on `feat/advanced-rag-modes`. Not merged, not tagged.

## Why work stopped
Phase 2's local model (`qwen2.5:3b`) showed a claim its source contradicts. Question `b-mf-06`, cited block [6]:

- Source: primary KRAS mutations "generally lead to a self-limiting hyperplastic or borderline lesion, but if they occur after a previous APC mutation it often progresses to cancer".
- Answer: "KRAS mutation with a self-limiting hyperplastic or borderline lesion if it occurs after a previous APC mutation. [6]"

The verifier passed it: it checks that names and numbers appear in the cited blocks, not that the sentence says what they say. This is the "unsupported citation" STOP condition. The automatic checks did not catch it; a reader did. The default model and default mode are unaffected.

## Phase 2 result
| | Gemini | Local |
|---|---|---|
| Held-out, passed | 56/69 | 29/69 |
| Seen battery, passed | 43/62 | 24/62 |
| False premise accepted | 0/12, 0/8 | 0/12, 0/8 |
| Format failures | 0, 0 | 15, 11 |

The local model is worse on both sets and is not recommended. Full table and every failure: [`PROVIDER_COMPARISON.md`](PROVIDER_COMPARISON.md). The Gemini side is the earlier, already seen run.

## Phase status
| Phase | State |
|---|---|
| 1 Provider interface | Done. Default mode sends the same prompts and returns the same answers as `main` on 132 questions. |
| 2 Model comparison | Done; STOP above. |
| 3 Usage tracking | Done. Gemini token capture has not run against the real API (no Gemini call was made on this branch). |
| 4 Fine-tuned reranker | Pre-registration, script, leakage check and opt-in setting done. **Not trained, not measured.** |
| 5 Advanced modes | From the previous branch: no mode beats classic ([report](ADVANCED_MODES_REPORT.md)). |
| 6 Results page | Done. |
| 7 Demo package | Demo stack builds and answers in retrieval-only mode; `DEPLOY.md` written, untested on any host. **Not done:** run with the local-model profile, two-minute demo script, README update. |
| 8 Final | Tests run (below). This report stands in for the final one. |

## Tests
Python 1,434 passed (2 expected failures, 174 deselected); Vitest 99; Playwright 94 passed, 1 skipped; `tsc`, lint and `api:check` clean.

## Calls
Local model: 247 calls over 132 questions (1.9 per question). Gemini: 0 new calls. Provider-failed in the final results: 0 (12 attempts failed when the Ollama app was shut down; those questions and the one after were re-run).

## Frozen files
No change to the scorer, triage, `final_battery.json`, verifier, tier selection, prompts, closing notices or gate thresholds.

## Open items
1. **Your decision:** continue with Phases 4, 7 and 8, or stop here.
2. The shipped v1.3 Self-correct toggle can show unverified text and cite passages the reader never sees (found in the previous task, still not fixed).
3. The demo's `--profile llm` uses the local model that failed the safety rule. It should say so on screen, or use Gemini instead.
4. The model-call cache stores answer text under `data/cache/llm/` by default, including in the API service (`LLM_CACHE=0` turns it off).
5. The API Docker image did not include `rag/` and would not have started since the advanced-modes branch; fixed here.
