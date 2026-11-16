# Retrieval Coverage Sweep

Generated: 2026-11-16T12:25:55.895173+00:00

One question per document, 24 documents. Each runs the full pipeline (dense -> BM25 -> RRF -> rerank -> tier gate -> citation).

- **23/24 passed**  (0 of them marginal)
- Tier threshold: -3.00 (global gate -6.00)
- `threshold_margin` = rerank score minus the **tier** threshold, which is the gate that decides whether a document can be cited.

| Document | Tier | Dense | BM25 | Survived rerank | Rerank score | Margin | Cited | Result |
| --- | --- | ---: | ---: | :-: | ---: | ---: | :-: | --- |
| `acute_myeloid_leukemia` | patient_facing | r3 | r2 | yes | +9.98 | +12.98 | n/a | PASS |
| `breast_cancer` | patient_facing | r2 | r1 | yes | +9.05 | +12.05 | n/a | PASS |
| `colon_cancer` | patient_facing | r11 | r1 | yes | +8.66 | +11.66 | n/a | PASS |
| `hodgkin_lymphoma` | patient_facing | r3 | r6 | yes | +8.78 | +11.78 | n/a | PASS |
| `melanoma` | patient_facing | no | r7 | yes | +2.81 | +5.82 | n/a | PASS |
| `non_small_cell_lung_cancer` | patient_facing | no | r2 | yes | +9.46 | +12.46 | n/a | PASS |
| `pancreatic_cancer` | patient_facing | r5 | r1 | yes | +8.54 | +11.54 | n/a | PASS |
| `prostate_cancer` | patient_facing | r6 | r9 | yes | +8.41 | +11.41 | n/a | PASS |
| `breast_cancer` | clinical_reference | r4 | r1 | yes | +7.24 | +10.24 | n/a | PASS |
| `non_small_cell_lung_cancer` | clinical_reference | r4 | r4 | yes | +9.11 | +12.11 | n/a | PASS |
| `colon_cancer` | clinical_reference | r2 | r13 | yes | +5.57 | +8.57 | n/a | PASS |
| `prostate_cancer` | clinical_reference | r7 | r4 | no | +5.26 | +8.26 | n/a | **FAIL** |
| `acute_myeloid_leukemia` | clinical_reference | r3 | r20 | yes | +7.74 | +10.74 | n/a | PASS |
| `hodgkin_lymphoma` | clinical_reference | r8 | r4 | yes | +6.41 | +9.41 | n/a | PASS |
| `pancreatic_cancer` | clinical_reference | r5 | r2 | yes | +7.00 | +10.00 | n/a | PASS |
| `melanoma` | clinical_reference | no | r4 | yes | +1.87 | +4.87 | n/a | PASS |
| `cancer_biomarker` | wikipedia_general | r1 | r13 | yes | +10.10 | +13.10 | n/a | PASS |
| `cancer_immunotherapy` | wikipedia_general | r2 | no | yes | +8.59 | +11.59 | n/a | PASS |
| `cancer_staging` | wikipedia_general | r1 | r4 | yes | +8.81 | +11.81 | n/a | PASS |
| `chemotherapy` | wikipedia_general | r3 | no | yes | +5.33 | +8.34 | n/a | PASS |
| `metastasis` | wikipedia_general | r1 | no | yes | +8.19 | +11.19 | n/a | PASS |
| `oncology` | wikipedia_general | r1 | no | yes | +6.60 | +9.60 | n/a | PASS |
| `radiation_therapy` | wikipedia_general | r3 | no | yes | +7.81 | +10.81 | n/a | PASS |
| `targeted_therapy` | wikipedia_general | r1 | r18 | yes | +10.04 | +13.04 | n/a | PASS |

## By tier

| Tier | Passed | Marginal |
| --- | ---: | ---: |
| patient_facing | 8/8 | 0 |
| clinical_reference | 7/8 | 0 |
| wikipedia_general | 8/8 | 0 |

## Failures, by stage

| Document | Stage | Dense | BM25 | Score | Question |
| --- | --- | ---: | ---: | ---: | --- |
| `prostate_cancer` | RERANK stage - reached candidates but was out-scored (reranking problem) | 7 | 4 | 5.257 | What is the Gleason score in prostate cancer? |

