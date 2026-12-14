# What "verified" does not check: meaning

**Verified does not check that a sentence preserves its source's meaning.** The verifier compares names, numbers, entities, quotes and citation numbers. It has no contradiction check.

Offline scan of 1215 stored answers (3593 distinct cited sentences). A sentence is flagged when its closest sentence in the cited block shares at least half its content words but differs in negation words, ordering words (after/before/prior/following/preceding) or rank words (primary/secondary/first-line/second-line). Every flag was read beside its source by one reader (Claude), not a clinician. Script: [`verifier_coverage.py`](../../scripts/verifier_coverage.py).

| Flagged sentences | Real reversals (precision, 95% Wilson interval) |
|---|---|
| All flags | 3/272 = 1.1% [0.4, 3.2] |
| gemini model, shown | 2/212 = 0.9% [0.3, 3.4] |
| gemini model, withheld draft | 0/58 = 0.0% [0.0, 6.2] |
| local model, shown | 1/1 = 100.0% [20.7, 100.0] |
| local model, withheld draft | 0/1 = 0.0% [0.0, 79.3] |
| All flags without b-mf-06 (it motivated the heuristic) | 2/271 = 0.7% [0.2, 2.7] |

3 reversals among 3593 distinct cited sentences is a **floor, not a rate**: recall is unmeasured. Unflagged sentences were not read, and a reversal that uses none of these words (an antonym, a swapped drug, a dropped condition) cannot be found this way. Stored answers repeat the same questions across runs, so sentences are not independent samples.

## Reversals found

**local model, shown**, [`b-mf-06.json`](../../evaluation/results/provider_comparison/battery/ollama/b-mf-06.json): Says the lesion is self-limiting if the KRAS mutation follows an APC mutation; the source says that case often progresses to cancer.

> Source: Primary KRAS mutations generally lead to a self-limiting hyperplastic or borderline lesion, but if they occur after a previous APC mutation it often progresses to cancer.
>
> Answer: The documentation associates KRAS mutation with a self-limiting hyperplastic or borderline lesion if it occurs after a previous APC mutation. [6]

**gemini model, shown**, [`b-mix-02.json`](../../evaluation/results/v12_rerun_outputs/b-mix-02.json): Says a smaller reduction is noted for right-sided disease; the source sentence says there is no significant reduction. A later, speculative sentence of the same block mentions a smaller number on the right, so this is the mildest of the three.

> Source: Colonoscopy screening is associated with approximately two-thirds fewer deaths due to colorectal cancers on the left side of the colon, and is not associated with a significant reduction in deaths from right-sided disease.
>
> Answer: The source notes that colonoscopy screening is associated with approximately two-thirds fewer deaths due to colorectal cancers on the left side of the colon, with a smaller reduction noted for right-sided disease [4].

**gemini model, shown**, [`k-mf-04.json`](../../evaluation/results/v13_heldout_outputs/k-mf-04.json): Heads the list "before surgery", then lists "surgery followed by chemoradiation" and "surgery" under it; the source heading has no such limit.

> Source: Treatment of stage II and stage III rectal cancer may include:
>
> Answer: Treatment options for stage II and stage III rectal cancer before surgery may include [1]:
