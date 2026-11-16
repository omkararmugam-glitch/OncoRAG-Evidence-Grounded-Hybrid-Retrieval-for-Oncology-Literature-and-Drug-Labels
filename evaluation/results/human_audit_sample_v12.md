# Human audit sample: synthetic questions (v1.2)

**These questions are SYNTHETIC**: an LLM wrote each from one chunk. Please judge each: is it a question a reader could ask, and is the source chunk a right answer? The model rated nearly all of its own questions 4 or 5, so self-confidence was useless for choosing; this sample is the retrieval FAILURES first (15 of 15) and a RANDOM CONTROL of passes (15). The original v1.0 sample is kept in `human_audit_sample.md`.

## 1. retrieval failure · patient_facing · lung

**Question:** What therapeutic options are available for treating non-small cell lung cancer?

**Source chunk:** `patient_facing/mplus_lung_cancer::7` — Lung Cancer / What are the treatments for lung cancer?

**Rank of the source chunk in the top 5:** not retrieved; document rank: not retrieved

**Your judgement:** question reasonable? [ ]  chunk is a right answer? [ ]  better chunk exists? [ ]

## 2. retrieval failure · clinical_reference · sarcoma

**Question:** What is the recommended daily dose of pazopanib for patients with moderate hepatic impairment?

**Source chunk:** `clinical_reference/label_pazopanib_pazopanib_tablet_film_coated_d3e8dd09::4` — Pazopanib Tablet, Film Coated / Dosage and Administration

**Rank of the source chunk in the top 5:** not retrieved; document rank: 5

**Your judgement:** question reasonable? [ ]  chunk is a right answer? [ ]  better chunk exists? [ ]

## 3. retrieval failure · clinical_reference · ovarian

**Question:** What is the initial plasma half-life of carboplatin following an intravenous infusion in patients with normal kidney function?

**Source chunk:** `clinical_reference/label_carboplatin_carboplatin_injection_solution_5484d2f0::30` — Carboplatin Injection, Solution / Clinical Pharmacology

**Rank of the source chunk in the top 5:** not retrieved; document rank: 2

**Your judgement:** question reasonable? [ ]  chunk is a right answer? [ ]  better chunk exists? [ ]

## 4. retrieval failure · clinical_reference · lung

**Question:** Which liver function tests should be measured prior to each cycle of docetaxel injection therapy?

**Source chunk:** `clinical_reference/label_docetaxel_docetaxel_injection_solution_a6417655::28` — Docetaxel Injection, Solution / Warnings and Precautions

**Rank of the source chunk in the top 5:** not retrieved; document rank: 3

**Your judgement:** question reasonable? [ ]  chunk is a right answer? [ ]  better chunk exists? [ ]

## 5. retrieval failure · research_literature · melanoma

**Question:** What trend has been observed in the mean age of patients diagnosed with cutaneous melanoma over the studied period?

**Source chunk:** `research_literature/melanoma_twenty_one_years_of_cutaneous_melanoma_stage_shift_a_pmc13718903::10` — Twenty-one years of cutaneous melanoma: stage shift, anatomical patterns and diagnostic trends from a Southern European tertiary center / Discussion

**Rank of the source chunk in the top 5:** not retrieved; document rank: 1

**Your judgement:** question reasonable? [ ]  chunk is a right answer? [ ]  better chunk exists? [ ]

## 6. retrieval failure · clinical_trials · lymphoma

**Question:** What type of targeted therapeutic agent is belantamab mafodotin classified as?

**Source chunk:** `clinical_trials/lymphoma_belantamab_mafodotin_in_plasmablastic_lymphoma_alk_lar_nct04676360::3` — Belantamab Mafodotin In Plasmablastic Lymphoma & ALK+ Large B-Cell Lymphoma (NCT04676360) / Study Summary

**Rank of the source chunk in the top 5:** not retrieved; document rank: 4

**Your judgement:** question reasonable? [ ]  chunk is a right answer? [ ]  better chunk exists? [ ]

## 7. retrieval failure · patient_facing · melanoma

**Question:** What is the most frequently diagnosed form of skin cancer in the United States?

**Source chunk:** `patient_facing/pdq_skin_skin_prevention::4` — Skin Cancer Prevention (PDQ®) - Patient Version / General Information About Skin Cancer > Skin cancer is the most common cancer in the United States.

**Rank of the source chunk in the top 5:** not retrieved; document rank: not retrieved

**Your judgement:** question reasonable? [ ]  chunk is a right answer? [ ]  better chunk exists? [ ]

## 8. retrieval failure · clinical_trials · sarcoma

**Question:** What surgical procedure is performed on soft tissue sarcoma patients after they complete their preoperative radiation treatment?

**Source chunk:** `clinical_trials/sarcoma_nbtxr3_crystalline_nanoparticles_and_radiation_therapy_nct02379845::4` — NBTXR3 Crystalline Nanoparticles and Radiation Therapy in Treating Randomized Patients in Two Arms With Soft Tissue Sarcoma of the Extremity and Trunk Wall (NCT02379845) / Study Summary

**Rank of the source chunk in the top 5:** not retrieved; document rank: not retrieved

**Your judgement:** question reasonable? [ ]  chunk is a right answer? [ ]  better chunk exists? [ ]

## 9. retrieval failure · clinical_reference · colorectal

**Question:** What baseline neutrophil count threshold leads to a recommendation against using capecitabine tablets?

**Source chunk:** `clinical_reference/label_capecitabine_capecitabine_tablet_d23f023a::19` — Capecitabine Tablet / Warnings and Precautions

**Rank of the source chunk in the top 5:** not retrieved; document rank: 1

**Your judgement:** question reasonable? [ ]  chunk is a right answer? [ ]  better chunk exists? [ ]

## 10. retrieval failure · patient_facing · head_and_neck

**Question:** What type of research study aims to improve current treatments or evaluate new ones for cancer?

**Source chunk:** `patient_facing/pdq_thyroid_thyroid_treatment::14` — Thyroid Cancer Treatment (PDQ®) - Patient Version / Treatment Option Overview > There are different types of treatment for patients with thyroid cancer.

**Rank of the source chunk in the top 5:** not retrieved; document rank: not retrieved

**Your judgement:** question reasonable? [ ]  chunk is a right answer? [ ]  better chunk exists? [ ]

## 11. retrieval failure · research_literature · lymphoma

**Question:** What is the most common subtype of non-Hodgkin lymphoma?

**Source chunk:** `research_literature/lymphoma_cavitary_lung_lesion_as_the_initial_presentation_of_pmc13677120::3` — Cavitary Lung Lesion as the Initial Presentation of Diffuse Large B-Cell Lymphoma: A Case Report With Review of the Literature / Introduction

**Rank of the source chunk in the top 5:** not retrieved; document rank: 3

**Your judgement:** question reasonable? [ ]  chunk is a right answer? [ ]  better chunk exists? [ ]

## 12. retrieval failure · clinical_reference · genitourinary

**Question:** What action should be taken for a patient who develops confirmed Stevens-Johnson syndrome while receiving Padcev?

**Source chunk:** `clinical_reference/label_enfortumab_vedotin_padcev_ejfv_enfortumab_vedotin_injec_b5631d3e::14` — Padcev Ejfv (Enfortumab Vedotin) Injection, Powder / Warnings and Precautions

**Rank of the source chunk in the top 5:** not retrieved; document rank: 1

**Your judgement:** question reasonable? [ ]  chunk is a right answer? [ ]  better chunk exists? [ ]

## 13. retrieval failure · patient_facing · head_and_neck

**Question:** What demographic factors and exposures are known to influence the likelihood of developing thyroid cancer?

**Source chunk:** `patient_facing/pdq_thyroid_thyroid_treatment::4` — Thyroid Cancer Treatment (PDQ®) - Patient Version / General Information About Thyroid Cancer > Age, sex, and being exposed to radiation can affect the risk of thyroid cancer.

**Rank of the source chunk in the top 5:** not retrieved; document rank: not retrieved

**Your judgement:** question reasonable? [ ]  chunk is a right answer? [ ]  better chunk exists? [ ]

## 14. retrieval failure · wikipedia_general · genitourinary

**Question:** What are the most common distant sites to which bladder cancer metastasizes?

**Source chunk:** `wikipedia_general/bladder_cancer::4` — Bladder cancer / Signs and symptoms

**Rank of the source chunk in the top 5:** not retrieved; document rank: not retrieved

**Your judgement:** question reasonable? [ ]  chunk is a right answer? [ ]  better chunk exists? [ ]

## 15. retrieval failure · clinical_reference · brain

**Question:** What are some examples of childhood embryonal tumors listed in the central nervous system tumor classification?

**Source chunk:** `clinical_reference/pdq_brain_child_brain_treatment::7` — Childhood Brain and Spinal Cord Tumors Summary Index (PDQ®) - Health Professional Version / Type of Childhood Brain and Spinal Cord Tumors

**Rank of the source chunk in the top 5:** not retrieved; document rank: not retrieved

**Your judgement:** question reasonable? [ ]  chunk is a right answer? [ ]  better chunk exists? [ ]

## 16. control (retrieved) · patient_facing · leukemia

**Question:** What complications can arise from the excess blood cells produced in polycythemia vera?

**Source chunk:** `patient_facing/pdq_myeloproliferative_chronic_treatment::5` — Myeloproliferative Neoplasms Treatment (PDQ®) - Patient Version / Polycythemia Vera > Polycythemia vera is a disease in which too many red blood cells are made in the bone marrow.

**Rank of the source chunk in the top 5:** 1; document rank: 1

**Your judgement:** question reasonable? [ ]  chunk is a right answer? [ ]  better chunk exists? [ ]

## 17. control (retrieved) · patient_facing · breast

**Question:** What factors influence the prognosis and chance of recovery for carcinoma of unknown primary?

**Source chunk:** `patient_facing/pdq_unknown_primary_unknown_primary_treatment::8` — Carcinoma of Unknown Primary Treatment (PDQ®) - Patient Version / General Information About Carcinoma of Unknown Primary > Certain factors affect prognosis (chance of recovery).

**Rank of the source chunk in the top 5:** 1; document rank: 1

**Your judgement:** question reasonable? [ ]  chunk is a right answer? [ ]  better chunk exists? [ ]

## 18. control (retrieved) · research_literature · prostate

**Question:** Which patient-derived xenograft model transitioning from adenocarcinoma to neuroendocrine prostate cancer was used to test the NEURAL-PC classifier?

**Source chunk:** `research_literature/prostate_deep_learning_based_histologic_classifiers_enable_mo_pmc13726411::13` — Deep learning–based histologic classifiers enable molecular subtyping of metastatic prostate cancer / Results

**Rank of the source chunk in the top 5:** 1; document rank: 1

**Your judgement:** question reasonable? [ ]  chunk is a right answer? [ ]  better chunk exists? [ ]

## 19. control (retrieved) · patient_facing · prostate

**Question:** What effect did taking 1 mg folic acid supplements have on prostate cancer risk in studies?

**Source chunk:** `patient_facing/pdq_prostate_prostate_prevention::7` — Prostate Cancer Prevention (PDQ®) - Patient Version / Prostate Cancer Prevention > The following protective factors may decrease the risk of prostate cancer:

**Rank of the source chunk in the top 5:** 2; document rank: 2

**Your judgement:** question reasonable? [ ]  chunk is a right answer? [ ]  better chunk exists? [ ]

## 20. control (retrieved) · research_literature · head_and_neck

**Question:** What is recommended as a practical alternative for staging anaplastic thyroid cancer when 18F-FDG PET/CT is not accessible?

**Source chunk:** `research_literature/head_and_neck_latin_american_thyroid_society_expert_panel_consensu_pmc13560782::23` — Latin American Thyroid Society expert panel consensus on anaplastic / STAGING AND PRE-THERAPY ASSESSMENT

**Rank of the source chunk in the top 5:** 1; document rank: 1

**Your judgement:** question reasonable? [ ]  chunk is a right answer? [ ]  better chunk exists? [ ]

## 21. control (retrieved) · patient_facing · brain

**Question:** What specific surgical procedure involves removing the eye and a portion of the optic nerve in retinoblastoma treatment?

**Source chunk:** `patient_facing/pdq_retinoblastoma_retinoblastoma_treatment::19` — Retinoblastoma Treatment (PDQ®) - Patient Version / Treatment Option Overview > Six types of standard treatment are used:

**Rank of the source chunk in the top 5:** 1; document rank: 1

**Your judgement:** question reasonable? [ ]  chunk is a right answer? [ ]  better chunk exists? [ ]

## 22. control (retrieved) · clinical_reference · brain

**Question:** Which patient demographics have a higher risk of developing myelosuppression when treated with temozolomide?

**Source chunk:** `clinical_reference/label_temozolomide_temozolomide_capsule_28fae355::11` — Temozolomide Capsule / Warnings and Precautions

**Rank of the source chunk in the top 5:** 2; document rank: 2

**Your judgement:** question reasonable? [ ]  chunk is a right answer? [ ]  better chunk exists? [ ]

## 23. control (retrieved) · patient_facing · pancreatic

**Question:** How long do some antidepressants typically take to start working in cancer patients experiencing distress?

**Source chunk:** `patient_facing/pdq_coping_feelings_depression::17` — Depression (PDQ®) - Patient Version / Suicide risk in people with cancer > The health care team will ask if you have thoughts of suicide and help manage the cause of the thoughts.

**Rank of the source chunk in the top 5:** 2; document rank: 1

**Your judgement:** question reasonable? [ ]  chunk is a right answer? [ ]  better chunk exists? [ ]

## 24. control (retrieved) · clinical_reference · general

**Question:** What difference in limb volume reduction was observed between lymph node transplantation combined with compression-physiotherapy versus compression-physiotherapy alone?

**Source chunk:** `clinical_reference/pdq_treatment_side_effects_lymphedema_lymphedema::54` — Lymphedema (PDQ®) - Health Professional Version / Disease-Specific Interventions for Prevention or Treatment of Lymphedema > Breast Cancer: Treatment of Lymphedema

**Rank of the source chunk in the top 5:** 1; document rank: 1

**Your judgement:** question reasonable? [ ]  chunk is a right answer? [ ]  better chunk exists? [ ]

## 25. control (retrieved) · research_literature · genitourinary

**Question:** What clinicopathological features were significantly associated with high PHF2 expression in clear cell renal cell carcinoma according to Lee et al.?

**Source chunk:** `research_literature/genitourinary_radiogenomic_characterization_of_phf2_expression_in_pmc13703471::14` — Radiogenomic Characterization of PHF2 Expression in Clear Cell Renal Cell Carcinoma: Associations with CT Phenotype and Lipid-Related Imaging Features / Discussion

**Rank of the source chunk in the top 5:** 1; document rank: 1

**Your judgement:** question reasonable? [ ]  chunk is a right answer? [ ]  better chunk exists? [ ]

## 26. control (retrieved) · clinical_trials · genitourinary

**Question:** Over what duration is trastuzumab deruxtecan typically infused intravenously in the described clinical study?

**Source chunk:** `clinical_trials/genitourinary_trastuzumab_deruxtecan_ds_8201a_for_the_treatment_of_r_nct04616560::5` — Trastuzumab Deruxtecan (DS-8201a) for the Treatment of Recurrent or Refractory Osteosarcoma, Wilms Tumor, and Desmoplastic Small Round Cell Tumor (NCT04616560) / Study Summary

**Rank of the source chunk in the top 5:** 1; document rank: 1

**Your judgement:** question reasonable? [ ]  chunk is a right answer? [ ]  better chunk exists? [ ]

## 27. control (retrieved) · patient_facing · ovarian

**Question:** How does the treatment approach differ between a dysgerminoma and other types of ovarian germ cell tumors?

**Source chunk:** `patient_facing/pdq_ovarian_ovarian_germ_cell_treatment::20` — Ovarian Germ Cell Tumors Treatment (PDQ®) - Patient Version / Treatment of Stage IV Ovarian Germ Cell Tumors

**Rank of the source chunk in the top 5:** 5; document rank: 1

**Your judgement:** question reasonable? [ ]  chunk is a right answer? [ ]  better chunk exists? [ ]

## 28. control (retrieved) · wikipedia_general · breast

**Question:** Which research group published the first randomized trial evaluating an adjuvant alkylating agent for breast cancer in 1968?

**Source chunk:** `wikipedia_general/adjuvant_therapy::1` — Adjuvant therapy / History

**Rank of the source chunk in the top 5:** 1; document rank: 1

**Your judgement:** question reasonable? [ ]  chunk is a right answer? [ ]  better chunk exists? [ ]

## 29. control (retrieved) · wikipedia_general · leukemia

**Question:** What skin manifestations typically appear as pinpoint, 1 to 3 mm spots in patients with thrombocytopenia?

**Source chunk:** `wikipedia_general/thrombocytopenia::2` — Thrombocytopenia / Signs and symptoms

**Rank of the source chunk in the top 5:** 2; document rank: 1

**Your judgement:** question reasonable? [ ]  chunk is a right answer? [ ]  better chunk exists? [ ]

## 30. control (retrieved) · clinical_trials · liver

**Question:** How is the C-CAR031 biological intervention administered to patients in the clinical study?

**Source chunk:** `clinical_trials/liver_a_study_to_evaluate_c_car031_in_glypican_3_gpc3_advanc_nct06590246::4` — A Study to Evaluate C-CAR031 in Glypican-3 (GPC3)+ Advanced/Recurrent Hepatocellular Carcinoma (HCC) (NCT06590246) / Interventions

**Rank of the source chunk in the top 5:** 1; document rank: 1

**Your judgement:** question reasonable? [ ]  chunk is a right answer? [ ]  better chunk exists? [ ]

