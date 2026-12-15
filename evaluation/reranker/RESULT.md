# Fine-tuned reranker: result

Pre-registration: [`plan.md`](plan.md). Fine-tuned `cross-encoder/ms-marco-MiniLM-L-6-v2`; seed 13; 1,267 training and 130 validation questions split by document (1,397 questions written by `qwen2.5:3b`, 0 leaks against 1,111 evaluation questions and 575 evaluation documents); 2 epochs; validation top-1 0.80 before, 0.885 after epoch 1, 0.892 after epoch 2. Opt-in only: `RERANKER=finetuned` reorders the reranked candidates and keeps the base model's scores, so the relevance gate and every threshold are unchanged; the default is `base`.

## Cost
Question generation 87 min on the laptop GPU (local model, no quota); training 77 min on CPU (the first attempt was killed by a session end and re-run from scratch); no money spent; Gemini calls for the end-to-end run: one per question that reached the model, up to two with a regeneration. Gemini returned 503 errors during the run; those questions were retried and the one still failing is counted provider-failed, never as a pass.

## 1. Retrieval (62 held-back chunk-grounded questions, model-written)
| | Base | Fine-tuned |
|---|---:|---:|
| Source chunk in top 5 | 52/62 | 56/62 |
| MRR | 0.696 | 0.732 |

Top 5: 4 won, 0 lost, won-share interval [0.51, 1.00]: **better** (the pre-registered rule's part (a) is met). Reciprocal rank: 13 won, 5 lost, [0.49, 0.88]: no difference shown. Source: [`retrieval_results.json`](retrieval_results.json).

## 2. End to end (70 held-out questions, Gemini, one run each, one reader)
68 questions were answered in both arms (1 provider-failed in the fine-tuned arm, excluded).

| | Base | Fine-tuned |
|---|---:|---:|
| Passed | 55/68 | 49/68 |
| False premise accepted | 0 | 0 |
| Absent-subject questions refused (20) | 20 | 20 |
| Shown answers judged wrong | 0 | 0 |
| Banned phrase / missing notice | 1 / 0 | 0 / 0 |

Paired: 2 won, 8 lost (won-share interval [0.06, 0.51]). The interval reaches 0.51, so the rule's "worse" verdict is not triggered: **no difference shown**, with a point estimate 6 passes lower. Five of the eight losses are answers withheld by the verifier (the base run was not) and three lost the mined value. 4 of 68 questions had the same context in both arms, so most differences come from different retrieved text plus Gemini's run-to-run variation; one run each cannot separate them. The unsupported-number check flags 4 answers (k-mix-02, -03, -07, -08), all denying the fabricated figure; the base run has the same flag on three of them.

## Decision
The pre-registered rule is met on a literal reading, so it stays available as an **opt-in** (`RERANKER=finetuned`), **not recommended**: it improved retrieval on model-written questions and showed no end-to-end benefit on the held-out set (49 against 55 passed, not significant). The default is unchanged. Limits: model-written training and test questions, one reader, one Gemini run per question. Files: [`end_to_end.json`](../results/reranker/end_to_end.json), [`training.json`](training.json).
