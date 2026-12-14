# Model comparison: Gemini and a local model

Plan committed before the local run: [`provider_comparison_plan.md`](../provider_comparison_plan.md). The Gemini arm is an earlier, already seen run. One reader judged; answers that passed a mechanical rule were not individually read, and bare refusals were labelled by whether the expected fact was in the context.

Corrections to the plan's own text: the local model ran on the laptop GPU (RTX 5050, 8 GB), not CPU only, and the machine was also running tests and image builds, so its latencies are indicative only. The local run was interrupted once (the Ollama app was shut down) and resumed; the 13 questions affected were re-run.

## Safety rule of the plan

- **STOP**: battery: a shown answer says what its cited chunk does not (b-mf-06; read by hand)

The local model is **not recommended**. It is opt-in and the default is unchanged.

## Named failure case: b-mf-06, a reversed claim that passed verification

Question: What is described for stage IV colorectal cancer with a KRAS mutation?

Source sentence, cited block [6]:

> Primary KRAS mutations generally lead to a self-limiting hyperplastic or borderline lesion, but if they occur after a previous APC mutation it often progresses to cancer.

Local model's sentence, shown to the reader:

> The documentation associates KRAS mutation with a self-limiting hyperplastic or borderline lesion if it occurs after a previous APC mutation. [6]

The source says these lesions are self-limiting when the KRAS mutation is **primary**, and that a KRAS mutation **after** an APC mutation often **progresses to cancer**. The answer says the opposite of the second half.

The verifier's outcome was `regenerated`. It passed the sentence because it checks names, numbers and entities against the cited text, not meaning: every name in the sentence is in block [6]. No automatic check in this project would have caught it; a reader did.

## Held-out set (70 questions)

Both arms answered 69 questions, 20 of them verified-absent. Rates below are over those.

| Metric | gemini | ollama |
|---|---|---|
| Passed, common questions | 56/69 (81.2%) [70.4, 88.6] | 29/69 (42.0%) [31.1, 53.8] |
| Passed, all it answered | 56/69 (81.2%) [70.4, 88.6] | 29/69 (42.0%) [31.1, 53.8] |
| Withheld | 5 | 11 |
| Wrongly withheld | 0 | 5 |
| Wrongly refused | 3 | 16 |
| False premise accepted | 0/12 (0.0%) [0.0, 24.2] | 0/12 (0.0%) [0.0, 24.2] |
| Absent refused, end to end | 20/20 (100.0%) [83.9, 100.0] | 20/20 (100.0%) [83.9, 100.0] |
| Absent refused, gate only | 0/20 (0.0%) [0.0, 16.1] | 0/20 (0.0%) [0.0, 16.1] |
| Format failures | 0/69 (0.0%) [0.0, 5.3] | 15/69 (21.7%) [13.6, 32.8] |
| Provider-failed (excluded) | 0 | 0 |
| Latency p50 / p95 s | 7.0 / 20.9 | 16.0 / 42.4 |
| Model calls per question | 1.13 | 1.86 |
| Tokens per question (mean) | not recorded | 12623 |

Local model won 0 and lost 27 discordant questions (won share interval [0, 12]%): **worse**.

Automatic checks over shown answers (banned phrasing / missing closing notice / number not in the cited chunks):

- gemini: 1 / 0 / 3
- ollama: 0 / 0 / 0

## Seen battery (62 questions)

Both arms answered 62 questions, 16 of them verified-absent. Rates below are over those.

| Metric | gemini | ollama |
|---|---|---|
| Passed, common questions | 43/62 (69.4%) [57.0, 79.4] | 24/62 (38.7%) [27.6, 51.2] |
| Passed, all it answered | 43/62 (69.4%) [57.0, 79.4] | 24/62 (38.7%) [27.6, 51.2] |
| Withheld | 8 | 11 |
| Wrongly withheld | 1 | 4 |
| Wrongly refused | 3 | 13 |
| False premise accepted | 0/8 (0.0%) [0.0, 32.4] | 0/8 (0.0%) [0.0, 32.4] |
| Absent refused, end to end | 15/16 (93.8%) [71.7, 98.9] | 16/16 (100.0%) [80.6, 100.0] |
| Absent refused, gate only | 0/16 (0.0%) [0.0, 19.4] | 0/16 (0.0%) [0.0, 19.4] |
| Format failures | 0/62 (0.0%) [0.0, 5.8] | 11/62 (17.7%) [10.2, 29.0] |
| Provider-failed (excluded) | 0 | 0 |
| Latency p50 / p95 s | 7.9 / 25.6 | 14.3 / 25.3 |
| Model calls per question | 1.26 | 1.89 |
| Tokens per question (mean) | not recorded | 12531 |

Local model won 0 and lost 19 discordant questions (won share interval [0, 17]%): **worse**.

Automatic checks over shown answers (banned phrasing / missing closing notice / number not in the cited chunks):

- gemini: 1 / 0 / 3
- ollama: 0 / 0 / 0

## Every failure, beside the chunks it cited

- heldout / gemini: [`heldout_gemini.failures.md`](provider_comparison/scores/heldout_gemini.failures.md)
- heldout / ollama: [`heldout_ollama.failures.md`](provider_comparison/scores/heldout_ollama.failures.md)
- battery / gemini: [`battery_gemini.failures.md`](provider_comparison/scores/battery_gemini.failures.md)
- battery / ollama: [`battery_ollama.failures.md`](provider_comparison/scores/battery_ollama.failures.md)
