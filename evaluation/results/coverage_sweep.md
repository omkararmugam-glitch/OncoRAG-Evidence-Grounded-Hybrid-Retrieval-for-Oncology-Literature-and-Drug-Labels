# Retrieval Coverage Sweep

Generated: 2026-11-10T14:53:04.946859+00:00

One question per document, 24 documents. Each runs the full pipeline (dense -> BM25 -> RRF -> rerank -> tier gate -> citation).

- **0/24 passed**  (0 of them marginal)
- Tier threshold: -3.00 (global gate -6.00)
- `threshold_margin` = rerank score minus the **tier** threshold, which is the gate that decides whether a document can be cited.

| Document | Tier | Dense | BM25 | Survived rerank | Rerank score | Margin | Cited | Result |
| --- | --- | ---: | ---: | :-: | ---: | ---: | :-: | --- |
| `acute_myeloid_leukemia` | patient_facing | r3 | r2 | yes | +9.98 | +12.98 | no | **FAIL** |
| `breast_cancer` | patient_facing | r2 | r1 | yes | +9.05 | +12.05 | no | **FAIL** |
| `colon_cancer` | patient_facing | r11 | r1 | yes | +8.66 | +11.66 | no | **FAIL** |
| `hodgkin_lymphoma` | patient_facing | r3 | r6 | yes | +8.78 | +11.78 | no | **FAIL** |
| `melanoma` | patient_facing | no | r7 | yes | +2.81 | +5.82 | no | **FAIL** |
| `non_small_cell_lung_cancer` | patient_facing | no | r2 | yes | +9.46 | +12.46 | no | **FAIL** |
| `pancreatic_cancer` | patient_facing | r5 | r1 | yes | +8.54 | +11.54 | no | **FAIL** |
| `prostate_cancer` | patient_facing | r6 | r9 | yes | +8.41 | +11.41 | no | **FAIL** |
| `breast_cancer` | clinical_reference | r4 | r1 | yes | +7.24 | +10.24 | no | **FAIL** |
| `non_small_cell_lung_cancer` | clinical_reference | r4 | r4 | yes | +9.11 | +12.11 | no | **FAIL** |
| `colon_cancer` | clinical_reference | r2 | r13 | yes | +5.57 | +8.57 | no | **FAIL** |
| `prostate_cancer` | clinical_reference | r7 | r4 | no | +5.30 | +8.30 | no | **FAIL** |
| `acute_myeloid_leukemia` | clinical_reference | r3 | r20 | yes | +7.74 | +10.74 | no | **FAIL** |
| `hodgkin_lymphoma` | clinical_reference | r8 | r4 | yes | +6.41 | +9.41 | no | **FAIL** |
| `pancreatic_cancer` | clinical_reference | r5 | r2 | yes | +7.00 | +10.00 | no | **FAIL** |
| `melanoma` | clinical_reference | no | r4 | yes | +2.01 | +5.01 | no | **FAIL** |
| `cancer_biomarker` | wikipedia_general | r1 | r13 | yes | +10.10 | +13.10 | no | **FAIL** |
| `cancer_immunotherapy` | wikipedia_general | r2 | no | yes | +8.59 | +11.59 | no | **FAIL** |
| `cancer_staging` | wikipedia_general | r1 | r4 | yes | +8.81 | +11.81 | no | **FAIL** |
| `chemotherapy` | wikipedia_general | r3 | no | yes | +5.33 | +8.34 | no | **FAIL** |
| `metastasis` | wikipedia_general | r1 | no | yes | +8.19 | +11.19 | no | **FAIL** |
| `oncology` | wikipedia_general | r1 | no | yes | +6.60 | +9.60 | no | **FAIL** |
| `radiation_therapy` | wikipedia_general | r3 | no | yes | +7.81 | +10.81 | no | **FAIL** |
| `targeted_therapy` | wikipedia_general | r1 | r16 | yes | +10.04 | +13.04 | no | **FAIL** |

## By tier

| Tier | Passed | Marginal |
| --- | ---: | ---: |
| patient_facing | 0/8 | 0 |
| clinical_reference | 0/8 | 0 |
| wikipedia_general | 0/8 | 0 |

## Failures, by stage

| Document | Stage | Dense | BM25 | Score | Question |
| --- | --- | ---: | ---: | ---: | --- |
| `acute_myeloid_leukemia` | GENERATION stage - reached the prompt but the model did not cite it | 3 | 2 | 9.981 | What are the signs and symptoms of acute myeloid leukemia? |
| `breast_cancer` | GENERATION stage - reached the prompt but the model did not cite it | 2 | 1 | 9.051 | What are the symptoms of breast cancer? |
| `colon_cancer` | GENERATION stage - reached the prompt but the model did not cite it | 11 | 1 | 8.659 | What tests are used to diagnose colon cancer? |
| `hodgkin_lymphoma` | GENERATION stage - reached the prompt but the model did not cite it | 3 | 6 | 8.781 | What are the signs of Hodgkin lymphoma? |
| `melanoma` | GENERATION stage - reached the prompt but the model did not cite it | no | 7 | 2.815 | What are the warning signs of melanoma? |
| `non_small_cell_lung_cancer` | GENERATION stage - reached the prompt but the model did not cite it | no | 2 | 9.456 | What is the main risk factor for non-small cell lung cancer? |
| `pancreatic_cancer` | GENERATION stage - reached the prompt but the model did not cite it | 5 | 1 | 8.542 | What are the signs of pancreatic cancer? |
| `prostate_cancer` | GENERATION stage - reached the prompt but the model did not cite it | 6 | 9 | 8.41 | What tests are used to check for prostate cancer? |
| `breast_cancer` | GENERATION stage - reached the prompt but the model did not cite it | 4 | 1 | 7.236 | What is the histopathological classification of breast cancer? |
| `non_small_cell_lung_cancer` | GENERATION stage - reached the prompt but the model did not cite it | 4 | 4 | 9.112 | What are the prognostic factors in non-small cell lung cancer? |
| `colon_cancer` | GENERATION stage - reached the prompt but the model did not cite it | 2 | 13 | 5.57 | How is colon cancer staged under the AJCC TNM system? |
| `prostate_cancer` | RERANK stage - reached candidates but was out-scored (reranking problem) | 7 | 4 | 5.298 | What is the Gleason score in prostate cancer? |
| `acute_myeloid_leukemia` | GENERATION stage - reached the prompt but the model did not cite it | 3 | 20 | 7.742 | How is acute myeloid leukemia classified? |
| `hodgkin_lymphoma` | GENERATION stage - reached the prompt but the model did not cite it | 8 | 4 | 6.413 | What is the International Prognostic Score in Hodgkin lymphoma? |
| `pancreatic_cancer` | GENERATION stage - reached the prompt but the model did not cite it | 5 | 2 | 7.001 | What is the role of surgical resection in pancreatic cancer? |
| `melanoma` | GENERATION stage - reached the prompt but the model did not cite it | no | 4 | 2.013 | What are the prognostic factors for cutaneous melanoma? |
| `cancer_biomarker` | GENERATION stage - reached the prompt but the model did not cite it | 1 | 13 | 10.099 | What is a cancer biomarker? |
| `cancer_immunotherapy` | GENERATION stage - reached the prompt but the model did not cite it | 2 | no | 8.587 | How does cancer immunotherapy work? |
| `cancer_staging` | GENERATION stage - reached the prompt but the model did not cite it | 1 | 4 | 8.811 | What is cancer staging? |
| `chemotherapy` | GENERATION stage - reached the prompt but the model did not cite it | 3 | no | 5.335 | How does chemotherapy work? |
| `metastasis` | GENERATION stage - reached the prompt but the model did not cite it | 1 | no | 8.189 | What is metastasis? |
| `oncology` | GENERATION stage - reached the prompt but the model did not cite it | 1 | no | 6.604 | What is oncology? |
| `radiation_therapy` | GENERATION stage - reached the prompt but the model did not cite it | 3 | no | 7.807 | How does radiation therapy work? |
| `targeted_therapy` | GENERATION stage - reached the prompt but the model did not cite it | 1 | 16 | 10.045 | What is targeted therapy? |

