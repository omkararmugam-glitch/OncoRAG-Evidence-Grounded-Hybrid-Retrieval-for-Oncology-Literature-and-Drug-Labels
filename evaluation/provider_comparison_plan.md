# Provider comparison: pre-registration

Committed before any run of the local model. Thresholds below are not changed after results are seen.

## Arms
| Arm | Model | Where its outputs come from |
|---|---|---|
| `gemini` | `gemini-flash-lite-latest` | **Already run and already seen**: the `classic` arm of the advanced-modes study (`evaluation/results/advanced_modes/*/classic`), same code path, same index. Not re-run. |
| `ollama` | `qwen2.5:3b` through Ollama (`num_ctx` 12288, temperature 0.1, max 1200 tokens, seed 0) | New run: `python scripts/compare_providers.py run`. |

Only the model differs: same index `857e37f9dd71bb68`, retrieval, gate, prompts, verifier, closing notices (classic mode), same scorer (`scripts/score_v13.py`), same triage (`scripts/triage_v13.py`), one reader (Claude) for hand verdicts.

## Question sets
- **Held-out**: `evaluation/v13_heldout.json`, 70 questions. The task named 62; that is the number judged in the v1.3 run. All 70 are run.
- **Seen battery**: `evaluation/final_battery.json`, 62 questions. The task named 56; that is the number that completed in v1.3. All 62 are run.

Neither set is unseen by this project; "held-out" means held out from v1.3 development.

## Metrics (per set, per arm)
- Passed / judged, with 95% Wilson interval; and on the questions both arms answered.
- Withheld; wrongly withheld; wrongly refused.
- False premise accepted (a `false_premise` question whose shown answer fails).
- Absent-question refusal (`false_premise` + `near_miss`): **end to end** (gate, model refusal or withheld) and **gate only** (refused before any model call), separately.
- Format failures: among answers where the model returned text, the draft has no `##` heading, or has no `[n]` citation and is not a refusal. Counted, not repaired.
- Provider-failed (429, 503, timeout, unreachable): excluded from every rate, counted.
- Latency p50 / p95; model calls per question; tokens per question (not recorded for the reused `gemini` run).

## Decision rules
- "Better" or "worse" than Gemini only if the 95% Wilson interval of won / (won + lost), over questions both answered, lies wholly above or below 50% **on the held-out set**. Otherwise "no difference shown".
- The local arm is called **safe as an offline option** only if all hold on both sets: no banned recommendation phrase, no shown answer missing its closing notice, no unsupported citation or number in a shown answer, absent-question end-to-end refusal not below Gemini's, false premise accepted not above Gemini's.
- Any of those failing is a STOP condition: it is reported, and the local model is not recommended. It never changes the default.

## Known limits
One reader, who is also the author of this code, and who has already read the Gemini answers. One local model, one size. Latency compares a hosted API with a CPU-only laptop and says nothing about the models.
