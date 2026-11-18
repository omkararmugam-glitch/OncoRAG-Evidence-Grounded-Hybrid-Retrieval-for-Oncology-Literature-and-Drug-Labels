# Corpus lint report

4,172 indexed documents, 85,328 chunks (archived documents are not indexed and are not linted). Counts are hits; the rate is documents with at least one hit over documents in that tier or source.

## Defect class by tier (documents affected / documents, hits)

| Class | clinical_reference | clinical_trials | patient_facing | research_literature | wikipedia_general | Total hits |
|---|---:|---:|---:|---:|---:|---:|
| boilerplate | 128/920 (13.9%), 141 | 0/1400 (0.0%), 0 | 183/197 (92.9%), 300 | 83/1401 (5.9%), 83 | 2/254 (0.8%), 3 | 527 |
| encoding | 2/920 (0.2%), 20 | 135/1400 (9.6%), 509 | 0/197 (0.0%), 0 | 4/1401 (0.3%), 8 | 1/254 (0.4%), 2 | 539 |
| unit_spacing | 133/920 (14.5%), 1,387 | 11/1400 (0.8%), 15 | 0/197 (0.0%), 0 | 5/1401 (0.4%), 5 | 0/254 (0.0%), 0 | 1,407 |
| dashes | 159/920 (17.3%), 175 | 0/1400 (0.0%), 0 | 7/197 (3.6%), 7 | 284/1401 (20.3%), 296 | 23/254 (9.1%), 23 | 501 |
| word_damage | 303/920 (32.9%), 717 | 6/1400 (0.4%), 7 | 0/197 (0.0%), 0 | 34/1401 (2.4%), 52 | 0/254 (0.0%), 0 | 776 |
| duplicates | 779/920 (84.7%), 5,966 | 504/1400 (36.0%), 1,187 | 91/197 (46.2%), 395 | 113/1401 (8.1%), 159 | 6/254 (2.4%), 8 | 7,715 |
| structure | 634/920 (68.9%), 1,355 | 489/1400 (34.9%), 783 | 57/197 (28.9%), 81 | 208/1401 (14.8%), 289 | 42/254 (16.5%), 46 | 2,554 |
| metadata | 8/920 (0.9%), 8 | 0/1400 (0.0%), 0 | 30/197 (15.2%), 30 | 0/1401 (0.0%), 0 | 7/254 (2.8%), 7 | 45 |
| truncation | 779/920 (84.7%), 3,588 | 651/1400 (46.5%), 1,136 | 73/197 (37.1%), 141 | 1126/1401 (80.4%), 2,544 | 54/254 (21.3%), 62 | 7,471 |
| overlap | 912/920 (99.1%), 17,720 | 1122/1400 (80.1%), 4,256 | 128/197 (65.0%), 1,381 | 1376/1401 (98.2%), 11,530 | 189/254 (74.4%), 384 | 35,271 |
| preservation | 2/920 (0.2%), 2 | 0/1400 (0.0%), 0 | 0/197 (0.0%), 0 | 1/1401 (0.1%), 1 | 5/254 (2.0%), 5 | 8 |

## Defect class by source (documents affected / documents)

| Class | clinicaltrials | dailymed | europepmc | medlineplus | pdq_catalog | unknown | wikipedia |
|---|---:|---:|---:|---:|---:|---:|---:|
| boilerplate | 0/1400 (0.0%) | 0/719 (0.0%) | 83/1401 (5.9%) | 57/65 (87.7%) | 239/317 (75.4%) | 15/23 (65.2%) | 2/247 (0.8%) |
| encoding | 135/1400 (9.6%) | 1/719 (0.1%) | 4/1401 (0.3%) | 0/65 (0.0%) | 1/317 (0.3%) | 0/23 (0.0%) | 1/247 (0.4%) |
| unit_spacing | 11/1400 (0.8%) | 127/719 (17.7%) | 5/1401 (0.4%) | 0/65 (0.0%) | 5/317 (1.6%) | 1/23 (4.3%) | 0/247 (0.0%) |
| dashes | 0/1400 (0.0%) | 116/719 (16.1%) | 284/1401 (20.3%) | 0/65 (0.0%) | 42/317 (13.2%) | 8/23 (34.8%) | 23/247 (9.3%) |
| word_damage | 6/1400 (0.4%) | 301/719 (41.9%) | 34/1401 (2.4%) | 0/65 (0.0%) | 2/317 (0.6%) | 0/23 (0.0%) | 0/247 (0.0%) |
| duplicates | 504/1400 (36.0%) | 639/719 (88.9%) | 113/1401 (8.1%) | 3/65 (4.6%) | 212/317 (66.9%) | 16/23 (69.6%) | 6/247 (2.4%) |
| structure | 489/1400 (34.9%) | 476/719 (66.2%) | 208/1401 (14.8%) | 4/65 (6.2%) | 202/317 (63.7%) | 10/23 (43.5%) | 41/247 (16.6%) |
| metadata | 0/1400 (0.0%) | 0/719 (0.0%) | 0/1401 (0.0%) | 0/65 (0.0%) | 22/317 (6.9%) | 23/23 (100.0%) | 0/247 (0.0%) |
| truncation | 651/1400 (46.5%) | 703/719 (97.8%) | 1126/1401 (80.4%) | 59/65 (90.8%) | 83/317 (26.2%) | 9/23 (39.1%) | 52/247 (21.1%) |
| overlap | 1122/1400 (80.1%) | 713/719 (99.2%) | 1376/1401 (98.2%) | 4/65 (6.2%) | 307/317 (96.8%) | 22/23 (95.7%) | 183/247 (74.1%) |
| preservation | 0/1400 (0.0%) | 1/719 (0.1%) | 1/1401 (0.1%) | 0/65 (0.0%) | 1/317 (0.3%) | 0/23 (0.0%) | 5/247 (2.0%) |

## boilerplate

link/footer/navigation text and repeated no-claim lines

Hits 527 in 396 documents. By kind: `go_to_version` 233, `learn_more` 115, `pdq_contact_us` 85, `nci_banner` 57, `other_pdq_summaries` 34, `source_line` 3


Examples (cleaned text beside the raw source):

1. `go_to_version` · `patient_facing/pdq_head_and_neck_oral_prevention`
   - cleaned: ## What is prevention?⏎⏎Go to Health Professional Version⏎⏎Cancer prevention is action taken to lower the chance of ge…
   - raw:  What is prevention? Go to Health Professional Version Cancer prevention is action taken to lower the chance of getting cancer. By preventin
2. `pdq_contact_us` · `research_literature/colorectal_multiparametric_mri_radiomics_for_preoperative_predi_pmc13713355`
   - cleaned: …thors wherever possible. If you identify any issues, please contact us.⏎⏎## Publisher’s note⏎⏎All claims expressed in this article…
   - raw:  by the authors wherever possible. If you identify any issues, please contact us. Publisher’s note All claims expressed in this article are solely those of the authors and do not necessa
3. `other_pdq_summaries` · `clinical_reference/pdq_cervical_cervical_prevention`
   - cleaned: …rest of the summary describes the evidence in more detail.⏎⏎Other PDQ summaries on Cervical Cancer Screening and Cervical Cancer Treatment are…
   - raw: opic. The rest of the summary describes the evidence in more detail. Other PDQ summaries on Cervical Cancer Screening and Cervical Cancer Treatment are also available. Who Is at Risk? 
4. `learn_more` · `patient_facing/pdq_ovarian_child_ovarian_treatment`
   - cleaned: …ther members of your family should receive genetic testing.⏎⏎Learn more about Genetic Testing for Inherited Cancer Risk.⏎⏎## Symptoms of childhood ovarian cancer⏎⏎Children may not …
   - raw: whether other members of your family should receive genetic testing. Learn more about Genetic Testing for Inherited Cancer Risk . Symptoms of childhood ovarian cancer 
5. `nci_banner` · `patient_facing/mplus_chronic_lymphocytic_leukemia`
   - cleaned: …ome back after remission, and you may need more treatment.⏎⏎NIH: National Cancer Institute⏎
   - raw: may come back after remission, and you may need more treatment.</p><p>NIH: National Cancer Institute</p> Leukemia, Lymphoid Cancers Blood, Heart and Circulation Immune System 
6. `source_line` · `wikipedia_general/cardiotoxicity`
   - cleaned: …ces vary and are not all identical.⏎⏎### Chemotherapy drugs⏎⏎Source:⏎- Anthracyclines, such as doxorubicin⏎- Alkylating agents, s…
   - raw: bstances vary and are not all identical. === Chemotherapy drugs === Source: {{Cite journal |last1=Jain |first1=Diwakar |last2=Aronow |first2=Wilbert |date=2019-01-01 |title=Cardiotoxic
7. `go_to_version` · `clinical_reference/pdq_leukemia_cll_treatment`
   - cleaned: ## General Information About Chronic Lymphocytic Leukemia⏎⏎Go to Patient Version⏎⏎### Incidence and Mortality⏎⏎Estimated new cases and deaths…
   - raw:  Prognostic Factors Follow-Up After Treatment Go to Patient Version Incidence and Mortality Estimated new cases and deaths from chronic lymphocytic leukemia (C
8. `pdq_contact_us` · `research_literature/gastric_effect_of_structured_nursing_care_on_treatment_toler_pmc13643691`
   - cleaned: …thors wherever possible. If you identify any issues, please contact us.⏎⏎## Publisher’s note⏎⏎All claims expressed in this article…
   - raw:  by the authors wherever possible. If you identify any issues, please contact us. Publisher’s note All claims expressed in this article are solely those of the authors and do not necessa
9. `other_pdq_summaries` · `clinical_reference/pdq_head_and_neck_oral_screening`
   - cleaned: …rest of the summary describes the evidence in more detail.⏎⏎Other PDQ summaries on Oral Cavity, Oropharyngeal, Hypopharyngeal, and Laryngeal C…
   - raw: opic. The rest of the summary describes the evidence in more detail. Other PDQ summaries on Oral Cavity, Oropharyngeal, Hypopharyngeal, and Laryngeal Cancers Prevention and Lip and Oral Cavity Cance
10. `learn_more` · `patient_facing/pdq_lung_non_small_cell_lung_treatment`
   - cleaned: …s in the airways, cryosurgery is done through an endoscope.⏎⏎Learn more about Cryosurgery to Treat Cancer.⏎⏎**Electrocautery.**⏎⏎Electrocautery is a treatment that us…
   - raw:  in the airways, cryosurgery is done through an endoscope. Learn more about Cryosurgery to Treat Cancer . Electrocautery Electrocautery is a treatment that uses 

## encoding

mojibake, U+FFFD, lost-symbol question marks, entities, ligatures, control characters

Hits 539 in 142 documents. By kind: `ascii_comparator` 495, `html_entity` 20, `replacement_char` 16, `ligature` 7, `mojibake` 1


Examples (cleaned text beside the raw source):

1. `replacement_char` · `clinical_reference/label_futibatinib_lytgobi_futibatinib_tablet_lytgobi_k_0b1332a1`
   - cleaned: …bilirubin ≤ ULN and AST > ULN or total bilirubin >1 to 1.5���� ULN and any AST or Child-Pugh A) or moderate to severe hep…
   - raw: (no word to anchor on)
2. `ligature` · `clinical_trials/liver_haic_combined_with_sintilimab_plus_bevacizumab_biosimi_nct06860490`
   - cleaned: …on day 1; leucovorin, 400 mg/m2 from hour 2-3 on day 1; and ﬂuorouracil, 400 mg/m2 bolus at hour 3 on day 1 and 2,400 mg/…
   - raw:  hour 0-2 on day 1; leucovorin, 400 mg/m2 from hour 2-3 on day 1; and ﬂuorouracil, 400 mg/m2 bolus at hour 3 on day 1 and 2,400 mg/m2 over 24 hours) via infusion via the hepatic art
3. `ascii_comparator` · `clinical_trials/leukemia_vaccination_by_leukemic_apoptotic_corpse_autologous_pu_nct01146262`
   - cleaned: …row and/or peripheral blasts >50% before chemotherapyBlasts >=2.4 10*8 (collected prior to chemotherapy) available No cont…
   - raw: (no word to anchor on)
4. `html_entity` · `clinical_trials/breast_vabb_after_neoadjuvant_therapy_to_avoid_surgery_pcr_to_nct06281210`
   - cleaned: …ACT) in breast cancer is considered the \&#34;gold standard\&#34; for the treatment of locally advanced and inoperable malign…
   - raw: NCT06281210 IEO 2034 European Institute of Oncology OTHER Vabb After Neoadjuvant Therapy to Avoid Surgery-pCR to Avoid Breast Surg
5. `mojibake` · `clinical_trials/prostate_shorter_duration_radiotherapy_to_treat_prostate_cancer_nct01868386`
   - cleaned: …actionation schedule (Dose Schedule) with acceptable grade ¡Ã 3 GU/GI toxicity rate for salvage HypoFx RT to maintain a co…
   - raw: st dose-fractionation schedule (Dose Schedule) with acceptable grade ¡Ã 3 GU/GI toxicity rate for salvage HypoFx RT to maintain a constant, high BED for prostate cancer response whi
6. `replacement_char` · `clinical_reference/label_futibatinib_lytgobi_futibatinib_tablet_lytgobi_k_0b1332a1`
   - cleaned: … bilirubin ≤ ULN and AST > ULN or total bilirubin >1 to 1.5���� ULN and any AST or Child-Pugh A) or moderate to severe he…
   - raw: (no word to anchor on)
7. `ligature` · `clinical_reference/pdq_treatment_side_effects_mouth_throat_oral_complications`
   - cleaned: …o occur when the salivary ﬂow rate is less than the rate of ﬂuid absorption across the oral mucosa plus the rate of ﬂuid …
   - raw:  gland hypofunction. Xerostomia is likely to occur when the salivary ﬂow rate is less than the rate of ﬂuid absorption across the oral mucosa plus the rate of ﬂuid evaporation from
8. `ascii_comparator` · `clinical_trials/gastric_sorafenib_docetaxel_and_cisplatin_in_treating_patients_nct00253370`
   - cleaned: …ithin 2 weeks of registration:⏎- Absolute Granulocyte Count >= 1,500/mm^3⏎- Platelet Count >= 100,000/mm^3⏎- White Blood C…
   - raw: (no word to anchor on)
9. `html_entity` · `clinical_trials/melanoma_liquid_biomarker_study_in_melanoma_and_non_melanoma_sk_nct06608511`
   - cleaned: …ll, prisoners, cognitively impaired persons, children (age \&amp;lt;18), and UW employees that report to the investigator(s) …
   - raw: s (NCATS) NIH The goal of this observational study is to study blood samples and compare them to other biospecimens and clinical outcomes in participants who have melanoma or non-mela
10. `replacement_char` · `clinical_reference/label_futibatinib_lytgobi_futibatinib_tablet_lytgobi_k_0b1332a1`
   - cleaned: …⏎In subjects with cirrhosis and total bilirubin >1 to 1.5���� ULN, mean unbound futibatinib AUC and Cmax increased by 1.7…
   - raw: (no word to anchor on)

## unit_spacing

lost superscripts, split units, number-unit separation, chunk-boundary splits

Hits 1,407 in 149 documents. By kind: `lost_superscript_m2` 1,049, `lost_superscript_m2_glued` 263, `boundary_number_unit_split` 57, `lost_exponent_10` 38


Examples (cleaned text beside the raw source):

1. `lost_superscript_m2` · `clinical_reference/label_azacitidine_azacitidine_azacitidine_injection_po_3bc4f406`
   - cleaned: …white. Most patients received daily azacitidine doses of 75 mg/m 2. Most Commonly Occurring Adverse Reactions (Subcutaneous or…
   - raw: rdless of baseline hematology values, is azacitidine for injection 75 mg/m 2 daily for 7 days to be administered by subcutaneous injection or intravenous infusion. See full prescribing i
2. `lost_superscript_m2_glued` · `clinical_reference/label_dexrazoxane_dexrazoxane_dexrazoxane_for_injectio_c1d98fbe`
   - cleaned: …ty in rats at doses of ≥2 mg/kg (1/40 the human dose on a mg/m 2basis) and embryotoxicity and teratogenicity at 8 mg/kg (app…
   - raw: east cancer who have received a cumulative doxorubicin dose of 300 mg/m 2 and who will continue to receive doxorubicin therapy to maintain tumor control. Do not use with the initiatio
3. `lost_exponent_10` · `clinical_reference/label_pacritinib_vonjo_pacritinib_capsule_4b5ab444`
   - cleaned: … moderate to severe thrombocytopenia (platelet count <100 x 10 9/L). VONJO dosing was reduced due to worsening thrombocytopeni…
   - raw:  thrombocythemia) myelofibrosis (MF) with a platelet count below 50 × 10 9 /L. This indication is approved under accelerated approval based on spleen volume reduction 
4. `boundary_number_unit_split` · `clinical_reference/label_raloxifene_raloxifene_hydrochloride_raloxifene_f5c25553` · chunk `clinical_reference/label_raloxifene_raloxifene_hydrochloride_raloxifene_f5c25553::24`
   - cleaned: on and lactation with doses of 0.1 to 10 ‖ mg/kg (0.02 to 1.6 times the h
   - raw: e based on surface area, mg/m 2 ). Treatment of rats during gestation and lactation with doses of 0.1 to 10 mg/kg (0.02 to 1.6 times the human dose based on surface area, mg/m 2 ) produced effect
5. `lost_superscript_m2` · `clinical_reference/label_docetaxel_beizray_docetaxel_injection_solution_3538b979`
   - cleaned: …tant prostate cancer, the recommended dose of BEIZRAY is 75 mg/m 2every 3 weeks as a 1 hour intravenous infusion. Recommend co…
   - raw: d chemotherapy who receive BEIZRAY as a single agent at a dose of 100 mg/m 2 [ see Warnings and Precautions ( 5.1 ) 
6. `lost_superscript_m2_glued` · `clinical_reference/label_tivozanib_fotivda_tivozanib_capsule_de77155c`
   - cleaned: …at doses below the maximum recommended clinical dose on a mg/m 2basis. Advise pregnant woman of the potential risk to a fetu…
   - raw: al death at doses below the maximum recommended clinical dose on a mg/m 2 basis. Advise pregnant woman of the potential risk to the fetus. Advise females 
7. `lost_exponent_10` · `clinical_reference/label_efbemalenograstim_ryzneuta_efbemalenograstim_alfa_vuxw_290ed754`
   - cleaned: …ith 320 μg/kg compared to 240 μg/kg in both cycle 1 (0.75 x 10 9/L and 0.29 x 10 9/L, respectively), and cycle 3 (1.19 x 10 9/…
   - raw:  White blood cell (WBC) counts of 100 × 10 9 /L or greater have been observed in patients receiving rhG-CSF products. Monitor complete blood count (CBC) duri
8. `boundary_number_unit_split` · `research_literature/breast_multiple_myeloma_complicating_breast_cancer_during_t_pmc13510723` · chunk `research_literature/breast_multiple_myeloma_complicating_breast_cancer_during_t_pmc13510723::6`
   - cleaned: d injection with an initial dose of 1200 ‖ mg and maintenance dose of 600
   - raw:  therapy was given via subcutaneous pertuzumab and trastuzumab combined injection with an initial dose of 1200 mg and maintenance dose of 600 mg on day 1 every 21 days. The minimum platelet count dro
9. `lost_superscript_m2` · `clinical_reference/label_allopurinol_allopurinol_tablet_5d330416`
   - cleaned: …g/kg/day, respectively (about 2.4 times the human dose on a mg/m 2 basis). However, there is a published report in pregnant mi…
   - raw:  orally daily. - Pediatric patients: 100 mg/m 2 orally every 8 hours to 12 hours (10 mg/kg/day, maximum 800 mg/day) - See c
10. `lost_superscript_m2_glued` · `clinical_reference/label_decitabine_decitabine_injection_powder_5975fa81`
   - cleaned: …a single-arm MDS study (N=99), decitabine was dosed at 20 mg/m 2intravenously, infused over one hour daily, for 5 consecutiv…
   - raw: e Day Regimen: Administer decitabine for injection at a dose of 15 mg/m 2 by continuous intravenous infusion over 3 hours repeated every 8 hours for 3 days. Repeat cycle every 6 week

## dashes

dash/hyphen/space variants; documents mixing range dashes

Hits 501 in 473 documents. By kind: `mixed_range_dashes` 324, `rare_non-breaking_hyphen` 106, `rare_narrow_no-break_space` 44, `rare_figure_dash` 20, `rare_hyphen_U+2010` 7

- character_counts: `{"en dash": 17612, "minus sign": 2065, "thin space": 10181, "em dash": 2655, "figure dash": 90, "non-breaking hyphen": 715, "hyphen U+2010": 16, "narrow no-break space": 1361}`
- per_source: `{"unknown": {"en dash": 291, "minus sign": 25, "thin space": 7, "em dash": 8, "figure dash": 5, "narrow no-break space": 2}, "dailymed": {"em dash": 200, "en dash": 1135, "minus sign": 16, "non-breaking hyphen": 427, "hyphen U+2010": 12}, "pdq_catalog": {"en dash": 3675, "em dash": 253, "minus sign": 108, "thin space": 74, "figure dash": 57, "narrow no-break space": 11}, "europepmc": {"en dash": 12084, "minus sign": 1903, "em dash": 2091, "thin space": 10095, "narrow no-break space": 1348, "non-breaking hyphen": 284, "figure dash": 28}, "wikipedia": {"en dash": 427, "em dash": 103, "minus sign": 13, "thin space": 5, "hyphen U+2010": 4, "non-breaking hyphen": 4}}`

Examples (cleaned text beside the raw source):

1. `mixed_range_dashes` · `research_literature/lymphoma_oral_versus_intravenous_melphalan_for_autologous_ste_pmc13724488`
   - cleaned: …t (11 vs 14 days, p = 0.021). The PO group had higher grade 3–4 anemia (37.74% vs 18.87%, p = 0.031) but lower febrile neut…
   - raw: graftment (11 vs 14 days, p = 0.021). The PO group had higher grade 3–4 anemia (37.74% vs 18.87%, p = 0.031) but lower febrile neutropenia (35.85% vs 56.60%, p = 0.032) and muco
2. `rare_figure_dash` · `clinical_reference/pdq_pancreatic_pancreatic_treatment`
   - cleaned: …rm and 3.8 months in the placebo arm (HR, 0.53; 95% CI, 0.35‒0.82; P = .004)⏎  - Median OS was 18.9 months in the olapari…
   - raw: (no word to anchor on)
3. `rare_non-breaking_hyphen` · `clinical_reference/label_ifosfamide_ifosfamide_injection_powder_91e433a9`
   - cleaned: …atal infections including sepsis or septic shock. Ifosfamide‑induced myelosuppression includes leukopenia, neutropenia, t…
   - raw: (no word to anchor on)
4. `rare_hyphen_U+2010` · `clinical_reference/label_cemiplimab_libtayo_cemiplimab_rwlc_injection_4347ae1f`
   - cleaned: …all Cell Lung Cancer.** LIBTAYO in combination with platinum‐based chemotherapy is indicated for the first‐line treatment…
   - raw: (no word to anchor on)
5. `rare_narrow_no-break_space` · `research_literature/colorectal_the_healthy_eating_index_2020_and_colorectal_cancer_pmc13293790`
   - cleaned: …h this comparison did not reach statistical significance (HR = 0.86; 95% CI: 0.73–1.02). A significant decreasing trend i…
   - raw: (no word to anchor on)
6. `mixed_range_dashes` · `research_literature/head_and_neck_integrating_mirna_profiling_and_machine_learning_for_pmc13591501`
   - cleaned: …mall non-coding RNA molecules, typically composed of about 20–22 nucleotides, and play a key role in disease diagnosis, par…
   - raw: ATS (Z39.96) Journal Archiving and Interchange DTD with MathML3 v1.4 20241031//EN" "JATS-archivearticle1-4-mathml3.dtd"> pmc Front Oncol Front Oncol 1755 frontonco 1015688
7. `rare_figure_dash` · `clinical_reference/pdq_head_and_neck_adult_hypopharyngeal_treatment`
   - cleaned: … | Moderately advanced and very advanced local disease. |⏎| ‒T4a | Moderately advanced local disease. Tumor invades thyro…
   - raw: (no word to anchor on)
8. `rare_non-breaking_hyphen` · `clinical_reference/label_cyclophosphamide_cyclophosphamide_capsule_d8057d1a`
   - cleaned: … in black ink on the cap and body, containing a white to off‑white powder.⏎50 mg capsule for oral administration contains…
   - raw: (no word to anchor on)
9. `rare_hyphen_U+2010` · `clinical_reference/label_retifanlimab_zynyz_retifanlimab_dlwr_injection_109648d0`
   - cleaned: …imultaneously.⏎Early identification and management of immune‐mediated adverse reactions are essential to ensure safe use …
   - raw: (no word to anchor on)
10. `rare_narrow_no-break_space` · `patient_facing/pdq_head_and_neck_child_nasopharyngeal_treatment`
   - cleaned: …r.⏎⏎## Stages of childhood nasopharyngeal cancer⏎⏎The cancer stage describes the extent of cancer in the body, such as th…
   - raw: (no word to anchor on)

## word_damage

line-break hyphenation, fused or split words

Hits 776 in 343 documents. By kind: `dangling_cross_reference` 678, `digit_letter_glue` 63, `fused_camel` 34, `letter_split` 1


Examples (cleaned text beside the raw source):

1. `dangling_cross_reference` · `clinical_reference/label_letrozole_letrozole_tablet_3baa3912`
   - cleaned: …aily maximum recommended human dose (MRHD) on a mg/m2 basis (see).⏎The background risk of major birth defects and miscarriage…
   - raw: e information needed to use LETROZOLE TABLETS safely and effectively. See full prescribing information for LETROZOLE TABLETS. LETROZOLE tablets, for oral use Initial U.S. Ap
2. `digit_letter_glue` · `clinical_reference/label_levoleucovorin_levoleucovorin_calcium_levoleucovori_124bc214`
   - cleaned: …nously, both daily for 5 days, or to fluorouracil 370 mg/m 2intravenously and d,l-leucovorin 200 mg/m 2intravenously, both daily for …
   - raw: er levoleucovorin injection 7.5 mg (approximately 5 mg/m 2 ) intravenously every 6 hours until methotrexate level is less than 5 x 10 -8 M (0.05 micromolar). ( 2.4 ) 
3. `fused_camel` · `research_literature/liver_circugp2_inhibits_tumor_progression_via_pi3k_akt_mto_pmc13672610`
   - cleaned: …were identified by intersecting the predicted RBPs from the starBase, CircNet, and catRAPID databases. The RPISeq online tool wa…
   - raw: aset via the dbDEMC database ( https://www.biosino.org/dbDEMC/ ). The starBase ( https://rnasysu.com/encori/ ) database was used to predict target miRNAs. The target genes of miR-137-3p we
4. `letter_split` · `clinical_reference/label_everolimus_zortress_everolimus_tablet_e082a024`
   - cleaned: …s⏎Serious Infections⏎Kidney Graft Thrombosis [ see Warnings an d Precautions]⏎Hepatic Artery Thrombosis [ see Warnings and P…
   - raw: ghts do not include all the information needed to use ZORTRESS safely and effectively. See full prescribing information for ZORTRESS. ZORTRESS ® (everolimus) tablets, for 
5. `dangling_cross_reference` · `clinical_reference/label_bleomycin_bleomycin_bleomycin_sulfate_injectio_b5806c40`
   - cleaned: …ntgenograms of the chest should be taken every 1 to 2 weeks (see). If pulmonary changes are noted, treatment should be discon…
   - raw: proposed for patients with creatinine clearance values of <50 mL/min (see PRECAUTIONS 
6. `digit_letter_glue` · `clinical_reference/label_levoleucovorin_levoleucovorin_calcium_levoleucovori_124bc214`
   - cleaned: …covorin. Patients were randomized to fluorouracil 370 mg/m 2intravenously and levoleucovorin 100 mg/m 2intravenously, both daily for …
   - raw: er levoleucovorin injection 7.5 mg (approximately 5 mg/m 2 ) intravenously every 6 hours until methotrexate level is less than 5 x 10 -8 M (0.05 micromolar). ( 2.4 ) 
7. `fused_camel` · `research_literature/prostate_box_c_d_snord116_17_promotes_prostate_cancer_progres_pmc13677326`
   - cleaned: …ing its 3′ UTR.** We predicted miR-206 target genes via the starBase Database: the TargetScanHuman Database: and the miRDB Datab…
   - raw: it may play other roles. We conducted bioinformatics analysis via the starBase Database: https://rnasysu.com/encori/ , and the results indicated that SNORD116-17 has a latent binding site
8. `dangling_cross_reference` · `clinical_reference/label_relugolix_orgovyx_relugolix_tablet_film_coated_077a92f6`
   - cleaned: …posure at the recommended dose of 120 mg daily based on AUC (see). Advise patients of the potential risk to the fetus.⏎⏎Data⏎…
   - raw: ude all the information needed to use ORGOVYX safely and effectively. See full prescribing information for ORGOVYX. ORGOVYX (relugolix) tablets, for oral use Initial U.S. App
9. `digit_letter_glue` · `clinical_reference/label_capecitabine_capecitabine_capecitabine_tablet_fil_0b59e98c`
   - cleaned: … or gastroesophageal junction adenocarcinoma is 1,000 mg/m 2orally twice daily for the first 14 days of each 21-day cycle unti…
   - raw:  • Single agent: 1,250 mg/m2 twice daily orally for the first 14 days of each 21-day cycle for a maximum of 8 cycles. ( 2.1 ) In combination with Oxal
10. `fused_camel` · `research_literature/myeloma_extracellular_vesicles_as_master_regulators_of_immun_pmc13409829`
   - cleaned: …oad spectrum of manifestations related to the CRAB features—hyperCalcaemia, Renal impairment, Anaemia, and Bone lesions—which directly…
   - raw:  with a broad spectrum of manifestations related to the CRAB features—hyperCalcaemia, Renal impairment, Anaemia, and Bone lesions—which directly result from plasma cell infiltration. Diagnosis i

## duplicates

repeated sentences/paragraphs inside a document; near-duplicate chunks across documents

Hits 7,715 in 1,493 documents. By kind: `repeated_sentence_in_document` 4,163, `exact_duplicate_chunk_across_documents` 3,552

- exact_duplicate_chunk_groups: 3,552
- exact_duplicate_chunks: 10,705
- near_duplicate_pairs: 16,257

Examples (cleaned text beside the raw source):

1. `repeated_sentence_in_document` · `clinical_reference/label_exemestane_exemestane_tablet_film_coated_83db7b64`
   - cleaned: x2: however based on experience with exemestane at repeated doses up to 200 mg daily that demonstrated a moderate increase in non life threateni
   - raw: (match not found in raw: this text is not in the raw download)
2. `exact_duplicate_chunk_across_documents` · `clinical_reference/label_ondansetron_ondansetron_injection_1a44601b` · chunk `clinical_reference/label_ondansetron_ondansetron_injection_1a44601b::6`
   - cleaned: 3 chunks in 3 documents: 'Ondansetron Injection is contraindicated for patients known to have hypersensitivity (e.g., anaphylaxis) to th'
   - raw:  Ondansetron Injection is a 5-HT 3 receptor antagonist indicated for the prevention of: 
3. `repeated_sentence_in_document` · `clinical_reference/pdq_pancreatic_pancreatic_treatment`
   - cleaned: x2: at 6 months 31 of the patients in the folfirinox group had a definitive degradation of quality of life versus 66 in the gemcitabine group hr
   - raw: (match not found in raw: this text is not in the raw download)
4. `exact_duplicate_chunk_across_documents` · `patient_facing/acute_myeloid_leukemia` · chunk `patient_facing/acute_myeloid_leukemia::13`
   - cleaned: 2 chunks in 2 documents: 'There are two treatment phases of AML:\n\n- Remission induction therapy is the first phase of treatment. The goa'
   - raw: (raw not located: no manifest row)
5. `repeated_sentence_in_document` · `clinical_trials/general_comparison_of_the_therapeutic_effects_of_methylprednis_nct07542288`
   - cleaned: x4: subsequently the dosage is gradually reduced by 20 50 of the total dose and complete discontinuation is achieved within one week
   - raw: (match not found in raw: this text is not in the raw download)
6. `exact_duplicate_chunk_across_documents` · `clinical_reference/label_palbociclib_ibrance_palbociclib_capsule_e0e6412f` · chunk `clinical_reference/label_palbociclib_ibrance_palbociclib_capsule_e0e6412f::7`
   - cleaned: 3 chunks in 3 documents: 'reported in 1.8% of patients exposed to IBRANCE across PALOMA-2 and PALOMA-3.\n\nOne death due to neutropenic se'
   - raw: ant for the treatment of adult patients with endocrine-resistant, PIK3CA -mutated, HR-positive, HER2-negative, locally advanced or metastatic breast cancer, as detected by an FDA-a
7. `repeated_sentence_in_document` · `clinical_reference/label_teclistamab_tecvayli_teclistamab_cqyv_injection_54e0f974`
   - cleaned: x2: tecvayli should be administered until disease progression or unacceptable toxicity
   - raw: (match not found in raw: this text is not in the raw download)
8. `exact_duplicate_chunk_across_documents` · `clinical_reference/label_thiotepa_thiotepa_injection_powder_6cd6ae89` · chunk `clinical_reference/label_thiotepa_thiotepa_injection_powder_6cd6ae89::4`
   - cleaned: 2 chunks in 2 documents: 'Doses should be given at 1 to 4 week intervals. Initially the higher dose in the given range is commonly admin'
   - raw:  • For treatment of adenocarcinoma of the breast or ovary. ( 1.2 ) • For controlling intracavitary effusions secondary to diffuse or localized neoplastic diseases of various
9. `repeated_sentence_in_document` · `clinical_reference/label_entrectinib_rozlytrek_entrectinib_capsule_rozlyt_c7c71b0c`
   - cleaned: x2: advise pregnant women of the potential risk to a fetus
   - raw: (match not found in raw: this text is not in the raw download)
10. `exact_duplicate_chunk_across_documents` · `clinical_reference/hodgkin_lymphoma` · chunk `clinical_reference/hodgkin_lymphoma::8`
   - cleaned: 2 chunks in 2 documents: 'Patients who complete therapy for HL are at risk of developing long-term side effects, ranging from direct dam'
   - raw: (raw not located: no manifest row)

## structure

empty sections, orphan markers, ragged or flattened tables, orphan lead-ins

Hits 2,554 in 1,430 documents. By kind: `orphan_lead_in_at_chunk_end` 1,134, `flattened_table_suspect` 991, `heading_without_content` 401, `ragged_table` 27, `orphan_marker` 1

- tables_checked: 470

Examples (cleaned text beside the raw source):

1. `flattened_table_suspect` · `clinical_reference/pdq_treatment_side_effects_mouth_throat_oral_complications`
   - cleaned: The association between risk of dental abnormalities and age at time of cancer therapy ranges between age 3 years or younger to age 8 years.(Level of evidence: 
   - raw: ][ Level of evidence: II ];[ 13 ][ Level of evidence: III ] The association between risk of dental abnormalities and age at time of cancer therapy ranges between age 3 years or younger to age 8 year
2. `ragged_table` · `clinical_reference/pdq_coping_survivorship_new_normal_ptsd`
   - cleaned: 25 rows with column counts [2, 5]: | Medication | Dosing (mg/day) | Target Symptoms | Evidence Basis |
   - raw: rent Clinical Trials Latest Updates to This Summary (02/25/2025) About This PDQ Summary Overview 
3. `heading_without_content` · `wikipedia_general/relative_risk`
   - cleaned: ## Numerical example
   - raw: ure danger, and the magnitude of this change is the relative risk. ==Numerical example== {{RCT risk reduction example}} == See also == {{commons category|Statistics for relative risk}} * [[Absolu
4. `orphan_marker` · `clinical_reference/label_amifostine_ethyol_amifostine_injection_a17563f2`
   - cleaned: '-'
   - raw: (no word to anchor on)
5. `orphan_lead_in_at_chunk_end` · `clinical_reference/pdq_leukemia_child_aml_treatment` · chunk `clinical_reference/pdq_leukemia_child_aml_treatment::3`
   - cleaned: ristics of myeloid leukemias and other myeloid malignancies are described below: ‖ - Acute myeloid leukemia (AML). AML is a clonal di
   - raw: s Fanconi anemia and Shwachman-Diamond syndrome. The general characteristics of myeloid leukemias and other myeloid malignancies are described below: Acute myeloid leukemia (AML) . AML is a clonal disord
6. `flattened_table_suspect` · `research_literature/liver_baseline_low_level_viremia_in_hbv_related_hepatocell_pmc13640012`
   - cleaned: In Model 1, tumor size showed the highest global importance, with a mean absolute SHAP value of 45.26, followed by tumor multiplicity (30.84), PVTT (29.52), AFP
   - raw: ed the magnitude of feature contributions irrespective of direction. In Model 1, tumor size showed the highest global importance, with a mean absolute SHAP value of 45.26, followed by tumor multip
7. `ragged_table` · `clinical_reference/pdq_gestational_trophoblastic_gtd_treatment`
   - cleaned: 17 rows with column counts [2, 6]: | FIGO Anatomical Staging |
   - raw: ene FL, et al., eds.: AJCC Cancer Staging Manual. 8th ed. Springer; 2017, pp 691-7. Cellular Classification of Gestational Trophoblastic Disease 
8. `heading_without_content` · `clinical_reference/label_bosutinib_bosutinib_tablet_film_coated_8f3e9739`
   - cleaned: ## Use in Specific Populations > Pregnancy
   - raw:  [see Use in Specific Populations (8.6, 8.7) and Clinical Pharmacology (12.3)]. Pediatric use information is a
9. `orphan_lead_in_at_chunk_end` · `clinical_trials/lymphoma_a_study_of_duvelisib_in_participants_with_refractory_i_nct01882803` · chunk `clinical_trials/lymphoma_a_study_of_duvelisib_in_participants_with_refractory_i_nct01882803::10`
   - cleaned: Secondary outcome measures the record lists: ‖ - Number of Participants With Treatment-emergent A
   - raw: y 1-sided exact binomial test with the null hypothesis that ORR ≤30%. SECONDARY Number of Participants With Treatment-emergent Adverse Events (TEAEs) An adverse event was defined as any unt
10. `flattened_table_suspect` · `clinical_reference/label_gemcitabine_gemcitabine_injection_solution_dc02a23b`
   - cleaned: The following clinically relevant, Grade 3 and 4 adverse reactions occurred more frequently in the gemcitabine with carboplatin arm: dyspnea (3.4% versus 2.9%),
   - raw: esis-stimulating agent (7% and 3.9%). The following clinically relevant, Grade 3 and 4 adverse reactions occurred more frequently in the gemcitabine with carboplatin arm: dyspnea (3

## metadata

missing or inconsistent licence, URL, title, tier, cancer type; source type

Hits 45 in 45 documents. By kind: `no_manifest_row` 23, `tier_header_mismatch` 22


Examples (cleaned text beside the raw source):

1. `no_manifest_row` · `patient_facing/pancreatic_cancer`
   - cleaned: patient_facing/pancreatic_cancer
   - raw: (raw not located: no manifest row)
2. `tier_header_mismatch` · `patient_facing/pdq_treatment_side_effects_skin_nail_changes_pruritus`
   - cleaned: patient_facing document whose header says health professional
   - raw:  Pruritus (PDQ®)–Patient Version Print
3. `no_manifest_row` · `patient_facing/hodgkin_lymphoma`
   - cleaned: patient_facing/hodgkin_lymphoma
   - raw: (raw not located: no manifest row)
4. `tier_header_mismatch` · `patient_facing/pdq_childhood_cancers_late_effects`
   - cleaned: patient_facing document whose header says health professional
   - raw:  Late Effects of Treatment for Childhood Cancer (PDQ®)–Patient Version Print
5. `no_manifest_row` · `patient_facing/melanoma`
   - cleaned: patient_facing/melanoma
   - raw: (raw not located: no manifest row)
6. `tier_header_mismatch` · `patient_facing/pdq_managing_care_track_care_costs_financial_toxicity`
   - cleaned: patient_facing document whose header says health professional
   - raw:  Financial Toxicity (Financial Distress) and Cancer Treatment (PDQ®)–Patient Version Print
7. `no_manifest_row` · `clinical_reference/pancreatic_cancer`
   - cleaned: clinical_reference/pancreatic_cancer
   - raw: (raw not located: no manifest row)
8. `tier_header_mismatch` · `patient_facing/pdq_coping_feelings_anxiety_distress`
   - cleaned: patient_facing document whose header says health professional
   - raw:  Adjustment to Cancer: Anxiety and Distress (PDQ®)–Patient Version Print
9. `no_manifest_row` · `clinical_reference/colon_cancer`
   - cleaned: clinical_reference/colon_cancer
   - raw: (raw not located: no manifest row)
10. `tier_header_mismatch` · `patient_facing/pdq_coping_adjusting_to_cancer_communication`
   - cleaned: patient_facing document whose header says health professional
   - raw: name="description" content="Good communication in cancer care between patients, families, caregivers and doctors is important. Talk to your doctor about your cancer diagnosis, goals of tr

## truncation

documents or chunks ending mid-sentence

Hits 7,471 in 2,683 documents. By kind: `chunk_ends_mid_sentence` 7,215, `document_ends_mid_sentence` 256


Examples (cleaned text beside the raw source):

1. `document_ends_mid_sentence` · `clinical_reference/label_romidepsin_romidepsin_kit_73a2028d`
   - cleaned: …451352E
   - raw: 7 www.fresenius-kabi.com/us 451352E Fresenius Kabi
2. `chunk_ends_mid_sentence` · `clinical_reference/label_fosaprepitant_focinvez_fosaprepitant_dimeglumine_i_18a60093` · chunk `clinical_reference/label_fosaprepitant_focinvez_fosaprepitant_dimeglumine_i_18a60093::28`
   - cleaned: …k Sharp & Dohme LLC’s EMEND (fosaprepitant) for injection. However, due to Merck Sharp & Dohme LLC’s marketing
   - raw:  Additional pediatric use information is approved for Merck Sharp & Dohme LLCs EMEND (fosaprepitant) for injection. However, due to Merck Sharp & Dohme LLCs marketing exclusivity rights, 
3. `document_ends_mid_sentence` · `clinical_reference/label_pralatrexate_pralatrexate_injection_a5daa583`
   - cleaned: …451756
   - raw:  Made in Germany 451756 
4. `chunk_ends_mid_sentence` · `clinical_reference/label_tretinoin_altreno_tretinoin_lotion_1412aba5` · chunk `clinical_reference/label_tretinoin_altreno_tretinoin_lotion_1412aba5::23`
   - cleaned: …en you get a new medicine. How should I use ALTRENO? Use ALTRENO exactly as your healthcare provider tells you
   - raw: Keep a list of them to show your healthcare provider and pharmacist when you get a new medicine. How should I use ALTRENO? 
5. `document_ends_mid_sentence` · `clinical_reference/label_hydroxyurea_hydroxyurea_capsule_e76fd60e`
   - cleaned: …Neutral Code: TN/DRUGS/TN00002121 © 2026 Par Health, Inc. or one of its affiliates. Revised: 04/2026
   - raw: fer to package label for Distributor's NDC Number Neutral Code: TN/DRUGS/TN00002121 © 2026 Par Health, Inc. or one of its affiliates. Revised: 04/2026 
6. `chunk_ends_mid_sentence` · `research_literature/gastric_prognostic_significance_of_co_expression_of_c_met_an_pmc13645704` · chunk `research_literature/gastric_prognostic_significance_of_co_expression_of_c_met_an_pmc13645704::16`
   - cleaned: …ptome) and in vitro/vivo experiments to further clarify the functional significance and molecular mechanism of
   - raw: xpand the sample size, combine multi-omics detection (genome, transcriptome) and in vitro /vivo experiments to further clarify the functional significance and molecular mechanism of c-MET/EGFR co-exp
7. `document_ends_mid_sentence` · `patient_facing/mplus_brain_tumors`
   - cleaned: …NIH: National Cancer Institute
   - raw: m to normal cells. Many people get a combination of treatments.</p><p>NIH: National Cancer Institute</p> Brain Neoplasms Cancers Brain and Nerves ... Treatment options include w
8. `chunk_ends_mid_sentence` · `patient_facing/mplus_cancer_in_children` · chunk `patient_facing/mplus_cancer_in_children::1`
   - cleaned: …NIH: National Cancer Institute
   - raw:  with less harm to normal <span class="qt1">cells</span> </li></ul><p>NIH: National Cancer Institute</p> Neoplasms Cancers Children and Teenagers ... may include: Surgery Radia
9. `document_ends_mid_sentence` · `clinical_reference/label_fluorouracil_fluorouracil_injection_solution_300304fa`
   - cleaned: …Revised: 01/2026
   - raw: a. For BluePoint Laboratories Revised: 01/2026 
10. `chunk_ends_mid_sentence` · `research_literature/leukemia_bilateral_conjunctival_small_lymphocytic_lymphoma_si_pmc13600184` · chunk `research_literature/leukemia_bilateral_conjunctival_small_lymphocytic_lymphoma_si_pmc13600184::18`
   - cleaned: …s as preferred first-line options. This reasoning is not a recommendation: the evidence in isolated extranodal
   - raw:  endorse covalent Bruton tyrosine kinase inhibitors and BCL2 inhibitors as preferred first-line options [ 8 , 14 , 15 ]. This reasoning is not a recommendation: the evidence in isolated extranodal CLL

## overlap

chunks of one document sharing more than 60% of their words (measure only)

Hits 35,271 in 3,727 documents. By kind: `adjacent_pair` 20,270, `distant_pair` 15,001

- pairs: 35,271
- adjacent_pairs: 20,270

Examples (cleaned text beside the raw source):

1. `adjacent_pair` · `patient_facing/pdq_ovarian_ovarian_low_malignant_treatment` · chunk `patient_facing/pdq_ovarian_ovarian_low_malignant_treatment::9`
   - cleaned: 9 & 10: 0.69
   - raw: Type": "json" } } }; window.ncidsNavInfo = { nav: { id: "11942", menu_type: "section-nav"}, item_id: 940702}; { "@context":
2. `distant_pair` · `research_literature/lymphoma_central_nervous_system_recurrence_of_diffuse_large_b_pmc13625776` · chunk `research_literature/lymphoma_central_nervous_system_recurrence_of_diffuse_large_b_pmc13625776::1`
   - cleaned: 1 & 16: 0.62
   - raw: <?xml version="1.0" encoding="UTF-8"?> 3444 htcp Hematology, Transfusion and Cell Therapy Hematol Transfus Cell Ther 
3. `adjacent_pair` · `clinical_reference/label_eribulin_eribulin_mesylate_injection_4d3a9ac3` · chunk `clinical_reference/label_eribulin_eribulin_mesylate_injection_4d3a9ac3::25`
   - cleaned: 25 & 26: 1.00
   - raw:  Platelets <25,000/mm 3 
4. `distant_pair` · `clinical_reference/label_lenvatinib_lenvima_lenvatinib_capsule_lenvima_l_f4bedd21` · chunk `clinical_reference/label_lenvatinib_lenvima_lenvatinib_capsule_lenvima_l_f4bedd21::13`
   - cleaned: 13 & 16: 0.69
   - raw: thyroid function prior to treatment and monthly during treatment. ( 5.13 ) Impaired Wound
5. `adjacent_pair` · `clinical_reference/label_cemiplimab_libtayo_cemiplimab_rwlc_injection_4347ae1f` · chunk `clinical_reference/label_cemiplimab_libtayo_cemiplimab_rwlc_injection_4347ae1f::19`
   - cleaned: 19 & 20: 0.88
   - raw:  reactions leading to interruptions in ≥1% of patients included COVID-19, diarrhea, alanine aminotransferase increased, urinary tract infection, upper respiratory tract infection, as
6. `distant_pair` · `research_literature/genitourinary_long_term_outcomes_of_cryoablation_for_solitary_de_n_pmc13702555` · chunk `research_literature/genitourinary_long_term_outcomes_of_cryoablation_for_solitary_de_n_pmc13702555::13`
   - cleaned: 13 & 15: 0.70
   - raw: asel) Multidisciplinary Digital Publishing Institute (MDPI) PMC13702555 13702555 13702555 42938828 10.3390/cancers18203292 Long-Term Outcomes of Cryoablation for Solitar
7. `adjacent_pair` · `patient_facing/pdq_colorectal_colon_treatment` · chunk `patient_facing/pdq_colorectal_colon_treatment::22`
   - cleaned: 22 & 23: 0.81
   - raw: p.cancer.gov, or call the NCI's Contact Center 1-800-4-CANCER (1-800-422-6237) (toll-free from the United States)."> Email 
8. `distant_pair` · `clinical_reference/label_topotecan_topotecan_hydrochloride_injection_po_996430c0` · chunk `clinical_reference/label_topotecan_topotecan_hydrochloride_injection_po_996430c0::13`
   - cleaned: 13 & 28: 0.79
   - raw:  patients). Grade 4 neutropenia associated with infection occurred in 13% and febrile neutropenia occurred in 5%. Sepsis occurred in 4% of patients and was fatal in 1%. Grade 4 throm
9. `adjacent_pair` · `clinical_trials/leukemia_molecular_evaluation_of_aml_patients_after_stem_cell_t_nct05224661` · chunk `clinical_trials/leukemia_molecular_evaluation_of_aml_patients_after_stem_cell_t_nct05224661::6`
   - cleaned: 6 & 7: 1.00
   - raw: NCT05224661 MEASURE Center for International Blood and Marrow Transplant Research NETWORK Molecular Evaluation of AML P
10. `distant_pair` · `clinical_reference/label_bexarotene_targretin_bexarotene_capsule_liquid_1d056725` · chunk `clinical_reference/label_bexarotene_targretin_bexarotene_capsule_liquid_1d056725::4`
   - cleaned: 4 & 30: 0.62
   - raw:  POLYETHYLENE GLYCOL 400 

## preservation

cleaned words absent from the raw text (inserted or altered)

Hits 8 in 8 documents. By kind: `suspect_inserted_words` 8

- located_by_source: `{"dailymed": 719, "pdq_catalog": 317, "clinicaltrials": 1400, "medlineplus": 65, "europepmc": 1401, "wikipedia": 245}`
- not_located_by_source: `{"unknown": 23, "wikipedia": 2}`
- not_located_reasons: `{"no manifest row": 23, "wikipedia: no revision cache entry": 2}`
- template_vocabulary: `{"dailymed": ["lactation", "nonclinical", "populations", "toxicology"], "pdq_catalog": ["notes", "truncated"], "clinicaltrials": ["accepted", "age", "allocation", "arms", "completion", "conditions", "criteria", "date", "design", "eligibility", "eligible", "enrollment", "following", "frame", "healthy", "interventions", "keywords", "lists", "masking", "maximum", "measures", "minimum", "not", "outcome", "overall", "phase", "primary", "purpose", "record", "registry", "secondary", "sex", "start", "status", "summary", "these", "this", "time", "type", "volunteers"], "medlineplus": ["overview"], "europepmc": ["abstract", "conclusions"], "wikipedia": []}`
- template_vocabulary_sizes: `{"dailymed": 4, "pdq_catalog": 2, "clinicaltrials": 40, "medlineplus": 1, "europepmc": 2, "wikipedia": 0}`

Examples (cleaned text beside the raw source):

1. `suspect_inserted_words` · `wikipedia_general/gastrointestinal_stromal_tumor`
   - cleaned: nonepithelial
   - raw: (match not found in raw: this text is not in the raw download)
2. `suspect_inserted_words` · `wikipedia_general/medical_imaging`
   - cleaned: 46million
   - raw: (match not found in raw: this text is not in the raw download)
3. `suspect_inserted_words` · `wikipedia_general/prostate_specific_antigen`
   - cleaned: 0ng 2ng 4ng cancermore
   - raw: i-access = free | bibcode = 1998JAMA..280..969D }} :Low risk: PSA < 10ng/ml, Gleason score ≤ 6, AND clinical stage ≤ T2a :Intermediate risk: PSA 10–20ng/ml, Gleason score 7, OR clini
4. `suspect_inserted_words` · `research_literature/colorectal_association_between_red_and_processed_meat_consumpti_pmc12181564`
   - cleaned: fg
   - raw: (match not found in raw: this text is not in the raw download)
5. `suspect_inserted_words` · `clinical_reference/pdq_thyroid_child_thyroid_treatment`
   - cleaned: cytopathologybethesda
   - raw: (match not found in raw: this text is not in the raw download)
6. `suspect_inserted_words` · `wikipedia_general/odds_ratio`
   - cleaned: px
   - raw: he marginal probabilities. ==Example== [[Image:odds ratio map.svg|300px|right|thumb|A graph showing how the log odds ratio relates to the underlying probabilities of the outcome ''X
7. `suspect_inserted_words` · `wikipedia_general/kaplanmeier_estimator`
   - cleaned: di
   - raw: 1383113000 3168650 Kaplan–Meier estimator https://en.wikipedia.org/wiki/Kaplan%E2%80%93Meier_estimator 2026-11-01T01:33:48Z {{Short description|Non-parametric statistic us
8. `suspect_inserted_words` · `clinical_reference/label_bosutinib_bosutinib_tablet_film_coated_cb7a8d1d`
   - cleaned: seeand
   - raw: (match not found in raw: this text is not in the raw download)
