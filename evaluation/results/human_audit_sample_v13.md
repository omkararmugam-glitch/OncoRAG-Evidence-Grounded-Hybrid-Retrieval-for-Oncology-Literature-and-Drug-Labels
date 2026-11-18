# Human audit sample: synthetic questions (v1.3)

**These questions are SYNTHETIC**: an LLM wrote each from one chunk. Please judge each: is it a question a reader could ask, and is the source chunk a right answer? The model rated nearly all of its own questions 4 or 5, so the rating separates little; this sample is the 30 with the LOWEST rating (24 of them retrieval failures, 6 retrieved). 24 of the questions overall were retrieval failures. The earlier samples are kept in `human_audit_sample.md` and `human_audit_sample_v12.md`.

## 1. retrieval failure, model confidence 5 · patient_facing · colorectal

**Question:** What are some of the key risk factors that increase a person's chances of developing anal cancer?

**Source chunk:** `patient_facing/mplus_anal_cancer::1` — Anal Cancer / Who is more likely to develop anal cancer?

**Rank of the source chunk in the top 5:** not retrieved; document rank: not retrieved

**Your judgement:** question reasonable? [ ]  chunk is a right answer? [ ]  better chunk exists? [ ]

## 2. retrieval failure, model confidence 5 · clinical_trials · lymphoma

**Question:** What is the maximum age limit for participants enrolling in the stem cell transplantation trial using mismatched related donors?

**Source chunk:** `clinical_trials/lymphoma_hematopoietic_stem_cell_transplantation_hsct_using_cd3_nct01050946::7` — Hematopoietic Stem Cell Transplantation (HSCT) Using CD34 Selected Mismatched Related Donor and One Umbilical Cord Unit (NCT01050946) / Eligibility Criteria

**Rank of the source chunk in the top 5:** not retrieved; document rank: not retrieved

**Your judgement:** question reasonable? [ ]  chunk is a right answer? [ ]  better chunk exists? [ ]

## 3. retrieval failure, model confidence 5 · patient_facing · head_and_neck

**Question:** What structures can a tumor invade in stage IVA hypopharyngeal cancer?

**Source chunk:** `patient_facing/pdq_head_and_neck_adult_hypopharyngeal_treatment::10` — Hypopharyngeal Cancer Treatment (PDQ®) - Patient Version / Stages of Hypopharyngeal Cancer > The following stages are used for hypopharyngeal cancer:

**Rank of the source chunk in the top 5:** not retrieved; document rank: not retrieved

**Your judgement:** question reasonable? [ ]  chunk is a right answer? [ ]  better chunk exists? [ ]

## 4. retrieval failure, model confidence 5 · clinical_reference · liver

**Question:** What percentage of differentiated thyroid cancer patients experienced Grade 3 adverse reactions while taking sorafenib in the DECISION study?

**Source chunk:** `clinical_reference/label_sorafenib_sorafenib_tablet_film_coated_93f9c3b2::24` — SORAFENIB TABLET, FILM COATED [DR.REDDYS LABORATORIES INC] / Adverse Reactions

**Rank of the source chunk in the top 5:** not retrieved; document rank: 1

**Your judgement:** question reasonable? [ ]  chunk is a right answer? [ ]  better chunk exists? [ ]

## 5. retrieval failure, model confidence 5 · clinical_reference · lymphoma

**Question:** What condition's risk is elevated when cyclosporine is given to psoriasis patients previously treated with methotrexate?

**Source chunk:** `clinical_reference/label_methotrexate_methotrexate_tablet_aafd97c1::18` — METHOTREXATE TABLET [AMERICAN HEALTH PACKAGING] / Warnings and Precautions

**Rank of the source chunk in the top 5:** not retrieved; document rank: 3

**Your judgement:** question reasonable? [ ]  chunk is a right answer? [ ]  better chunk exists? [ ]

## 6. retrieval failure, model confidence 5 · clinical_trials · sarcoma

**Question:** Which questionnaire is used to evaluate the quality of life for study participants who are at least 18 years old?

**Source chunk:** `clinical_trials/sarcoma_a_phase_3_randomized_double_blind_placebo_controlled_s_nct03520959::12` — A Phase 3, Randomized, Double-blind, Placebo-controlled Study For Subjects With Locally-advanced Unresectable or Metastatic Synovial Sarcoma (V943-003, IMDZ-04-1702) (NCT03520959) / Outcome Measures

**Rank of the source chunk in the top 5:** not retrieved; document rank: not retrieved

**Your judgement:** question reasonable? [ ]  chunk is a right answer? [ ]  better chunk exists? [ ]

## 7. retrieval failure, model confidence 5 · clinical_trials · pancreatic

**Question:** When is the Stereotactic Body Radiation therapy initiated relative to the immunotherapy doses in the pancreatic cancer trial?

**Source chunk:** `clinical_trials/pancreatic_gvax_pancreas_vaccine_with_cy_in_combination_with_nivo_nct03161379::3` — GVAX Pancreas Vaccine (With CY) in Combination With Nivolumab and SBRT for Patients With Borderline Resectable Pancreatic Cancer (NCT03161379) / Interventions

**Rank of the source chunk in the top 5:** not retrieved; document rank: 5

**Your judgement:** question reasonable? [ ]  chunk is a right answer? [ ]  better chunk exists? [ ]

## 8. retrieval failure, model confidence 5 · patient_facing · liver

**Question:** Which demographic groups have a higher incidence of gallbladder cancer?

**Source chunk:** `patient_facing/mplus_gallbladder_cancer::0` — Gallbladder Cancer / Overview

**Rank of the source chunk in the top 5:** not retrieved; document rank: not retrieved

**Your judgement:** question reasonable? [ ]  chunk is a right answer? [ ]  better chunk exists? [ ]

## 9. retrieval failure, model confidence 5 · clinical_reference · lung

**Question:** What severe transplant-related complication involving the liver can occur in patients receiving allogeneic HSCT after PD-1 or PD-L1 inhibitors?

**Source chunk:** `clinical_reference/label_atezolizumab_tecentriq_hybreza_atezolizumab_and_h_a617b089::32` — TECENTRIQ HYBREZA (ATEZOLIZUMAB AND HYALURONIDASE-TQJS) INJECTION [GENENTECH, INC.] / Warnings and Precautions

**Rank of the source chunk in the top 5:** not retrieved; document rank: not retrieved

**Your judgement:** question reasonable? [ ]  chunk is a right answer? [ ]  better chunk exists? [ ]

## 10. retrieval failure, model confidence 5 · clinical_reference · sarcoma

**Question:** What percentage of all cancers in patients under 20 years old are estimated to be very rare by the European consensus effort?

**Source chunk:** `clinical_reference/pdq_head_and_neck_child_laryngeal_treatment::10` — Childhood Laryngeal Tumors Treatment (PDQ®) - Health Professional Version / Special Considerations for the Treatment of Children With Cancer

**Rank of the source chunk in the top 5:** not retrieved; document rank: not retrieved

**Your judgement:** question reasonable? [ ]  chunk is a right answer? [ ]  better chunk exists? [ ]

## 11. retrieval failure, model confidence 5 · research_literature · breast

**Question:** What treatment was administered to the 41-year-old woman with an L5 metastasis?

**Source chunk:** `research_literature/breast_breast_cancer_metastases_presenting_as_musculoskelet_pmc13499983::18` — Breast Cancer Metastases Presenting as Musculoskeletal Complaints / Case presentation

**Rank of the source chunk in the top 5:** not retrieved; document rank: 5

**Your judgement:** question reasonable? [ ]  chunk is a right answer? [ ]  better chunk exists? [ ]

## 12. retrieval failure, model confidence 5 · clinical_reference · melanoma

**Question:** What severe medical conditions require withholding or avoiding Proleukin in patients with compromised organ function?

**Source chunk:** `clinical_reference/label_aldesleukin_proleukin_aldesleukin_injection_powd_f3c516ad::0` — PROLEUKIN (ALDESLEUKIN) INJECTION, POWDER, LYOPHILIZED, FOR SOLUTION [IOVANCE BIOTHERAPEUTICS, INC] / Boxed Warning

**Rank of the source chunk in the top 5:** not retrieved; document rank: 2

**Your judgement:** question reasonable? [ ]  chunk is a right answer? [ ]  better chunk exists? [ ]

## 13. retrieval failure, model confidence 5 · research_literature · genitourinary

**Question:** Which cytokine released by activated CD8+ T cells suppresses SLC3A2 and SLC7A11 in tumor cells?

**Source chunk:** `research_literature/genitourinary_spatial_architecture_shapes_programmed_cell_death_as_pmc13697304::17` — Spatial architecture shapes programmed cell death-associated immune niches and therapeutic resistance in clear cell renal cell carcinoma / Major regulated cell-death programs in ccRCC and their immune outputs

**Rank of the source chunk in the top 5:** not retrieved; document rank: 1

**Your judgement:** question reasonable? [ ]  chunk is a right answer? [ ]  better chunk exists? [ ]

## 14. retrieval failure, model confidence 5 · clinical_reference · lung

**Question:** What were the most frequently observed adverse reactions in patients treated with single-agent erlotinib?

**Source chunk:** `clinical_reference/label_erlotinib_erlotinib_hydrochloride_tablet_film_ccf1e415::21` — ERLOTINIB HYDROCHLORIDE TABLET, FILM COATED [ALEMBIC PHARMACEUTICALS INC.] / Adverse Reactions

**Rank of the source chunk in the top 5:** not retrieved; document rank: 2

**Your judgement:** question reasonable? [ ]  chunk is a right answer? [ ]  better chunk exists? [ ]

## 15. retrieval failure, model confidence 5 · patient_facing · lung

**Question:** Why are screening tests performed on individuals who show no signs of disease?

**Source chunk:** `patient_facing/pdq_prostate_prostate_screening::0` — Prostate Cancer Screening (PDQ®) - Patient Version / What Is Screening?

**Rank of the source chunk in the top 5:** not retrieved; document rank: not retrieved

**Your judgement:** question reasonable? [ ]  chunk is a right answer? [ ]  better chunk exists? [ ]

## 16. retrieval failure, model confidence 5 · patient_facing · gastric

**Question:** How has the overall death rate from childhood cancer changed in the United States since 1975?

**Source chunk:** `patient_facing/pdq_childhood_cancers_rare_childhood_cancers::0` — Rare Cancers of Childhood Treatment (PDQ®) - Patient Version / General Information About Rare Cancers of Childhood > Rare cancers of childhood are cancers not usually seen in children.

**Rank of the source chunk in the top 5:** not retrieved; document rank: not retrieved

**Your judgement:** question reasonable? [ ]  chunk is a right answer? [ ]  better chunk exists? [ ]

## 17. retrieval failure, model confidence 5 · patient_facing · lymphoma

**Question:** What does an elevated level of lactic dehydrogenase in the blood potentially indicate?

**Source chunk:** `patient_facing/pdq_lymphoma_aids_related_treatment::4` — AIDS-Related Lymphoma Treatment (PDQ®) - Patient Version / General Information About AIDS-Related Lymphoma > Tests that examine the lymph system and other parts of the body are used to diagnose AIDS-related lymphoma.

**Rank of the source chunk in the top 5:** not retrieved; document rank: not retrieved

**Your judgement:** question reasonable? [ ]  chunk is a right answer? [ ]  better chunk exists? [ ]

## 18. retrieval failure, model confidence 5 · research_literature · myeloma

**Question:** What progression-free survival hazard ratio was observed with teclistamab compared to the standard of care in the MajesTEC-9 study?

**Source chunk:** `research_literature/myeloma_t_cell_redirecting_antibodies_for_the_treatment_of_m_pmc13600357::22` — T-Cell Redirecting Antibodies for the Treatment of Multiple Myeloma: Off-the-Shelf T-Cell Immunity / EARLIER LINES OF THERAPY

**Rank of the source chunk in the top 5:** not retrieved; document rank: 3

**Your judgement:** question reasonable? [ ]  chunk is a right answer? [ ]  better chunk exists? [ ]

## 19. retrieval failure, model confidence 5 · clinical_reference · brain

**Question:** What color cap do the 100 mg temozolomide capsules have?

**Source chunk:** `clinical_reference/label_temozolomide_temozolomide_capsule_bf47f075::8` — TEMOZOLOMIDE CAPSULE [OPKO PHARMACEUTICALS, LLC] / Dosage Forms and Strengths

**Rank of the source chunk in the top 5:** not retrieved; document rank: 4

**Your judgement:** question reasonable? [ ]  chunk is a right answer? [ ]  better chunk exists? [ ]

## 20. retrieval failure, model confidence 5 · clinical_trials · genitourinary

**Question:** What is the planned daily dose range for participants in the dose-escalation part of the ACC-1898 study?

**Source chunk:** `clinical_trials/genitourinary_study_of_acc_1898_in_adult_participants_with_advanced_nct07252661::4` — Study of ACC-1898 in Adult Participants With Advanced Solid Tumors (NCT07252661) / Study Summary

**Rank of the source chunk in the top 5:** not retrieved; document rank: 1

**Your judgement:** question reasonable? [ ]  chunk is a right answer? [ ]  better chunk exists? [ ]

## 21. retrieval failure, model confidence 5 · clinical_trials · myeloma

**Question:** What is the required minimum bone marrow plasmacytosis percentage for multiple myeloma patients entering the peripheral stem cell trial?

**Source chunk:** `clinical_trials/myeloma_peripheral_stem_cell_transplantation_plus_combination_nct00003399::6` — Peripheral Stem Cell Transplantation Plus Combination Chemotherapy in Treating Patients With Multiple Myeloma (NCT00003399) / Eligibility Criteria

**Rank of the source chunk in the top 5:** not retrieved; document rank: not retrieved

**Your judgement:** question reasonable? [ ]  chunk is a right answer? [ ]  better chunk exists? [ ]

## 22. retrieval failure, model confidence 5 · clinical_reference · pancreatic

**Question:** What organization has outlined specific guidelines for pediatric cancer centers and their treatment roles?

**Source chunk:** `clinical_reference/pdq_pancreatic_child_pancreatic_treatment::2` — Childhood Pancreatic Cancer Treatment (PDQ®) - Health Professional Version / Special Considerations for the Treatment of Children With Cancer

**Rank of the source chunk in the top 5:** not retrieved; document rank: not retrieved

**Your judgement:** question reasonable? [ ]  chunk is a right answer? [ ]  better chunk exists? [ ]

## 23. retrieval failure, model confidence 5 · patient_facing · ovarian

**Question:** What inherited genetic mutations are associated with an increased likelihood of developing ovarian cancer?

**Source chunk:** `patient_facing/mplus_ovarian_cancer::3` — Ovarian Cancer / Who is more likely to develop ovarian cancer?

**Rank of the source chunk in the top 5:** not retrieved; document rank: 4

**Your judgement:** question reasonable? [ ]  chunk is a right answer? [ ]  better chunk exists? [ ]

## 24. retrieval failure, model confidence 5 · clinical_trials · breast

**Question:** What is the dosage and administration schedule for Goserelin when used as part of the endocrine therapy group?

**Source chunk:** `clinical_trials/breast_premenopausal_patient_with_hormone_responsive_her2_neg_nct01622361::3` — Premenopausal Patient With Hormone Responsive, HER2 Negative, Lymph Node Positive Breast Cancer (NCT01622361) / Interventions

**Rank of the source chunk in the top 5:** not retrieved; document rank: not retrieved

**Your judgement:** question reasonable? [ ]  chunk is a right answer? [ ]  better chunk exists? [ ]

## 25. retrieved, model confidence 4 · research_literature · brain

**Question:** How do platelets potentially influence glioblastoma progression according to the discussion findings?

**Source chunk:** `research_literature/brain_deepening_the_understanding_of_platelet_derived_rna_pmc13627264::19` — Deepening the Understanding of Platelet-Derived RNA as Biomarker for Glioblastoma Through GSEA, TDEA, and Elastic Net Regularization Analysis / Discussion

**Rank of the source chunk in the top 5:** 5; document rank: 1

**Your judgement:** question reasonable? [ ]  chunk is a right answer? [ ]  better chunk exists? [ ]

## 26. retrieved, model confidence 5 · wikipedia_general · sarcoma

**Question:** How many years after therapeutic radiation exposure do bone sarcomas typically develop?

**Source chunk:** `wikipedia_general/sarcoma::6` — Sarcoma / Cause > Causes and risk factors

**Rank of the source chunk in the top 5:** 1; document rank: 1

**Your judgement:** question reasonable? [ ]  chunk is a right answer? [ ]  better chunk exists? [ ]

## 27. retrieved, model confidence 5 · clinical_trials · gastric

**Question:** What prior treatments exclude a patient from the paclitaxel, pembrolizumab, and olaparib gastric adenocarcinoma trial?

**Source chunk:** `clinical_trials/gastric_paclitaxel_pembrolizumab_and_olaparib_in_previously_tr_nct04209686::7` — Paclitaxel, Pembrolizumab and Olaparib in Previously Treated Advanced Gastric Adenocarcinoma (NCT04209686) / Eligibility Criteria

**Rank of the source chunk in the top 5:** 1; document rank: 1

**Your judgement:** question reasonable? [ ]  chunk is a right answer? [ ]  better chunk exists? [ ]

## 28. retrieved, model confidence 5 · clinical_reference · breast

**Question:** What postmarketing cardiac adverse events have been reported with lapatinib use?

**Source chunk:** `clinical_reference/label_lapatinib_lapatinib_tablet_50d0dd0c::19` — LAPATINIB TABLET [LUPIN PHARMACEUTICALS, INC. ] / Adverse Reactions

**Rank of the source chunk in the top 5:** 1; document rank: 1

**Your judgement:** question reasonable? [ ]  chunk is a right answer? [ ]  better chunk exists? [ ]

## 29. retrieved, model confidence 5 · clinical_reference · lymphoma

**Question:** What proportion of endemic Burkitt lymphoma cases in Africa are linked to Epstein-Barr virus?

**Source chunk:** `clinical_reference/pdq_lymphoma_child_nhl_treatment::2` — Childhood Non-Hodgkin Lymphoma Treatment (PDQ®) - Health Professional Version / General Information About Childhood Non-Hodgkin Lymphoma (NHL) > Risk Factors

**Rank of the source chunk in the top 5:** 2; document rank: 1

**Your judgement:** question reasonable? [ ]  chunk is a right answer? [ ]  better chunk exists? [ ]

## 30. retrieved, model confidence 5 · clinical_trials · lung

**Question:** What is the maximum allowed prior line of therapy for NSCLC patients entering the SNS-595 trial?

**Source chunk:** `clinical_trials/lung_safety_and_efficacy_clinical_study_of_sns_595_for_seco_nct00252382::4` — Safety and Efficacy Clinical Study of SNS-595 for Second-Line Therapy in Patients With Advanced NSCLC (NCT00252382) / Eligibility Criteria

**Rank of the source chunk in the top 5:** 3; document rank: 1

**Your judgement:** question reasonable? [ ]  chunk is a right answer? [ ]  better chunk exists? [ ]

