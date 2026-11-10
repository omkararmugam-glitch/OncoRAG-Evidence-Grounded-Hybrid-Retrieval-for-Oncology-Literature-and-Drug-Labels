# Human audit sample for evaluation set (b)

**30 questions** out of 199 generated, chosen as described below. Set (b) is **synthetic**: an LLM wrote each question from one chunk, and that chunk is then treated as the only correct answer.

## What you are being asked to decide

For each question, mark it **GOOD** (genuinely answerable from the chunk shown, and a question someone might plausibly ask) or **BAD** (not answerable from that chunk, or answerable only with outside knowledge, or not a real question).

## How this sample was chosen, and why not by model confidence

The generating model was asked to rate its own confidence 1-5 that each question was answerable from its chunk alone. The distribution it produced was:

| Self-rated confidence | Questions |
|---|---:|
| 5 | 199 |

**That signal is unusable**: the model rated almost everything at the top of the scale, so ordering by it is close to arbitrary. This is itself a finding - a model's self-assessment is not a substitute for the human check this file exists for - and it is why the sample is chosen on something that actually varies:

- **19 questions where retrieval MISSED** the chunk the question was written from, using `hybrid_rerank`. These are the informative ones: when the pipeline does not return the source chunk, either the question is bad or retrieval is, and only a human can say which.
- **11 random controls** from the rest. Without these, an error rate measured only on failures would say nothing about the set as a whole.

## How to read the result

Count the BAD verdicts **separately for the two groups** - averaging them would mix a deliberately adversarial sample with a representative one.

- **The random controls estimate the set's error rate.** If more than about 2 of the controls are BAD, treat the absolute Recall@K, MRR and Hit Rate figures for set (b) as unreliable and rely on the hand-written sets for absolute numbers. The *comparison between retrieval methods* survives a higher error rate than that, because every method is scored on the same questions and a mislabelled question penalises all of them equally.
- **The retrieval failures diagnose the misses.** Each one that is BAD is a question the evaluation should never have counted, and the measured hit rate is correspondingly too low. Each one that is GOOD is a real retrieval failure worth investigating.

A worked example of the arithmetic: if 8 of 20 failures are BAD, then 8 of the misses were not retrieval's fault, and the hit rate on the remaining questions is the number to quote.

## A labelling caveat found while writing this

The `Cancer type` on each entry is the **document's** label from the fetch manifest, not the chunk's. A document covering several diseases gets one label, so a chunk about hepatoblastoma inside *Childhood Cancer Genomics (PDQ)* can be labelled with whichever cancer type the document as a whole resolved to. The per-cancer-type breakdowns in the metrics report inherit that imprecision; it is a reporting label, and nothing in retrieval reads it.

---

## 1. What daily dose of lenalidomide is given during the first three cycles in Arm 1 of the multiple myeloma post-ASCT maintenance trial?

- **Why in this sample:** retrieval MISSED the source chunk
- **Self-rated confidence:** 5/5
- **Tier:** `clinical_trials` | **Document's cancer-type label:** `myeloma`
- **Source chunk:** `clinical_trials/myeloma_s1803_lenalidomide_daratumumab_rhuph20_as_post_asct_ma_nct04071457::7` (220 tokens)
- **Document:** S1803, Lenalidomide +/- Daratumumab/rHuPh20 as Post-ASCT Maintenance for MM w/MRD to Direct Therapy Duration (NCT04071457)
- **Section:** Interventions

**Chunk text:**

> - Study Entry / Screening (No intervention): Study entry/screening to follow patient until Maintenance. - Arm 1: Lenalidomide (Active comparator): Lenalidomide 10 mg/day, D1-28, q28 days for 3 cycles, then 15 mg/day, D1-28 for up to 2 years from starting treatment. - Arm 2: Lenalidomide + Daratumumab/rHuPH20 (Experimental): Lenalidomide 10 mg/day, D1-28, q28 days for 3 cycles, then 15 mg/day, D1-28 for up to 2 years from starting treatment. Plus Daratumumab/rHuPH20 1800 mg/30,000 units D1, 8, 15, 22 q 28 days for 2 cycles, then D 1 and 15 q 28 days for cycles 3-6 then D1 q 28 days for subsequent cycles for up to 2 years from starting treatment. - Arm 1a: Continue Lenalidomide (Active comparator): MRD+ or MRD- and randomized to Arm 1a: Lenalidomide 10 mg/day, D1-28, q28 days for 3 cycles, then 15 mg/day, D1-28 for up to 7 years from starting treatment. - Arm 1b: Stop Lenalidomide (No intervention): MRD- and randomized to Arm 1b: Discontinue protocol therapy. - Arm 2a: Continue Lenalidomide + Daratumumab/rHuPH20 (Active comparator): MRD+ or MRD- and randomized to Arm 2a: Lenalidomide 10 mg/day, D1-28, q28 days for 3 cycles, then 15 mg/day, D1-28 for up to 7 years from starting treatm

**Verdict (fill in):** GOOD / BAD -

---

## 2. What questionnaires are used for the generic measurement of health status and quality of life in the PeRFormanCe Trial?

- **Why in this sample:** retrieval MISSED the source chunk
- **Self-rated confidence:** 5/5
- **Tier:** `clinical_trials` | **Document's cancer-type label:** `pancreatic`
- **Source chunk:** `clinical_trials/pancreatic_prediction_of_surgical_resectability_after_folfirinox_nct05298722::15` (216 tokens)
- **Document:** Prediction of Surgical Resectability After FOLFIRINOX Chemotherapy for Borderline Resectable and Locally Advanced Pancreatic Cancer: the Role of Diffusion Weighted Magnetic Resonance Imaging, Radiomics and Liquid Biopsy (PeRFormanCe Trial) (NCT05298722)
- **Section:** Outcome Measures

**Chunk text:**

> - Prediction of surgical resectability - Create an algorithm to predict surgical resectability of BR and LA PDAC after neoadjuvant FOLFIRINOX with radiomics analysis of CT and DW-MRI to determine the tumoral vascular invasion in combination with the evolution of CA19-9 and genetic profilling of liquid biopsies (phenotyping and quantification of the CTCs, longitudinal analysis of driver mutations and epigenetic changes in cfDNA). (time frame: 2 years) - R1 resection rate (time frame: 2 years) - Histopathological response (time frame: 2 years) Secondary outcome measures the record lists: - Prediction of R0 resection - Create an algorithm to predict R0 surgical resectability of BR and LA PDAC after neoadjuvant FOLFIRINOX with radiomics analysis of CT and DW-MRI to determine the tumoral vascular invasion in combination with the evolution of CA19-9 and genetic profilling of liquid biopsies (phenotyping and quantification of the CTCs, longitudinal analysis of driver mutations and epigenetic changes in cfDNA). (time frame: 2 years) - Perioperative complications - Evaluation according to Clavien-Dindo classification (time frame: 2 years) - Generic measurement of health status - Questionnai

**Verdict (fill in):** GOOD / BAD -

---

## 3. What proportion of individuals diagnosed with stomach cancer are older than 65 years?

- **Why in this sample:** retrieval MISSED the source chunk
- **Self-rated confidence:** 5/5
- **Tier:** `patient_facing` | **Document's cancer-type label:** `gastric`
- **Source chunk:** `patient_facing/mplus_stomach_cancer::1` (176 tokens)
- **Document:** Stomach Cancer
- **Section:** Overview

**Chunk text:**

> The stomach is an organ between the esophagus and the small intestine. It mixes food with stomach acid and helps digest protein. Stomach cancer mostly affects older people - two-thirds of people who have it are over age 65. Your risk of getting it is also higher if you: - Have had a Helicobacter pylori infection - Have had stomach inflammation - Are a man - Eat lots of salted, smoked, or pickled foods - Smoke cigarettes - Have a family history of stomach cancer It is hard to diagnose stomach cancer in its early stages. Indigestion and stomach discomfort can be symptoms of early cancer, but other problems can cause the same symptoms. In advanced cases, there may be blood in your stool, vomiting, unexplained weight loss, jaundice, or trouble swallowing. Doctors diagnose stomach cancer with a physical exam, blood and imaging tests, an endoscopy, and a biopsy. Because it is often found late, it can be hard to treat stomach cancer. Treatment options include surgery, chemotherapy, radiation or a combination. NIH: National Cancer Institute

**Verdict (fill in):** GOOD / BAD -

---

## 4. Why might dialysis be ineffective for treating a patient with a nilutamide overdose?

- **Why in this sample:** retrieval MISSED the source chunk
- **Self-rated confidence:** 5/5
- **Tier:** `clinical_reference` | **Document's cancer-type label:** `prostate`
- **Source chunk:** `clinical_reference/label_nilutamide_nilutamide_tablet_d5740b8f::13` (196 tokens)
- **Document:** Nilutamide Tablet
- **Section:** Overdosage

**Chunk text:**

> One case of massive overdosage has been published. A 79-year-old man attempted suicide by ingesting 13 g of nilutamide (i.e., 43 times the maximum recommended dose). Despite immediate gastric lavage and oral administration of activated charcoal, plasma nilutamide levels peaked at 6 times the normal range 2 hours after ingestion. There were no clinical signs or symptoms or changes in parameters such as transaminases or chest X-ray. Maintenance treatment (150 mg/day) was resumed 30 days later. In repeated-dose tolerance studies, doses of 600 mg/day and 900 mg/day were administered to 9 and 4 patients, respectively. The ingestion of these doses was associated with gastrointestinal disorders, including nausea and vomiting, malaise, headache, and dizziness. In addition, a transient elevation in hepatic enzyme levels was noted in one patient. Since nilutamide is protein bound, dialysis may not be useful as treatment for overdose. As in the management of overdosage with any drug, it should be borne in mind that multiple agents may have been taken. If vomiting does not occur spontaneously, it should be induced if the patient is alert. General supportive care, including frequent monitoring 

**Verdict (fill in):** GOOD / BAD -

---

## 5. What percentage of all cancer fatalities in the United States are estimated to be caused by cigarette smoking?

- **Why in this sample:** retrieval MISSED the source chunk
- **Self-rated confidence:** 5/5
- **Tier:** `patient_facing` | **Document's cancer-type label:** `gastric`
- **Source chunk:** `patient_facing/pdq_causes_prevention_patient_prevention_overview::5` (182 tokens)
- **Document:** Cancer Prevention Overview (PDQ®) - Patient Version
- **Section:** Risk Factors > Factors that are known to increase the risk of cancer

**Chunk text:**

> **Cigarette smoking and tobacco use.** Tobacco use is strongly linked to an increased risk for many kinds of cancer. Smoking cigarettes is the leading cause of the following types of cancer: - acute myelogenous leukemia (AML) - bladder cancer - cervical cancer - esophageal cancer - kidney cancer - lung cancer - oral cavity cancer - pancreatic cancer - stomach cancer Not smoking or quitting smoking lowers the risk of getting cancer and dying from cancer. Scientists believe that cigarette smoking causes about 30% of all cancer deaths in the United States. To learn more, visit the following PDQ summaries: - Lung Cancer Prevention - Lung Cancer Screening - Cigarette Smoking: Health Risks and How to Quit **Infections.** Certain viruses and bacteria are able to cause cancer. Examples of cancer-causing viruses and bacteria include: - Human papillomavirus (HPV) increases the risk for cancers of the cervix, penis, vagina, anus, and oropharynx. - Hepatitis B and hepatitis C viruses increase the risk for liver cancer. - Epstein-Barr virus increases the risk for Burkitt lymphoma. - Helicobacter pylori increases the risk for gastric cancer.

**Verdict (fill in):** GOOD / BAD -

---

## 6. What primary environmental exposure is linked to the development of malignant mesothelioma?

- **Why in this sample:** retrieval MISSED the source chunk
- **Self-rated confidence:** 5/5
- **Tier:** `patient_facing` | **Document's cancer-type label:** `lung`
- **Source chunk:** `patient_facing/mplus_mesothelioma::1` (204 tokens)
- **Document:** Mesothelioma
- **Section:** Overview

**Chunk text:**

> The tissue that lines your lungs, stomach, heart, and other organs is called mesothelium. Mesothelioma, also known as malignant mesothelioma, is cancer of that tissue. It usually starts in the lungs, but can also start in the abdomen or other organs. Malignant mesothelioma is rare but serious. Most people who get it have worked or lived in places where they inhaled or swallowed asbestos particles. After being exposed to asbestos, it usually takes a long time for the disease to form. Symptoms include: - Trouble breathing - Cough - Pain under the rib cage - Pain, swelling, or lumps in the abdomen - Weight loss for no known reason - Blood clots - Constipation - Fatigue Sometimes it is hard to tell the difference between malignant mesothelioma and lung cancer. To find out if you have mesothelioma, your health care provider will likely use a physical exam, imaging tests, and a biopsy. Malignant mesothelioma is often found when it is advanced. This makes it harder to treat. Treatment options may include: - Surgery - Radiation therapy - Chemotherapy - Immunotherapy - Targeted therapy, which uses drugs or other substances that attack specific cancer cells with less harm to normal cells NIH

**Verdict (fill in):** GOOD / BAD -

---

## 7. What are some of the nervous system adverse reactions reported in the postmarketing experience of azacitidine?

- **Why in this sample:** retrieval MISSED the source chunk
- **Self-rated confidence:** 5/5
- **Tier:** `clinical_reference` | **Document's cancer-type label:** `leukemia`
- **Source chunk:** `clinical_reference/label_azacitidine_azacitidine_azacitidine_injection_po_3bc4f406::25` (197 tokens)
- **Document:** Azacitidine (Azacitidine) Injection, Powder
- **Section:** Adverse Reactions

**Chunk text:**

> and infestations:abscess limb, bacterial infection, cellulitis, blastomycosis, injection site infection, Klebsiella sepsis, neutropenic sepsis, pharyngitis streptococcal, pneumonia Klebsiella, sepsis, septic shock, Staphylococcal bacteremia, Staphylococcal infection, toxoplasmosis. Metabolism and nutrition disorders:dehydration. Musculoskeletal and connective tissue disorders:bone pain aggravated, muscle weakness, neck pain. Neoplasms benign, malignant and unspecified:leukemia cutis. Nervous system disorders:cerebral hemorrhage, convulsions, intracranial hemorrhage. Renal and urinary disorders:loin pain, renal failure. Respiratory, thoracic and mediastinal disorders:hemoptysis, lung infiltration, pneumonitis, respiratory distress. Skin and subcutaneous tissue disorders:pyoderma gangrenosum, rash pruritic, skin induration. Surgical and medical procedures:cholecystectomy. Vascular disorders:orthostatic hypotension. Pediatric use information is approved for Bristol-Myers Squibb’s Vidaza (azacitidine for injection). However, due to Bristol-Myers Squibb’s marketing exclusivity rights, this drug product is not labeled with that information. **6.2 Postmarketing Experience.** The following

**Verdict (fill in):** GOOD / BAD -

---

## 8. Within how many years after therapy do most relapses occur in patients with non-Hodgkin lymphoma?

- **Why in this sample:** retrieval MISSED the source chunk
- **Self-rated confidence:** 5/5
- **Tier:** `clinical_reference` | **Document's cancer-type label:** `lymphoma`
- **Source chunk:** `clinical_reference/pdq_lymphoma_aggressive_b_cell_lymphoma_treatment::4` (147 tokens)
- **Document:** Aggressive B-Cell Non-Hodgkin Lymphoma Treatment (PDQ®) - Health Professional Version
- **Section:** General Information About B-Cell Non-Hodgkin Lymphoma > Prognosis and Survival

**Chunk text:**

> NHL can be divided into two prognostic groups: indolent lymphomas and aggressive lymphomas. Indolent NHL has a relatively good prognosis, with a median survival as long as 20 years, but it is usually not curable in advanced clinical stages. Aggressive NHL has a worse prognosis in the short term, but a significant number of these patients can be cured with intensive combination chemotherapy regimens. Patients who present with, or convert to, aggressive forms of NHL may have sustained complete remissions with combination chemotherapy regimens or aggressive consolidation with marrow or stem cell support. In general, with modern treatment of patients with NHL, the 5-year overall survival rate is over 60%. More than 70% of patients with aggressive NHL can be cured. Most relapses occur in the first 2 years after therapy. The risk of late relapse is higher in patients who manifest both indolent and aggressive histologies.

**Verdict (fill in):** GOOD / BAD -

---

## 9. Which medical center is listed as the lead sponsor for the clinical study on FH-deficient renal cell carcinoma?

- **Why in this sample:** retrieval MISSED the source chunk
- **Self-rated confidence:** 5/5
- **Tier:** `clinical_trials` | **Document's cancer-type label:** `genitourinary`
- **Source chunk:** `clinical_trials/genitourinary_biomarkers_of_response_to_systemic_treatments_in_fh_de_nct05243173::0` (77 tokens)
- **Document:** Biomarkers of Response to Systemic Treatments in FH-deficient RCC (NCT05243173)
- **Section:** Introduction

**Chunk text:**

> > Source: https://clinicaltrials.gov/study/NCT05243173 > ClinicalTrials.gov study registry record (U.S. National Library of Medicine). Public domain (U.S. Government work). > Registry identifier: NCT05243173 > Record status: Unknown; Observational > Lead sponsor: RenJi Hospital > This is a record of what a study was registered to do. It is NOT clinical guidance, NOT a finding, and the eligibility criteria below are the criteria the record lists for that study - not an assessment of any reader. Not medical advice.

**Verdict (fill in):** GOOD / BAD -

---

## 10. Through what three primary pathways does cancer spread throughout the body?

- **Why in this sample:** retrieval MISSED the source chunk
- **Self-rated confidence:** 5/5
- **Tier:** `patient_facing` | **Document's cancer-type label:** `genitourinary`
- **Source chunk:** `patient_facing/pdq_urethral_urethral_treatment::8` (81 tokens)
- **Document:** Urethral Cancer Treatment (PDQ®) - Patient Version
- **Section:** Stages of Urethral Cancer > There are three ways that cancer spreads in the body.

**Chunk text:**

> Cancer can spread through tissue, the lymph system, and the blood: - Tissue. The cancer spreads from where it began by growing into nearby areas. - Lymph system. The cancer spreads from where it began by getting into the lymph system. The cancer travels through the lymph vessels to other parts of the body. - Blood. The cancer spreads from where it began by getting into the blood. The cancer travels through the blood vessels to other parts of the body.

**Verdict (fill in):** GOOD / BAD -

---

## 11. What is the primary purpose of a treatment clinical trial for cancer patients?

- **Why in this sample:** retrieval MISSED the source chunk
- **Self-rated confidence:** 5/5
- **Tier:** `patient_facing` | **Document's cancer-type label:** `head_and_neck`
- **Source chunk:** `patient_facing/pdq_head_and_neck_adult_laryngeal_treatment::12` (98 tokens)
- **Document:** Laryngeal Cancer Treatment (PDQ®) - Patient Version
- **Section:** Treatment Option Overview > There are different types of treatment for patients with laryngeal cancer.

**Chunk text:**

> Different types of treatment are available for patients with laryngeal cancer. Some treatments are standard (the currently used treatment), and some are being tested in clinical trials. A treatment clinical trial is a research study meant to help improve current treatments or obtain information on new treatments for patients with cancer. When clinical trials show that a new treatment is better than the standard treatment, the new treatment may become the standard treatment. Patients may want to think about taking part in a clinical trial. Some clinical trials are open only to patients who have not started treatment.

**Verdict (fill in):** GOOD / BAD -

---

## 12. How do external radiation therapy and systemic chemotherapy differ in how they deliver cancer treatment?

- **Why in this sample:** retrieval MISSED the source chunk
- **Self-rated confidence:** 5/5
- **Tier:** `patient_facing` | **Document's cancer-type label:** `liver`
- **Source chunk:** `patient_facing/pdq_gallbladder_gallbladder_treatment::23` (101 tokens)
- **Document:** Gallbladder Cancer Treatment (PDQ®) - Patient Version
- **Section:** Treatment Option Overview > The following types of treatment are used:

**Chunk text:**

> **Radiation therapy.** Radiation therapy is a cancer treatment that uses high-energy x-rays or other types of radiation to kill cancer cells or keep them from growing. External radiation therapy uses a machine outside the body to send radiation toward area of the body with cancer. **Chemotherapy.** Chemotherapy is a cancer treatment that uses drugs to stop the growth of cancer cells, either by killing the cells or by stopping the cells from dividing. When chemotherapy is taken by mouth or injected into a vein or muscle, the drugs enter the bloodstream and can reach cancer cells throughout the body (systemic therapy).

**Verdict (fill in):** GOOD / BAD -

---

## 13. What percentage of pancreatic cancers feature a KRAS gene mutation?

- **Why in this sample:** retrieval MISSED the source chunk
- **Self-rated confidence:** 5/5
- **Tier:** `patient_facing` | **Document's cancer-type label:** `pancreatic`
- **Source chunk:** `patient_facing/pancreatic_cancer::15` (184 tokens)
- **Document:** Pancreatic Cancer Treatment (PDQ®) - Patient Version
- **Section:** Treatment Option Overview > The following types of treatment are used:

**Chunk text:**

> - capecitabine - fluorouracil (5-FU) - gemcitabine - irinotecan - irinotecan sucrosofate (also called nanoliposomal irinotecan) - leucovorin (a vitamin that improves the effectiveness of 5-FU) - oxaliplatin Combinations of these drugs may be used. Other chemotherapy drugs not listed here may also be used. **Chemoradiation therapy.** Chemoradiation therapy combines chemotherapy and radiation therapy to increase the effects of both. **Targeted therapy.** Targeted therapy uses drugs or other substances to block the action of specific enzymes, proteins, or other molecules involved in the growth and spread of cancer cells. A small number of pancreatic cancers may respond to targeted therapy. Molecular testing of the tumor is important and can help your doctor decide whether you are a candidate for targeted therapy. Targeted therapies used to treat pancreatic cancer include: - dabrafenib with trametinib - entrectinib - erlotinib - larotrectinib - olaparib - selpercatinib - zenocutuzumab-zbco Daraxonrasib is an experimental targeted therapy taken by mouth that targets mutations in the KRAS gene. Nine out of ten pancreatic cancers have this mutation, and it is one of the earliest gene chan

**Verdict (fill in):** GOOD / BAD -

---

## 14. What type of study aims to improve existing therapies or gather data on novel cancer treatments?

- **Why in this sample:** retrieval MISSED the source chunk
- **Self-rated confidence:** 5/5
- **Tier:** `patient_facing` | **Document's cancer-type label:** `prostate`
- **Source chunk:** `patient_facing/prostate_cancer::12` (98 tokens)
- **Document:** Prostate Cancer Treatment (PDQ®) - Patient Version
- **Section:** Treatment Option Overview > There are different types of treatment for people with prostate cancer.

**Chunk text:**

> Different types of treatment are available for patients with prostate cancer. Some treatments are standard (the currently used treatment), and some are being tested in clinical trials. A treatment clinical trial is a research study meant to help improve current treatments or obtain information on new treatments for patients with cancer. When clinical trials show that a new treatment is better than the standard treatment, the new treatment may become the standard treatment. Patients may want to think about taking part in a clinical trial. Some clinical trials are open only to patients who have not started treatment.

**Verdict (fill in):** GOOD / BAD -

---

## 15. Which fusion gene is uniquely and specifically associated with high-grade serous ovarian cancer?

- **Why in this sample:** retrieval MISSED the source chunk
- **Self-rated confidence:** 5/5
- **Tier:** `wikipedia_general` | **Document's cancer-type label:** `leukemia`
- **Source chunk:** `wikipedia_general/fusion_gene::2` (210 tokens)
- **Document:** Fusion gene
- **Section:** Oncogenes

**Chunk text:**

> It has been known for 30 years that the corresponding gene fusion plays an important role in tumorigenesis. Fusion genes can contribute to tumor formation because fusion genes can produce much more active abnormal protein than non-fusion genes. Often, fusion genes are oncogenes that cause cancer; these include BCR-ABL, TEL-AML1 (ALL with t(12 ; 21)), AML1-ETO (M2 AML with t(8 ; 21)), and TMPRSS2-ERG with an interstitial deletion on chromosome 21, often occurring in prostate cancer. In the case of TMPRSS2-ERG, by disrupting androgen receptor (AR) signaling and inhibiting AR expression by oncogenic ETS transcription factor, the fusion product regulates the prostate cancer. Most fusion genes are found from hematological cancers, sarcomas, and prostate cancer. BCAM-AKT2 is a fusion gene that is specific and unique to high-grade serous ovarian cancer. Oncogenic fusion genes may lead to a gene product with a new or different function from the two fusion partners. Alternatively, a proto-oncogene is fused to a strong promoter, and thereby the oncogenic function is set to function by an upregulation caused by the strong promoter of the upstream fusion partner. The latter is common in lympho

**Verdict (fill in):** GOOD / BAD -

---

## 16. Which specific patient populations should be monitored for increased serum triglycerides when taking raloxifene?

- **Why in this sample:** retrieval MISSED the source chunk
- **Self-rated confidence:** 5/5
- **Tier:** `clinical_reference` | **Document's cancer-type label:** `breast`
- **Source chunk:** `clinical_reference/label_raloxifene_raloxifene_hydrochloride_raloxifene_f5c25553::12` (207 tokens)
- **Document:** Raloxifene Hydrochloride (Raloxifene) Tablet
- **Section:** Warnings and Precautions

**Chunk text:**

> **5.5 Hepatic Impairment.** Raloxifene hydrochloride tablets should be used with caution in patients with hepatic impairment. Safety and efficacy have not been established in patients with hepatic impairment. **5.6 Concomitant Estrogen Therapy.** The safety of concomitant use of raloxifene hydrochloride tablets with systemic estrogens has not been established and its use is not recommended. **5.7 History of Hypertriglyceridemia when Treated with Estrogens.** Limited clinical data suggest that some women with a history of marked hypertriglyceridemia (>5.6 mmol/L or >500 mg/dL) in response to treatment with oral estrogen or estrogen plus progestin may develop increased levels of triglycerides when treated with raloxifene hydrochloride tablets. Women with this medical history should have serum triglycerides monitored when taking raloxifene hydrochloride tablets. **5.8 Renal Impairment.** Raloxifene hydrochloride tablets should be used with caution in patients with moderate or severe renal impairment. Safety and efficacy have not been established in patients with moderate or severe renal impairment. **5.9 History of Breast Cancer.** Raloxifene hydrochloride tablets have not been adequa

**Verdict (fill in):** GOOD / BAD -

---

## 17. What is the concentration of micronized megestrol acetate in each milliliter of the oral suspension?

- **Why in this sample:** retrieval MISSED the source chunk
- **Self-rated confidence:** 5/5
- **Tier:** `clinical_reference` | **Document's cancer-type label:** `general`
- **Source chunk:** `clinical_reference/label_megestrol_acetate_megestrol_acetate_suspension_edef65d1::15` (135 tokens)
- **Document:** Megestrol Acetate Suspension
- **Section:** Description

**Chunk text:**

> Megestrol Acetate Oral Suspension, USP contains megestrol acetate, a synthetic derivative of the steroid hormone, progesterone. Megestrol acetate is a white, crystalline solid chemically designated as 17-Hydroxy-6-methylpregna-4,6-diene-3,20-dione acetate. Solubility at 37°C in water is 2 mcg per mL, solubility in plasma is 24 mcg per mL. Its molecular weight is 384.52. The chemical formula is C24H32O4 and the structural formula is represented as follows: Megestrol acetate oral suspension is supplied as an oral suspension containing 40 mg of micronized megestrol acetate per mL. Megestrol acetate oral suspension contains the following inactive ingredients: alcohol (max 0.06% v/v from flavor), artificial lime flavor, citric acid monohydrate, docusate sodium, glycerin, natural and artificial lemon flavor, purified water, sodium benzoate, sodium citrate dihydrate, sucrose and xanthan gum. Megestrol acetate oral suspension, 40 mg/mL complies with USP Dissolution Test 2.

**Verdict (fill in):** GOOD / BAD -

---

## 18. How long should male patients taking sorafenib use effective contraception after their final dose?

- **Why in this sample:** retrieval MISSED the source chunk
- **Self-rated confidence:** 5/5
- **Tier:** `clinical_reference` | **Document's cancer-type label:** `liver`
- **Source chunk:** `clinical_reference/label_sorafenib_sorafenib_tablet_film_coated_dae598f7::14` (213 tokens)
- **Document:** Sorafenib Tablet, Film Coated
- **Section:** Warnings and Precautions

**Chunk text:**

> **5.11 Embryo-Fetal Toxicity.** Based on its mechanism of action and findings in animals, sorafenib may cause fetal harm when administered to a pregnant woman. Sorafenib caused embryo-fetal toxicities in animals at maternal exposures that were significantly lower than the human exposures at the recommended dose of 400 mg twice daily. Advise pregnant women and females of reproductive potential of the potential risk to a fetus. Advise females of reproductive potential to use effective contraception during treatment and for 6 months following the last dose of sorafenib. Advise male patients with female partners of reproductive potential and pregnant partners to use effective contraception during treatment and for 3 months following the last dose of sorafenib. **5.12 Impairment of Thyroid Stimulating Hormone Suppression in Differentiated Thyroid Carcinoma.** Sorafenib impairs exogenous thyroid suppression. In the DECISION (DTC) study, 99% of patients had a baseline thyroid stimulating hormone (TSH) level less than 0.5 mU/L. Elevation of TSH level above 0.5 mU/L was observed in 41% of sorafenib-treated patients as compared with 16% of those receiving placebo patients. For patients with 

**Verdict (fill in):** GOOD / BAD -

---

## 19. What is the minimum required left ventricular ejection fraction for patient eligibility in this bone marrow transplantation study?

- **Why in this sample:** retrieval MISSED the source chunk
- **Self-rated confidence:** 5/5
- **Tier:** `clinical_trials` | **Document's cancer-type label:** `leukemia`
- **Source chunk:** `clinical_trials/leukemia_reduced_intensity_related_donor_bone_marrow_transplant_nct01135329::10` (220 tokens)
- **Document:** Reduced-intensity, Related-donor Bone Marrow Transplantation Followed by High-dose Cyclophosphamide for Hematologic Cancers (NCT01135329)
- **Section:** Eligibility Criteria

**Chunk text:**

> Relapsed or refractory acute leukemia in second or subsequent remission 5. Poor-risk acute leukemia in first remission 6. AML with at least one of the following: - AML arising from MDS or a myeloproliferative disorder, or secondary AML - Presence of Flt3 internal tandem duplications - Poor-risk cytogenetics - Primary refractory disease - ALL (leukemia and/or lymphoma) with at least one of the following: - Adverse cytogenetics - Clear evidence of hypodiploidy - Primary refractory disease - Biphenotypic leukemia - MDS with at least one of the following features: - Poor-risk cytogenetics - IPSS score of INT-2 or greater - Treatment-related MDS - MDS diagnosed before age 21 years - Progression on or lack of response to standard DNA-methyltransferase inhibitor therapy - Life-threatening cytopenias, including those generally requiring greater than weekly transfusions 7. Interferon- or imatinib-refractory CML in first chronic phase, or non-blast crisis CML beyond first chronic phase 8. Philadelphia chromosome negative myeloproliferative disease (including myelofibrosis) 9. Chronic myelomonocytic leukemia 10. Juvenile myelomonocytic leukemia - For patients with SLL, CLL, or prolymphocytic 

**Verdict (fill in):** GOOD / BAD -

---

## 20. What are the two primary assessment scales commonly used to evaluate the severity of oral mucositis?

- **Why in this sample:** random control
- **Self-rated confidence:** 5/5
- **Tier:** `wikipedia_general` | **Document's cancer-type label:** `head_and_neck`
- **Source chunk:** `wikipedia_general/mucositis::6` (195 tokens)
- **Document:** Mucositis
- **Section:** Diagnosis

**Chunk text:**

> Diagnosis is based on the symptoms the patient is experiencing and the appearance of the tissues of the mouth following chemotherapy, bone marrow transplants or radiotherapy. Red burn-like sores or ulcers throughout the mouth is enough to diagnose mucositis. The severity of oral mucositis can be evaluated using several different assessment tools. Two of the most commonly used are the World Health Organization (WHO) Oral Toxicity score and the National Cancer Institute Common Toxicity Criteria (NCI-CTC) for Oral Mucositis. While the NCI system has separate scores for appearance (erythema and ulceration) and function (pain and ability to eat solids, liquids, or nothing by mouth), the WHO score combines both elements into a single score that grades the severity of the condition from 0 (no oral mucositis) to 4 (swallowing not possible such that patient needs supplementary nutrition). Another scale developed in 1999, the Oral Mucositis Assessment Scale (OMAS) has been shown to be highly reproducible between observers, responsive over time, and accurate in recording symptoms associated with mucositis. The OMAS provides an objective assessment of oral mucositis based on assessment of the 

**Verdict (fill in):** GOOD / BAD -

---

## 21. Which organization served as the lead sponsor for the clinical trial evaluating combination chemotherapy and peripheral stem cell transplantation in children with recurrent lymphoma?

- **Why in this sample:** random control
- **Self-rated confidence:** 5/5
- **Tier:** `clinical_trials` | **Document's cancer-type label:** `lymphoma`
- **Source chunk:** `clinical_trials/lymphoma_combination_chemotherapy_followed_by_peripheral_stem_c_nct00002941::0` (79 tokens)
- **Document:** Combination Chemotherapy Followed by Peripheral Stem Cell Transplantation in Treating Children With Recurrent or Refractory Hodgkin's or Non-Hodgkin's Lymphoma (NCT00002941)
- **Section:** Introduction

**Chunk text:**

> > Source: https://clinicaltrials.gov/study/NCT00002941 > ClinicalTrials.gov study registry record (U.S. National Library of Medicine). Public domain (U.S. Government work). > Registry identifier: NCT00002941 > Record status: Completed; Interventional, Phase2 > Lead sponsor: Children's Oncology Group > This is a record of what a study was registered to do. It is NOT clinical guidance, NOT a finding, and the eligibility criteria below are the criteria the record lists for that study - not an assessment of any reader. Not medical advice.

**Verdict (fill in):** GOOD / BAD -

---

## 22. How is talazoparib administered on the first day in the pediatric recurrent solid tumors study?

- **Why in this sample:** random control
- **Self-rated confidence:** 5/5
- **Tier:** `clinical_trials` | **Document's cancer-type label:** `sarcoma`
- **Source chunk:** `clinical_trials/sarcoma_study_of_onivyde_with_talazoparib_or_temozolomide_in_c_nct04901702::16` (94 tokens)
- **Document:** Study of Onivyde With Talazoparib or Temozolomide in Children With Recurrent Solid Tumors and Ewing Sarcoma (NCT04901702)
- **Section:** Interventions

**Chunk text:**

> The record lists these interventions: - Drug: Onivyde - Given intravenous on Days 1 and 8 - Drug: Talazoparib - Given orally twice on Day 1 (daily maximum is 1000mcg/day), then daily on Days 2-6 - Drug: Temozolomide - Given once a day on Days 1-5. Study arms: - (Arm A) ONI plus TAL (Active comparator): The phase I/II study will evaluate a treatment regimen; nanoliposomal irinotecan (nal-IRN, Onivyde) plus talazoparib (TAL) - (Arm B) ONI plus TMZ (Active comparator): The phase I/II study will evaluate a treatment regimen; Onivyde (ONI) plus temozolomide (TMZ)

**Verdict (fill in):** GOOD / BAD -

---

## 23. Is a starting dose modification required for cobimetinib in patients with moderate hepatic impairment?

- **Why in this sample:** random control
- **Self-rated confidence:** 5/5
- **Tier:** `clinical_reference` | **Document's cancer-type label:** `melanoma`
- **Source chunk:** `clinical_reference/label_cobimetinib_cotellic_cobimetinib_tablet_film_coa_c387579e::25` (82 tokens)
- **Document:** Cotellic (Cobimetinib) Tablet, Film Coated
- **Section:** Use in Specific Populations

**Chunk text:**

> **8.6 Hepatic Impairment.** Adjustment in the starting dose of COTELLIC is not required in patients with mild (Child-Pugh score A), moderate (Child-Pugh B) or severe (Child-Pugh C) hepatic impairment. **8.7 Renal Impairment.** No dedicated pharmacokinetic trial in patients with renal impairment has been conducted. Dose adjustment is not recommended for mild to moderate renal impairment (CLcr 30 to 89 mL/min) based on the results of the population pharmacokinetic analysis. A recommended dose has not been established for patients with severe renal impairment.

**Verdict (fill in):** GOOD / BAD -

---

## 24. What is the median progression-free survival for patients with locally advanced intrahepatic cholangiocarcinoma treated with standard gemcitabine-cisplatin therapy?

- **Why in this sample:** random control
- **Self-rated confidence:** 5/5
- **Tier:** `clinical_trials` | **Document's cancer-type label:** `liver`
- **Source chunk:** `clinical_trials/liver_low_dose_radiation_therapy_to_the_whole_liver_with_gem_nct02254681::11` (150 tokens)
- **Document:** Low-Dose Radiation Therapy to the Whole Liver With Gemcitabine and Cisplatin in IHC (NCT02254681)
- **Section:** Study Summary

**Chunk text:**

> Based on data from the ABC trial establishing gem-cis as the standard of care for locally advanced and/or metastatic cholangiocarcinoma, the primary goal of this phase II study is to explore the safety and efficacy of using a combination of LDFRT as a chemopotentiator and concurrent gem-cis for mass-forming IHC. The pivotal Advanced Biliary Tract Cancer (ABC) Trial established combination gemcitabine-cisplatin (gem-cis) therapy as the standard of care for patients with locally advanced and/or metastatic IHC. While the majority of patients experience initial disease stabilization after therapy (e.g. stable disease, partial response, or complete response) partial or complete response occurs in only approximately 20% of patients. Smaller trials comprising other chemotherapeutics with or without anti-biologic agents report similar results. Moreover, disease stabilization is short lived with median progression free survival of only six-eight months. Thus, there is a pressing need for more effective liver directed therapy for locally advanced disease.

**Verdict (fill in):** GOOD / BAD -

---

## 25. What specific immunotherapy drug is utilized for treating prostate cancer that has spread to other areas?

- **Why in this sample:** random control
- **Self-rated confidence:** 5/5
- **Tier:** `patient_facing` | **Document's cancer-type label:** `prostate`
- **Source chunk:** `patient_facing/pdq_prostate_prostate_treatment::15` (134 tokens)
- **Document:** Prostate Cancer Treatment (PDQ®) - Patient Version
- **Section:** Treatment Option Overview > The following types of treatment are used:

**Chunk text:**

> Immunotherapy is a treatment that uses the patient's immune system to fight cancer. Substances made by the body or made in a laboratory are used to boost, direct, or restore the body's natural defenses against cancer. Sipuleucel-T is a type of immunotherapy used to treat prostate cancer that has metastasized (spread to other parts of the body). For more information, see Drugs Approved for Prostate Cancer. **Bisphosphonate therapy.** Bisphosphonate drugs, such as clodronate or zoledronate, reduce bone disease when cancer has spread to the bone. Men who are treated with antiandrogen therapy or orchiectomy are at an increased risk of bone loss. In these men, bisphosphonate drugs lessen the risk of bone fracture (breaks). The use of bisphosphonate drugs to prevent or slow the growth of bone metastases is being studied in clinical trials.

**Verdict (fill in):** GOOD / BAD -

---

## 26. What percentage of oncology care providers reported having at least one patient with suicidal ideation in the past year?

- **Why in this sample:** random control
- **Self-rated confidence:** 5/5
- **Tier:** `clinical_reference` | **Document's cancer-type label:** `general`
- **Source chunk:** `clinical_reference/pdq_coping_feelings_depression::19` (170 tokens)
- **Document:** Depression (PDQ®) - Health Professional Version
- **Section:** Assessment and Diagnosis > Diagnosis

**Chunk text:**

> - Careful assessment of the person’s perception of the illness. - Medical history. - Personal or family history of depression or thoughts of suicide. - Current mental status, and physical status, as well as treatment and disease effects. - Concurrent life stressors. - Availability of social supports. More than 90% of patients indicate that they prefer to discuss emotional issues with their physician, but more than one-quarter of patients feel that the physician must initiate any discussion of that topic. Suicidal ideation is not uncommon among patients with cancer and, when it occurs, is frightening for the individual, the health professional, and the family. In one study of 354 health care providers working with oncology patients in Germany, 83.3% reported that they had at least one patient with suicidal ideation in the past year, and 59% reported having one to three suicidal patients annually. This experience was distressing for 88.1% of providers. In addition, over 20% of providers reported feeling overwhelmed when confronted with a suicidal patient.[Level of evidence: II]

**Verdict (fill in):** GOOD / BAD -

---

## 27. What imaging technique and diffusion-weighted imaging b-value are recommended to improve rectal cancer staging accuracy?

- **Why in this sample:** random control
- **Self-rated confidence:** 5/5
- **Tier:** `research_literature` | **Document's cancer-type label:** `colorectal`
- **Source chunk:** `research_literature/colorectal_the_application_of_combined_pet_mri_in_staging_and_r_pmc12564971::12` (220 tokens)
- **Document:** The Application of Combined PET/MRI in Staging and Response Assessment of Rectal Cancer
- **Section:** Results

**Chunk text:**

> Their study recommended against the use of air insufflation for rectal distension with contrast material. T2-weighted imaging with fat suppression is also not recommended as part of the standard protocol. High b-value diffusion-weighted imaging (DWI) (≥800 sec/mm2) can improve staging accuracy, especially for restaging after chemoradiotherapy and for enhancing the detection of tumors and lymph nodes during primary staging. Usage of spasmolytic agents like glucagon or hyoscine butyl bromide may help reduce motion artifacts from peristalsis if or when given before the MR exam or before exhibiting motion-sensitive sequences such as DWI or DCE. Griethuysen et al. found that using a micro-enema before rectal DWI can reduce artifacts and improve assessment of residual tumors. In another study, Lee et al. mentioned an efficient [18F]FDG-PET/MRI protocol including Dixon-VIBE, T1-weighted, and T2-weighted images targeted to characterize liver tumors and lesions. Their proposed protocol takes about 30 min and they reported 95.7% sensitivity for all primary tumors. The PET/Dixon-VIBE/T1/T2 MRI protocol was effective in TNM staging, with 7 out of 14 patients with distant metastases detectable.

**Verdict (fill in):** GOOD / BAD -

---

## 28. What was the most common RET fusion partner in treatment-naïve RET fusion-positive NSCLC patients?

- **Why in this sample:** random control
- **Self-rated confidence:** 5/5
- **Tier:** `clinical_reference` | **Document's cancer-type label:** `lung`
- **Source chunk:** `clinical_reference/label_pralsetinib_gavreto_pralsetinib_capsule_16edd46e::30` (174 tokens)
- **Document:** Gavreto (Pralsetinib) Capsule
- **Section:** Clinical Studies

**Chunk text:**

> 10 had measurable CNS metastases at baseline as assessed by BICR. No patients received radiation therapy (RT) to the brain within 2 months prior to study entry. Responses in intracranial lesions were observed in 7 of these 10 patients including 2 patients with a CNS complete response; 71% of responders had a DOR of ≥ 6 months. Treatment-naïve RET Fusion-Positive NSCLC Efficacy was evaluated in 107 patients with treatment-naïve RET fusion-positive NSCLC with measurable disease enrolled into ARROW. The median age was 62 years (range 30 to 87); 53% were female, 49% were White, 45% were Asian, and 2.8% were Hispanic or Latino. ECOG performance status was 0-1 for 99% of the patients and 98% of patients had metastatic disease; 28% had either history of or current CNS metastasis. RET fusions were detected in 68% of patients using NGS (30% tumor samples; 17% blood or plasma; 22% unknown) and 19% using FISH. The most common RET fusion partners were KIF5B (71%) and CCDC6 (18%). Efficacy results for treatment-naïve RET fusion-positive NSCLC are summarized in.

**Verdict (fill in):** GOOD / BAD -

---

## 29. Why does brachytherapy reduce the chance for surviving cancer cells to grow between doses compared to other techniques?

- **Why in this sample:** random control
- **Self-rated confidence:** 5/5
- **Tier:** `wikipedia_general` | **Document's cancer-type label:** `prostate`
- **Source chunk:** `wikipedia_general/brachytherapy::3` (177 tokens)
- **Document:** Brachytherapy
- **Section:** Introduction

**Chunk text:**

> A feature of brachytherapy is that the irradiation affects only a very localized area around the radiation sources. Exposure to radiation of healthy tissues farther away from the sources is therefore reduced. In addition, if the patient moves or if there is any movement of the tumour within the body during treatment, the radiation sources retain their correct position in relation to the tumour. These characteristics of brachytherapy provide advantages over EBRT – the tumour can be treated with very high doses of localised radiation whilst reducing the probability of unnecessary damage to surrounding healthy tissues. A course of brachytherapy can be completed in less time than other radiotherapy techniques. This can help reduce the chance for surviving cancer-cells to divide and grow in the intervals between each radiotherapy dose. Patients typically have to make fewer visits to the radiotherapy clinic compared with EBRT, and may receive the treatment as outpatients. This makes treatment accessible and convenient for many patients. These features of brachytherapy mean that most patients are able to tolerate the brachytherapy procedure very well.

**Verdict (fill in):** GOOD / BAD -

---

## 30. What approximate X-ray energy level is typically utilized during breast examination and screening procedures?

- **Why in this sample:** random control
- **Self-rated confidence:** 5/5
- **Tier:** `wikipedia_general` | **Document's cancer-type label:** `breast`
- **Source chunk:** `wikipedia_general/mammography::0` (85 tokens)
- **Document:** Mammography
- **Section:** Introduction

**Chunk text:**

> > Source: https://en.wikipedia.org/wiki/Mammography > Text adapted from Wikipedia (CC BY-SA 4.0), cleaned from wikitext for > the ClinicalRAG demo. Not medical advice. > Wikipedia revision id: 1383148001 > Curated excerpt: leading sections only, trimmed to ~1300 words. Mammography (also called mastography; DICOM modality: MG) is the process of using low-energy X-rays (usually around 30 kVp) to examine the human breast for diagnosis and screening. The goal of mammography is the early detection of breast cancer, typically through detection of characteristic masses, microcalcifications, asymmetries, and distortions.

**Verdict (fill in):** GOOD / BAD -

---
