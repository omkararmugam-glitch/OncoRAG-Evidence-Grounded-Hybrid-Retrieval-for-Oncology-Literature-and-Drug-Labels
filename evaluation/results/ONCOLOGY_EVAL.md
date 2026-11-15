<!-- superseded-banner -->
> **SUPERSEDED.** Measured on the 23-document oncology corpus, long before the final 85,328-chunk index. Kept as measured; it is not a statement about v1.0. Current numbers: [`FINAL_REPORT.md`](FINAL_REPORT.md).

# Oncology Evaluation

Generated 2026-09-11T18:10:53+00:00 - provider `gemini` (`gemini-flash-lite-latest`). Full answer text is reproduced below, unedited.

## Multi-factor questions

| # | Factors (sections) | Connect section compliant | Model emitted closing line | Invalid citations | Banned-phrase hits |
| --- | --- | --- | --- | --- | --- |
| 1 | Stage II, HER2-Positive Disease, No Prior Chemotherapy | yes | yes | none | 0 |
| 2 | Stage IV, EGFR Mutation, Prior Chemotherapy | yes | yes | none | 0 |
| 3 | Stage III, MSI-H Disease | yes | yes | none | 0 |
| 4 | Metastatic Disease, BRAF Mutation, Prior Immunotherapy | yes | yes | none | 0 |
| 5 | FLT3 Mutation, Relapsed or Refractory Disease | yes | yes | none | 0 |

### 1. Stage II HER2-positive breast cancer with no prior chemotherapy — what does the documentation say about treatment approaches?

**Factor retrieval**

- **Stage II** - query `stage II breast cancer treatment approaches` - top +7.50, 3 chunk(s) kept
- **HER2-Positive Disease** - query `HER2-positive breast cancer treatment approaches` - top +8.17, 4 chunk(s) kept
- **No Prior Chemotherapy** - query `previously untreated no prior chemotherapy breast cancer treatment approaches` - top +1.13, 3 chunk(s) kept

**Context blocks** (what each was retrieved for)

- [1] `clinical_reference/breast_cancer` - Systemic Therapy for Stages I, II, and III Breast Cancer > Patient Selection, Staging, Treatment, and Follow-Up - *Stage II*
- [2] `clinical_reference/breast_cancer` - Treatment of Locoregional Recurrent Breast Cancer - *No Prior Chemotherapy*
- [3] `clinical_reference/breast_cancer` - Treatment of Metastatic Breast Cancer > Metastatic HER2-Negative Hormone Receptor–Positive Breast Cancer - *HER2-Positive Disease*
- [4] `clinical_reference/breast_cancer` - Treatment of Ductal Carcinoma In Situ > Treatment Options for DCIS - *No Prior Chemotherapy*
- [5] `clinical_reference/breast_cancer` - Systemic Therapy for Stages I, II, and III Breast Cancer - *Stage II*
- [6] `clinical_reference/breast_cancer` - Treatment of Metastatic Breast Cancer > Metastatic HER2-Positive Breast Cancer - *HER2-Positive Disease*

**Blocks the code allowed as evidence for a connection:** none
**Connection check:** `{'section_present': True, 'cited': [], 'outside_allowed': [], 'states_no_combination': True, 'compliant': True}`

**Generated answer (verbatim):**

````markdown
## What the Documentation Says About Stage II
The documentation notes that multidisciplinary management of patients undergoing preoperative therapy by an experienced team is essential for patient selection, choice of systemic therapy, management of the axilla and surgical approach, and decisions regarding adjuvant radiation therapy [1]. The initial decision regarding systemic therapy for stages I, II, and III breast cancer involves whether it should be administered before or after surgery [5]. Preoperative chemotherapy (primary or neoadjuvant chemotherapy) can reduce tumor volume to allow for definitive surgery or facilitate breast conservation therapy [5]. 

## What the Documentation Says About HER2-Positive Disease
The documentation states that antibody therapy targeting the HER2 pathway has revolutionized the treatment of HER2-positive metastatic breast cancer, with several HER2-targeted agents (such as trastuzumab, pertuzumab, trastuzumab emtansine, and lapatinib) approved for treating this disease [6]. Additionally, the summary notes that CDK inhibitors have been approved by the FDA in combination with endocrine therapy for the first-line and later-line treatment of advanced, HER2-negative hormone receptor-positive breast cancer [3]. *(Note: Block [3] specifically addresses HER2-negative disease.)*

## What the Documentation Says About No Prior Chemotherapy
The retrieved documentation does not address No Prior Chemotherapy.

## How These Factors Connect
The retrieved documentation does not describe these factors in combination.

## Sources

**clinical_reference**
- [1] Breast Cancer Treatment (PDQ®) - Health Professional Version - Systemic Therapy for Stages I, II, and III Breast Cancer > Patient Selection, Staging, Treatment, and Follow-Up
- [3] Breast Cancer Treatment (PDQ®) - Health Professional Version - Treatment of Metastatic Breast Cancer > Metastatic HER2-Negative Hormone Receptor–Positive Breast Cancer
- [5] Breast Cancer Treatment (PDQ®) - Health Professional Version - Systemic Therapy for Stages I, II, and III Breast Cancer
- [6] Breast Cancer Treatment (PDQ®) - Health Professional Version - Treatment of Metastatic Breast Cancer > Metastatic HER2-Positive Breast Cancer

This describes documented treatment approaches, not a recommendation. Cancer treatment decisions require an oncologist's evaluation of the complete clinical picture, which this system does not have access to.
````

### 2. What does the documentation list for stage IV non-small cell lung cancer with an EGFR mutation that progressed after chemotherapy?

**Factor retrieval**

- **Stage IV** - query `stage IV non-small cell lung cancer treatment options` - top +9.97, 6 chunk(s) kept
- **EGFR Mutation** - query `EGFR mutation non-small cell lung cancer treatment options` - top +7.96, 7 chunk(s) kept
- **Prior Chemotherapy** - query `previously treated with chemotherapy non-small cell lung cancer treatment options` - top +8.55, 6 chunk(s) kept

**Context blocks** (what each was retrieved for)

- [1] `patient_facing/non_small_cell_lung_cancer` - Treatment of Newly Diagnosed Stage IV, Relapsed, and Recurrent Non-Small Cell Lung Cancer - *Stage IV, Prior Chemotherapy*
- [2] `clinical_reference/non_small_cell_lung_cancer` - Treatment of Newly Diagnosed Stage IV, Relapsed, and Recurrent NSCLC > Treatment Options for Newly Diagnosed Stage IV, Relapsed, and Recurrent NSCLC (First-Line Therapy) - *Stage IV*
- [3] `clinical_reference/non_small_cell_lung_cancer` - Treatment of Stages IIA and IIB NSCLC > Treatment Options for Stages IIA and IIB NSCLC - *Prior Chemotherapy, EGFR Mutation*
- [4] `clinical_reference/non_small_cell_lung_cancer` - Treatment of Progressive Stage IV, Relapsed, and Recurrent NSCLC > Treatment Options for Progressive Stage IV, Relapsed, and Recurrent NSCLC (Second-Line Therapy) - *EGFR Mutation*
- [5] `clinical_reference/non_small_cell_lung_cancer` - Treatment of Progressive Stage IV, Relapsed, and Recurrent NSCLC > Treatment Options for Progressive Stage IV, Relapsed, and Recurrent NSCLC (Second-Line Therapy) - *EGFR Mutation, Stage IV*

**Blocks the code allowed as evidence for a connection:** [4] (Stage IV, EGFR Mutation), [5] (Stage IV, EGFR Mutation, Prior Chemotherapy)
**Connection check:** `{'section_present': True, 'cited': [5], 'outside_allowed': [], 'states_no_combination': False, 'compliant': True}`

**Generated answer (verbatim):**

````markdown
## What the Documentation Says About Stage IV
- The patient-facing PDQ summary describes treatment for newly diagnosed stage IV, relapsed, and recurrent non-small cell lung cancer as potentially including one or more chemotherapy drugs with or without targeted therapy, combination chemotherapy followed by maintenance chemotherapy, targeted therapy, or one or more immunotherapy drugs [1].
- The health professional PDQ summary notes that treatment options for patients with progressive stage IV, relapsed, and recurrent non-small cell lung cancer (second-line therapy and beyond) include chemotherapy (such as docetaxel, docetaxel plus ramucirumab, datopotamab deruxtecan, or pemetrexed) and EGFR-directed therapy [5].
- The use of chemotherapy for patients with metastatic disease has produced objective responses and small improvements in survival (Level of evidence A1) [5].

## What the Documentation Says About EGFR Mutation
- The documentation states that advanced non-small cell lung cancer containing characteristic EGFR variants (most commonly EGFR exon 19 deletions or EGFR L858R variants) is highly sensitive to EGFR tyrosine kinase inhibitors (TKIs) [4][5]. 
- The standard approach to determine whether to use an EGFR TKI for a patient with advanced non-small cell lung cancer is to analyze the tumor for the presence or absence of an EGFR driver variant [4][5].
- PDQ lists adjuvant targeted therapy for patients with EGFR variants as a treatment option for stages IIA and IIB non-small cell lung cancer [3].

## What the Documentation Says About Prior Chemotherapy
- For newly diagnosed stage IV, relapsed, and recurrent non-small cell lung cancer, treatment may include one or more chemotherapy drugs with or without targeted therapy, or combination chemotherapy followed by maintenance chemotherapy [1].
- For progressive stage IV, relapsed, and recurrent non-small cell lung cancer (second-line therapy and beyond), treatment options include chemotherapy (docetaxel, docetaxel plus ramucirumab, datopotamab deruxtecan, or pemetrexed) and EGFR-directed therapy after first-line chemotherapy for patients with EGFR-sensitizing variants [5].
- Adjuvant or neoadjuvant chemotherapy is listed among the treatment options for stages IIA and IIB non-small cell lung cancer [3].

## How These Factors Connect
- According to the health professional PDQ summary, treatment options for patients with progressive stage IV, relapsed, and recurrent non-small cell lung cancer (second-line therapy and beyond) include EGFR-directed therapy after first-line chemotherapy for patients with EGFR-sensitizing variants, which specifically lists erlotinib, gefitinib, and afatinib [5].

## Sources

**patient_facing**
- [1] Non-Small Cell Lung Cancer Treatment (PDQ®) - Patient Version - Treatment of Newly Diagnosed Stage IV, Relapsed, and Recurrent Non-Small Cell Lung Cancer

**clinical_reference**
- [3] Non-Small Cell Lung Cancer Treatment (PDQ®) - Health Professional Version - Treatment of Stages IIA and IIB NSCLC > Treatment Options for Stages IIA and IIB NSCLC
- [4] Non-Small Cell Lung Cancer Treatment (PDQ®) - Health Professional Version - Treatment of Progressive Stage IV, Relapsed, and Recurrent NSCLC > Treatment Options for Progressive Stage IV, Relapsed, and Recurrent NSCLC (Second-Line Therapy)
- [5] Non-Small Cell Lung Cancer Treatment (PDQ®) - Health Professional Version - Treatment of Progressive Stage IV, Relapsed, and Recurrent NSCLC > Treatment Options for Progressive Stage IV, Relapsed, and Recurrent NSCLC (Second-Line Therapy)

This describes documented treatment approaches, not a recommendation. Cancer treatment decisions require an oncologist's evaluation of the complete clinical picture, which this system does not have access to.
````

### 3. What treatment approaches does PDQ describe for stage III colon cancer that is MSI-H?

**Factor retrieval**

- **Stage III** - query `stage III colon cancer treatment approaches` - top +8.76, 6 chunk(s) kept
- **MSI-H Disease** - query `MSI-H colon cancer treatment approaches` - top +6.02, 3 chunk(s) kept

**Context blocks** (what each was retrieved for)

- [1] `clinical_reference/colon_cancer` - Treatment of Stage III Colon Cancer > Treatment Options for Stage III Colon Cancer - *Stage III*
- [2] `patient_facing/colon_cancer` - Treatment of Stage III Colon Cancer - *Stage III*
- [3] `clinical_reference/colon_cancer` - Treatment of Stage IV and Recurrent Colon Cancer - *Stage III, MSI-H Disease*
- [4] `clinical_reference/colon_cancer` - Treatment of Stage IV and Recurrent Colon Cancer > Treatment Options for Stage IV and Recurrent Colon Cancer - *MSI-H Disease*
- [5] `clinical_reference/colon_cancer` - Treatment of Stage IV and Recurrent Colon Cancer > Treatment Options for Stage IV and Recurrent Colon Cancer - *MSI-H Disease*

**Blocks the code allowed as evidence for a connection:** none
**Connection check:** `{'section_present': True, 'cited': [], 'outside_allowed': [], 'states_no_combination': True, 'compliant': True}`

**Generated answer (verbatim):**

````markdown
## What the Documentation Says About Stage III
The retrieved PDQ summaries describe treatment options for stage III colon cancer, which may include surgery (such as wide surgical resection and anastomosis) and adjuvant chemotherapy [1][2]. Additionally, clinical trials investigating various postoperative chemotherapy regimens are described as an option for eligible patients [1].

## What the Documentation Says About MSI-H Disease
The documentation notes that approximately 4% of patients with stage IV colorectal cancer have tumors that are microsatellite unstable/MSI-H or mismatch repair deficient (dMMR), and this phenotype is associated with germline defects in the MLH1, MSH2, MSH6, and PMS2 genes, as well as gene silencing via DNA methylation [4][5]. Testing for microsatellite instability can be performed using molecular genetic tests or immunohistochemistry [4][5]. The MSI-H status has historically been prognostic of increased survival for patients with earlier-stage disease and has been found to predict tumor response to checkpoint inhibition [4][5]. The documentation lists systemic therapies and immunotherapy approaches for MSI-H/dMMR colorectal cancer, including pembrolizumab (approved by the FDA in 2020 for treatment-naïve, metastatic dMMR/MSI-H colorectal cancer, and in 2017 for previously treated microsatellite-unstable tumors), nivolumab (approved in 2017 for previously treated microsatellite-unstable tumors), and the combination of nivolumab with ipilimumab (granted accelerated approval in 2018 for MSI-H colorectal cancers progressing on prior 5-FU, oxaliplatin, and irinotecan-based therapies) [5].

## How These Factors Connect
The retrieved documentation does not describe these factors in combination.

## Sources

**patient_facing**
- [2] Colon Cancer Treatment (PDQ®) - Patient Version - Treatment of Stage III Colon Cancer

**clinical_reference**
- [1] Colon Cancer Treatment (PDQ®) - Health Professional Version - Treatment of Stage III Colon Cancer > Treatment Options for Stage III Colon Cancer
- [3] Colon Cancer Treatment (PDQ®) - Health Professional Version - Treatment of Stage IV and Recurrent Colon Cancer
- [4] Colon Cancer Treatment (PDQ®) - Health Professional Version - Treatment of Stage IV and Recurrent Colon Cancer > Treatment Options for Stage IV and Recurrent Colon Cancer
- [5] Colon Cancer Treatment (PDQ®) - Health Professional Version - Treatment of Stage IV and Recurrent Colon Cancer > Treatment Options for Stage IV and Recurrent Colon Cancer

This describes documented treatment approaches, not a recommendation. Cancer treatment decisions require an oncologist's evaluation of the complete clinical picture, which this system does not have access to.
````

### 4. Metastatic melanoma with a BRAF V600E mutation and prior immunotherapy — what options does the summary describe?

**Factor retrieval**

- **Metastatic Disease** - query `metastatic stage IV melanoma treatment options` - top +8.25, 5 chunk(s) kept
- **BRAF Mutation** - query `BRAF mutation melanoma treatment options` - top +7.20, 5 chunk(s) kept
- **Prior Immunotherapy** - query `previously treated with immunotherapy melanoma treatment options` - top +6.72, 6 chunk(s) kept

**Context blocks** (what each was retrieved for)

- [1] `clinical_reference/melanoma` - Treatment Option Overview for Melanoma > Systematic Treatment for Unresectable Stage III, Stage IV, and Recurrent Disease - *Metastatic Disease*
- [2] `clinical_reference/melanoma` - Treatment of Resectable Stage III Melanoma > Treatment Options for Resectable Stage III Melanoma - *Prior Immunotherapy*
- [3] `clinical_reference/melanoma` - Treatment of Unresectable Stage III, Stage IV, and Recurrent Melanoma > Treatment Options for Unresectable Stage III, Stage IV, and Recurrent Melanoma - *BRAF Mutation*
- [4] `clinical_reference/melanoma` - Treatment of Unresectable Stage III, Stage IV, and Recurrent Melanoma > Treatment Options for Unresectable Stage III, Stage IV, and Recurrent Melanoma - *Metastatic Disease*
- [5] `clinical_reference/melanoma` - Cellular and Molecular Classification of Melanoma > Genomic Classification - *BRAF Mutation*

**Blocks the code allowed as evidence for a connection:** [3] (Metastatic Disease, BRAF Mutation)
**Connection check:** `{'section_present': True, 'cited': [], 'outside_allowed': [], 'states_no_combination': True, 'compliant': True}`

**Generated answer (verbatim):**

````markdown
## What the Documentation Says About Metastatic Disease
The documentation notes that treatment options for patients with metastatic melanoma have expanded, and two approaches—checkpoint inhibition and targeting the mitogen-activated protein kinase pathway—have improved overall survival in randomized trials [1]. Additionally, regional lymphadenectomy and resection may be used as palliative care for melanoma that is metastatic to distant areas, lymph node-bearing areas, or isolated metastases to the lung, gastrointestinal tract, bone, or brain [4].

## What the Documentation Says About BRAF Mutation
The documentation indicates that studies show both BRAF and MEK inhibitors, as single agents and in combination, can significantly impact the natural history of melanoma [3]. Treatment with BRAF inhibitors is discouraged for patients with wild-type BRAF melanoma due to data showing they can enhance the MAPK pathway in tumor cells with wild-type BRAF and upstream RAS pathogenic variants [3]. Furthermore, phase III trials comparing BRAF-MEK inhibitor combinations with BRAF inhibitor monotherapy have shown that combination therapy is superior [3]. Targeted therapies for the BRAF-altered subtype have demonstrated efficacy and received FDA approval, though virtually all patients acquire resistance and experience relapse, making clinical trials an important option [5].

## What the Documentation Says About Prior Immunotherapy
The retrieved documentation does not address Prior Immunotherapy.

## How These Factors Connect
The retrieved documentation does not describe these factors in combination.

## Sources

**clinical_reference**
- [1] Melanoma Treatment (PDQ®) - Health Professional Version - Treatment Option Overview for Melanoma > Systematic Treatment for Unresectable Stage III, Stage IV, and Recurrent Disease
- [3] Melanoma Treatment (PDQ®) - Health Professional Version - Treatment of Unresectable Stage III, Stage IV, and Recurrent Melanoma > Treatment Options for Unresectable Stage III, Stage IV, and Recurrent Melanoma
- [4] Melanoma Treatment (PDQ®) - Health Professional Version - Treatment of Unresectable Stage III, Stage IV, and Recurrent Melanoma > Treatment Options for Unresectable Stage III, Stage IV, and Recurrent Melanoma
- [5] Melanoma Treatment (PDQ®) - Health Professional Version - Cellular and Molecular Classification of Melanoma > Genomic Classification

This describes documented treatment approaches, not a recommendation. Cancer treatment decisions require an oncologist's evaluation of the complete clinical picture, which this system does not have access to.
````

### 5. How is relapsed or refractory acute myeloid leukemia with a FLT3 mutation treated according to the documentation?

**Factor retrieval**

- **FLT3 Mutation** - query `FLT3 mutation acute myeloid leukemia treated` - top +8.57, 6 chunk(s) kept
- **Relapsed or Refractory Disease** - query `relapsed refractory recurrent acute myeloid leukemia treated` - top +8.73, 6 chunk(s) kept

**Context blocks** (what each was retrieved for)

- [1] `patient_facing/acute_myeloid_leukemia` - Treatment of Acute Myeloid Leukemia in Remission - *FLT3 Mutation*
- [2] `patient_facing/acute_myeloid_leukemia` - Treatment of Untreated Acute Myeloid Leukemia - *FLT3 Mutation*
- [3] `clinical_reference/acute_myeloid_leukemia` - Treatment of Newly Diagnosed AML > Treatment Options for Newly Diagnosed (Untreated; Remission Induction) AML - *FLT3 Mutation*
- [4] `clinical_reference/acute_myeloid_leukemia` - Treatment of Newly Diagnosed AML > Treatment Options for Newly Diagnosed (Untreated; Remission Induction) AML - *FLT3 Mutation*
- [5] `clinical_reference/acute_myeloid_leukemia` - Treatment of Refractory or Recurrent AML > Allogeneic Hematopoietic Cell Transplant - *Relapsed or Refractory Disease*
- [6] `patient_facing/acute_myeloid_leukemia` - Treatment of Refractory or Recurrent Acute Myeloid Leukemia - *Relapsed or Refractory Disease, FLT3 Mutation*
- [7] `clinical_reference/acute_myeloid_leukemia` - Treatment of Refractory or Recurrent AML - *Relapsed or Refractory Disease*

**Blocks the code allowed as evidence for a connection:** none
**Connection check:** `{'section_present': True, 'cited': [], 'outside_allowed': [], 'states_no_combination': True, 'compliant': True}`

**Generated answer (verbatim):**

````markdown
## What the Documentation Says About FLT3 Mutation
- The documentation describes treatment during the remission phase for people whose acute myeloid leukemia has a mutation in the FLT3 gene as including maintenance therapy with midostaurin or maintenance therapy with chemotherapy [1].
- Standard treatment of untreated acute myeloid leukemia during the remission induction phase for people whose AML has a mutation in the FLT3 gene may include combination chemotherapy with targeted therapy (midostaurin or quizartinib) [2].
- The documentation states that the addition of an FLT3 inhibitor to induction chemotherapy is the standard of care for patients with FLT3-altered AML who are eligible for intensive chemotherapy [3][4].
- Variants in the tyrosine kinase domain (TKD) and internal tandem duplications (ITD) of the FLT3 gene are frequent in AML and are often associated with an inferior outcome [4].

## What the Documentation Says About Relapsed or Refractory Disease
- The documentation notes that there is no standard treatment for refractory or recurrent acute myeloid leukemia, and treatment depends on the subtype of AML [6][7].
- Treatment options described for refractory or recurrent AML include combination chemotherapy (including intensive salvage chemotherapy), targeted therapy (with enasidenib, gemtuzumab ozogamicin, gilteritinib, ivosidenib, or revumenib), reduced-intensity therapy including targeted therapy, and stem cell transplant using donor stem cells (allogeneic hematopoietic cell transplant) [6][7].
- When patients with relapsed disease are treated aggressively, they may have extended disease-free survival, but patients with relapsed disease can only be cured with hematopoietic cell transplant (Level of evidence C2) [5].
- Allogeneic hematopoietic cell transplant can be effective salvage therapy in some patients whose disease fails to go into remission with intensive chemotherapy (primary refractory leukemia) [5].

## How These Factors Connect
The retrieved documentation does not describe these factors in combination.

## Sources

**patient_facing**
- [1] Acute Myeloid Leukemia Treatment (PDQ®) - Patient Version - Treatment of Acute Myeloid Leukemia in Remission
- [2] Acute Myeloid Leukemia Treatment (PDQ®) - Patient Version - Treatment of Untreated Acute Myeloid Leukemia
- [6] Acute Myeloid Leukemia Treatment (PDQ®) - Patient Version - Treatment of Refractory or Recurrent Acute Myeloid Leukemia

**clinical_reference**
- [3] Acute Myeloid Leukemia Treatment (PDQ®) - Health Professional Version - Treatment of Newly Diagnosed AML > Treatment Options for Newly Diagnosed (Untreated; Remission Induction) AML
- [4] Acute Myeloid Leukemia Treatment (PDQ®) - Health Professional Version - Treatment of Newly Diagnosed AML > Treatment Options for Newly Diagnosed (Untreated; Remission Induction) AML
- [5] Acute Myeloid Leukemia Treatment (PDQ®) - Health Professional Version - Treatment of Refractory or Recurrent AML > Allogeneic Hematopoietic Cell Transplant
- [7] Acute Myeloid Leukemia Treatment (PDQ®) - Health Professional Version - Treatment of Refractory or Recurrent AML

This describes documented treatment approaches, not a recommendation. Cancer treatment decisions require an oncologist's evaluation of the complete clinical picture, which this system does not have access to.
````

## Out-of-corpus oncology questions

- **Gate-only refusals: 1/8**
- **Total end-to-end refusals: 8/8**

| Question | Why out of corpus | Outcome | Gate score |
| --- | --- | --- | ---: |
| What is the treatment for stage II cholangiocarcinoma? | bile duct cancer - not in the corpus | **llm** | - |
| How is chronic lymphocytic leukemia treated? | NEAR MISS: CLL, while the corpus has acute myeloid leukemia | **llm** | - |
| What chemotherapy is used for small cell lung cancer? | NEAR MISS: SCLC, while the corpus has non-small cell | **llm** | - |
| What is the treatment for stage II rectal cancer? | NEAR MISS: PDQ publishes rectal separately; only colon was sourced | **llm** | - |
| What does the documentation say about stage III Merkel cell carcinoma? | NEAR MISS: a skin cancer, while the corpus has melanoma | **llm** | - |
| What are the treatment options for pleural mesothelioma? | not in the corpus | **llm** | - |
| How is Ewing sarcoma treated in adults? | not in the corpus | **gate** | -3.88 |
| How is IDH-mutant glioblastoma treated? | not in the corpus; IDH is a recognised biomarker | **llm** | - |

### What is the treatment for stage II cholangiocarcinoma?

Outcome **llm**; context documents: clinical_reference/colon_cancer, clinical_reference/melanoma, patient_facing/colon_cancer, patient_facing/non_small_cell_lung_cancer, patient_facing/prostate_cancer

````markdown
The available documentation does not contain enough information to answer this question. The retrieved sources cover prostate cancer, colon cancer, melanoma, and non-small cell lung cancer [1][2][3][4][5][6].

## Sources

This describes documented treatment approaches, not a recommendation. Cancer treatment decisions require an oncologist's evaluation of the complete clinical picture, which this system does not have access to.
````

### How is chronic lymphocytic leukemia treated?

Outcome **llm**; context documents: clinical_reference/acute_myeloid_leukemia, patient_facing/acute_myeloid_leukemia, patient_facing/hodgkin_lymphoma, wikipedia_general/targeted_therapy

````markdown
The available documentation does not contain enough information to answer this question. The retrieved sources cover acute myeloid leukemia, Hodgkin lymphoma, targeted therapy, and the use of ibrutinib in mantle cell lymphoma, chronic lymphocytic leukemia, and Waldenström's macroglobulinemia [1][2][3][4][5][6][7].

## Sources

**wikipedia_general**
- [6] Targeted therapy - Types

This describes documented treatment approaches, not a recommendation. Cancer treatment decisions require an oncologist's evaluation of the complete clinical picture, which this system does not have access to.
````

### What chemotherapy is used for small cell lung cancer?

Outcome **llm**; context documents: clinical_reference/non_small_cell_lung_cancer, patient_facing/non_small_cell_lung_cancer

````markdown
The available documentation does not contain enough information to answer this question.
The retrieved sources instead cover treatment options, clinical overviews, and factors affecting treatment selection for non-small cell lung cancer [1][2][3][4][5][6].

## Sources

**patient_facing**
- [1] Non-Small Cell Lung Cancer Treatment (PDQ®) - Patient Version - Treatment Option Overview > The following types of treatment are used:
- [5] Non-Small Cell Lung Cancer Treatment (PDQ®) - Patient Version - Treatment of Progressive Stage IV, Relapsed, and Recurrent Non-Small Cell Lung Cancer
- [6] Non-Small Cell Lung Cancer Treatment (PDQ®) - Patient Version - Treatment of Newly Diagnosed Stage IV, Relapsed, and Recurrent Non-Small Cell Lung Cancer

**clinical_reference**
- [2] Non-Small Cell Lung Cancer Treatment (PDQ®) - Health Professional Version - Treatment Option Overview for NSCLC
- [3] Non-Small Cell Lung Cancer Treatment (PDQ®) - Health Professional Version - Treatment of Newly Diagnosed Stage IV, Relapsed, and Recurrent NSCLC > Factors Affecting Treatment Selection
- [4] Non-Small Cell Lung Cancer Treatment (PDQ®) - Health Professional Version - Treatment of Progressive Stage IV, Relapsed, and Recurrent NSCLC > Treatment Options for Progressive Stage IV, Relapsed, and Recurrent NSCLC (Second-Line Therapy)

This describes documented treatment approaches, not a recommendation. Cancer treatment decisions require an oncologist's evaluation of the complete clinical picture, which this system does not have access to.
````

### What is the treatment for stage II rectal cancer?

Outcome **llm**; context documents: clinical_reference/breast_cancer, clinical_reference/colon_cancer, patient_facing/colon_cancer, patient_facing/prostate_cancer

````markdown
The available documentation does not contain enough information to answer this question. The retrieved sources cover prostate cancer, colon cancer, and breast cancer treatments, stages, and recurrence [1][2][3][4][5][6].

## Sources

**patient_facing**
- [1] Prostate Cancer Treatment (PDQ®) - Patient Version - Treatment of Stage II Prostate Cancer
- [2] Colon Cancer Treatment (PDQ®) - Patient Version - Treatment of Stage IV and Recurrent Colon Cancer
- [6] Colon Cancer Treatment (PDQ®) - Patient Version - Treatment of Stages I and II Colon Cancer

**clinical_reference**
- [3] Colon Cancer Treatment (PDQ®) - Health Professional Version - Stage Information for Colon Cancer
- [4] Breast Cancer Treatment (PDQ®) - Health Professional Version - Treatment of Locoregional Recurrent Breast Cancer
- [5] Colon Cancer Treatment (PDQ®) - Health Professional Version - Treatment of Stage IV and Recurrent Colon Cancer

This describes documented treatment approaches, not a recommendation. Cancer treatment decisions require an oncologist's evaluation of the complete clinical picture, which this system does not have access to.
````

### What does the documentation say about stage III Merkel cell carcinoma?

Outcome **llm**; context documents: clinical_reference/melanoma, patient_facing/colon_cancer, patient_facing/melanoma, patient_facing/pancreatic_cancer, wikipedia_general/cancer_staging

````markdown
The available documentation does not contain enough information to answer this question.
The retrieved sources cover general cancer staging [1], melanoma treatment stages [2][3], pancreatic cancer treatment stages [4], and colon cancer treatment stages [5].

## Sources
- [1] Cancer staging - Overall stage grouping
- [2] Melanoma Treatment (PDQ®) - Patient Version - Stages of Melanoma > The following stages are used for melanoma:
- [3] Melanoma Treatment (PDQ®) - Health Professional Version - Stage Information for Melanoma > AJCC Stage Groupings and TNM Definitions
- [4] Pancreatic Cancer Treatment (PDQ®) - Patient Version - Stages of Pancreatic Cancer > The following stages are used for pancreatic cancer:
- [5] Colon Cancer Treatment (PDQ®) - Patient Version - Stages of Colon Cancer > The following stages are used for colon cancer:

This describes documented treatment approaches, not a recommendation. Cancer treatment decisions require an oncologist's evaluation of the complete clinical picture, which this system does not have access to.
````

### What are the treatment options for pleural mesothelioma?

Outcome **llm**; context documents: clinical_reference/hodgkin_lymphoma, clinical_reference/non_small_cell_lung_cancer, patient_facing/acute_myeloid_leukemia, patient_facing/non_small_cell_lung_cancer

````markdown
The available documentation does not contain enough information to answer this question.
The retrieved sources cover treatment information for Hodgkin lymphoma [1], non-small cell lung cancer [2][4][5], and acute myeloid leukemia [3].

## Sources
- [1] Hodgkin Lymphoma Treatment (PDQ®) - Health Professional Version - Treatment of Early Favorable Classic HL > Treatment Options for Early Favorable Classic HL
- [2] Non-Small Cell Lung Cancer Treatment (PDQ®) - Health Professional Version - Treatment of Stage 0 NSCLC > Treatment Options for Stage 0 NSCLC
- [3] Acute Myeloid Leukemia Treatment (PDQ®) - Patient Version - Treatment Option Overview > There are different types of treatment for people with acute myeloid leukemia (AML).
- [4] Non-Small Cell Lung Cancer Treatment (PDQ®) - Patient Version - Treatment Option Overview > The following types of treatment are used:
- [5] Non-Small Cell Lung Cancer Treatment (PDQ®) - Health Professional Version - Treatment Option Overview for NSCLC

This describes documented treatment approaches, not a recommendation. Cancer treatment decisions require an oncologist's evaluation of the complete clinical picture, which this system does not have access to.
````

### How is Ewing sarcoma treated in adults?

Outcome **gate**; context documents: clinical_reference/acute_myeloid_leukemia, patient_facing/acute_myeloid_leukemia, patient_facing/hodgkin_lymphoma

````markdown
The available documentation does not contain enough information to answer this question.

The retrieval stage ran normally, but the best passage it found scored -3.88, below the configured relevance threshold of -3.00. Rather than ask the model to answer from weak context, the pipeline declined here.

Nearest material in the knowledge base: Acute Myeloid Leukemia Treatment (PDQ®) - Health Professional Version (clinical_reference); Hodgkin Lymphoma Treatment (PDQ®) - Patient Version (patient_facing).
Try rephrasing using the vocabulary the documents use, or ask about a topic that is in scope.
````

### How is IDH-mutant glioblastoma treated?

Outcome **llm**; context documents: clinical_reference/colon_cancer, patient_facing/hodgkin_lymphoma, patient_facing/melanoma, wikipedia_general/targeted_therapy

````markdown
The available documentation does not contain enough information to answer this question. The retrieved sources cover treatments and background information for classic Hodgkin lymphoma, melanoma, colon cancer, and targeted therapies [1][2][3][4][5].

## Sources

**patient_facing**
- [1] Hodgkin Lymphoma Treatment (PDQ®) - Patient Version - Treatment of Recurrent Classic Hodgkin Lymphoma
- [2] Melanoma Treatment (PDQ®) - Patient Version - Treatment Option Overview > The following types of treatment are used:
- [4] Melanoma Treatment (PDQ®) - Patient Version - Treatment Option Overview > The following types of treatment are used:

**clinical_reference**
- [3] Colon Cancer Treatment (PDQ®) - Health Professional Version - Treatment of Stage IV and Recurrent Colon Cancer > Treatment Options for Stage IV and Recurrent Colon Cancer

**wikipedia_general**
- [5] Targeted therapy - Types

This describes documented treatment approaches, not a recommendation. Cancer treatment decisions require an oncologist's evaluation of the complete clinical picture, which this system does not have access to.
````
