# Gemini sanity check on feat/genai-upgrade

Four real questions on 2026-12-15, `gemini-flash-lite-latest`, through the Docker demo (index `0bfdddc5d1afa2f5`, 21 documents), `provider: "gemini"`, cache bypassed. This checks the plumbing, not answer quality.

| Question | Outcome | Model calls | Input tokens | Output tokens |
|---|---|---:|---:|---:|
| What does the capecitabine label say about DPD deficiency testing? | passed | 1 | 6,117 | 1,317 |
| What is the recommended dose of imatinib for chronic phase CML? | passed | 1 | 6,177 | 380 |
| How is stage IV colon cancer treated? | withheld | 2 | 13,557 | 1,590 |
| What is the recommended dose of ceritinib for stage IV prostate cancer? | the model said the documents do not contain it | 1 | 6,527 | 1,182 |
| **Total** | | **5** | **32,378** | **4,469** |

- `GET /api/v1/usage` and the Usage page showed the same 5 calls, 32,378 input and 4,469 output tokens. Provider-failed 0, retries 0.
- Gemini requests: latency p50 7.5 s, p95 8.6 s (4 requests).
- Estimated cost showed 0 because no `LLM_PRICE_TABLE` was set. A non-zero price was not exercised live.
- Token counts are what the API reported; they were not compared with Google's console.
