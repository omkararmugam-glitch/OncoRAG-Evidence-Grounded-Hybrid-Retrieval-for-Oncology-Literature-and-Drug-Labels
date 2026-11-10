# Retrieval Coverage Sweep

Generated: 2026-09-11T20:24:00.485597+00:00

One question per document, 24 documents. Each runs the full pipeline (dense -> BM25 -> RRF -> rerank -> tier gate -> citation).

- **24/24 passed**  (0 of them marginal)
- Tier threshold: -3.00 (global gate -6.00)
- `threshold_margin` = rerank score minus the **tier** threshold, which is the gate that decides whether a document can be cited.

| Document | Tier | Dense | BM25 | Survived rerank | Rerank score | Margin | Cited | Result |
| --- | --- | ---: | ---: | :-: | ---: | ---: | :-: | --- |
| `acute_myeloid_leukemia` | patient_facing | r1 | r1 | yes | +9.98 | +12.98 | n/a | PASS |
| `breast_cancer` | patient_facing | r1 | r1 | yes | +9.05 | +12.05 | n/a | PASS |
| `colon_cancer` | patient_facing | r2 | r1 | yes | +8.66 | +11.66 | n/a | PASS |
| `hodgkin_lymphoma` | patient_facing | r1 | r1 | yes | +8.78 | +11.78 | n/a | PASS |
| `melanoma` | patient_facing | r3 | r1 | yes | +2.81 | +5.82 | n/a | PASS |
| `non_small_cell_lung_cancer` | patient_facing | r5 | r1 | yes | +9.46 | +12.46 | n/a | PASS |
| `pancreatic_cancer` | patient_facing | r2 | r1 | yes | +8.54 | +11.54 | n/a | PASS |
| `prostate_cancer` | patient_facing | r1 | r1 | yes | +8.41 | +11.41 | n/a | PASS |
| `breast_cancer` | clinical_reference | r1 | r1 | yes | +7.24 | +10.24 | n/a | PASS |
| `non_small_cell_lung_cancer` | clinical_reference | r1 | r2 | yes | +9.11 | +12.11 | n/a | PASS |
| `colon_cancer` | clinical_reference | r1 | r3 | yes | +5.57 | +8.57 | n/a | PASS |
| `prostate_cancer` | clinical_reference | r2 | r2 | yes | +5.30 | +8.30 | n/a | PASS |
| `acute_myeloid_leukemia` | clinical_reference | r1 | r3 | yes | +7.74 | +10.74 | n/a | PASS |
| `hodgkin_lymphoma` | clinical_reference | r1 | r1 | yes | +6.41 | +9.41 | n/a | PASS |
| `pancreatic_cancer` | clinical_reference | r1 | r1 | yes | +7.00 | +10.00 | n/a | PASS |
| `melanoma` | clinical_reference | r1 | r1 | yes | +6.91 | +9.90 | n/a | PASS |
| `cancer_biomarker` | wikipedia_general | r1 | r1 | yes | +10.10 | +13.10 | n/a | PASS |
| `cancer_immunotherapy` | wikipedia_general | r1 | r9 | yes | +8.59 | +11.59 | n/a | PASS |
| `cancer_staging` | wikipedia_general | r1 | r8 | yes | +8.81 | +11.81 | n/a | PASS |
| `chemotherapy` | wikipedia_general | r1 | r12 | yes | +5.33 | +8.34 | n/a | PASS |
| `metastasis` | wikipedia_general | r1 | r5 | yes | +8.19 | +11.19 | n/a | PASS |
| `oncology` | wikipedia_general | r1 | r1 | yes | +6.60 | +9.60 | n/a | PASS |
| `radiation_therapy` | wikipedia_general | r1 | no | yes | +7.81 | +10.81 | n/a | PASS |
| `targeted_therapy` | wikipedia_general | r1 | r6 | yes | +10.04 | +13.04 | n/a | PASS |

## By tier

| Tier | Passed | Marginal |
| --- | ---: | ---: |
| patient_facing | 8/8 | 0 |
| clinical_reference | 8/8 | 0 |
| wikipedia_general | 8/8 | 0 |

## Failures

None.

