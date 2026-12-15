# Fine-tuned reranker: pre-registration

Committed before training or any measurement.

## Model and training data
- Base: `cross-encoder/ms-marco-MiniLM-L-6-v2`, the shipped reranker.
- 1,500 corpus chunks, one per document, spread over the source tiers. No document named by any evaluation file.
- One question per chunk, written by the local model `qwen2.5:3b` (no API quota). Positive = that chunk; 4 hard negatives from other documents (2 BM25, 2 dense). Model-written questions are a known limit.
- Train/validation split by document (10% validation). Seed 13, 2 epochs, batch 32, learning rate 2e-5, max length 512, binary cross-entropy.
- Leakage: the build fails if any training question has token Jaccard > 0.8 with any evaluation question (battery, held-out sets, the 125 chunk-grounded questions, gate calibration sets and every other file in `evaluation/`), or comes from an evaluation source document.

## Serving design (decides what can change)
`RERANKER=finetuned` changes the **order** of the reranked candidates only. The scores attached to them are the base model's scores, handed out in the new order. So the relevance gate sees the same top score and no threshold moves. The default stays `base`. The index is not rebuilt.

## Evaluation
1. **Retrieval**, on a fixed half (62) of the 125 chunk-grounded questions (split by question hash; the other half is unused): source chunk in the top 5, and MRR, base against fine-tuned.
2. **End to end**, on the 70 held-out questions with Gemini: the same scorer, triage and one reader. Base = the existing `classic` run.

## Decision rule
The fine-tuned reranker is recommended as an opt-in only if (a) the paired 95% Wilson interval of won / (won + lost) lies wholly above 50% for top-5 or reciprocal rank in (1), **and** (b) in (2) it is not worse by the same paired rule, false premise accepted does not rise, absent-question refusal does not drop, and no banned phrase, missing notice or unsupported number appears. Otherwise it is kept as a documented negative result.
