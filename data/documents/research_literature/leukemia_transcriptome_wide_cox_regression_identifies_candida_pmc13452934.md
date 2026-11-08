# Transcriptome-Wide Cox Regression Identifies Candidate Survival-Associated Genes in Newly Diagnosed Acute Myeloid Leukemia

> Source: https://europepmc.org/article/PMC/PMC13452934
> Open-access research article, full text from Europe PMC / PMC OA.
> License: cc by
> Journal: Cancer Informatics; published 2026
> DOI: 10.1177/11769351261478087
> Curated excerpt: abstract, introduction, results, discussion and conclusions only. Methods, references, figures, tables, acknowledgements, author lists and funding statements removed.
> Research findings, not clinical guidance. Not medical advice.

## Abstract

**Objectives.** Acute myeloid leukemia (AML) exhibits substantial biological heterogeneity that is not fully captured by current prognostic systems. We aimed to identify transcriptome-wide gene expression markers associated with overall survival in newly diagnosed AML patients.

**Methods.** Gene expression and clinical data from 399 newly diagnosed AML patients in the OHSU cohort were obtained via cBioPortal. Cox proportional hazards regression was performed independently for 22,836 genes to evaluate associations with overall survival. Analyses were restricted to genes with sufficient observations, and Bonferroni correction was applied to account for multiple testing.

**Results.** A total of 46 genes were significantly associated with overall survival after multiple testing correction. Higher expression of FAM213A (hazard ratio [HR] 1.240) and TJP2 (HR 1.439) was associated with increased mortality risk, whereas higher expression of PJA2 (HR 0.381), MICALL2 (HR 0.779), and LTK (HR 0.828) was associated with improved survival. Several identified genes, including FAM213A, MICALL2, and PJA2, have known roles in cancer biology, supporting the biological plausibility of these findings.

**Conclusions.** This transcriptome-wide analysis identified multiple genes associated with survival in newly diagnosed AML, highlighting candidate prognostic biomarkers that may complement existing risk stratification frameworks. Further validation in independent cohorts is warranted.

Keywords: acute myeloid leukemia, gene expression, Cox regression, transcriptome-wide analysis, biomarker

## Description

Acute myeloid leukemia (AML) is a heterogeneous hematologic malignancy characterized by clonal proliferation of abnormal myeloid cells. Although cytogenetic and molecular risk stratification are widely used for prognosis, they do not fully capture transcriptional heterogeneity that may influence clinical outcomes. We performed a transcriptome-wide survival analysis to identify gene expression patterns associated with overall survival in newly diagnosed AML.

Gene expression and clinical data were obtained from the AML (OHSU) dataset available through cBioPortal. To reduce confounding from disease progression and treatment resistance, the analysis was restricted to newly diagnosed patients, yielding a study population of 399 individuals. When multiple samples were available per patient, only the first sample was included. Gene expression data were merged with clinical information using unique patient identifiers. Overall survival, measured in months, was the primary outcome.

A Cox proportional hazards regression model was fitted independently for each of 22,836 genes, with gene expression as the predictor and survival time as the outcome. Analyses were restricted to genes with more than three observations to ensure model stability. Bonferroni correction was applied to account for multiple comparisons, and statistical significance was defined as a corrected P value threshold.

A total of 46 genes were significantly associated with overall survival. The top-ranked genes are summarized. Among these, higher expression of FAM213A (hazard ratio [HR] 1.240) and TJP2 (HR 1.439) was associated with increased hazard of death, suggesting poorer prognosis. In contrast, higher expression of PJA2 (HR 0.381), MICALL2 (HR 0.779), and LTK (HR 0.828) was associated with reduced mortality risk and improved survival. A Manhattan plot illustrating the transcriptome-wide results is shown. These findings indicate that variation in gene expression may reflect clinically relevant differences in AML outcomes.

Several of the identified genes are biologically plausible. FAM213A has been implicated in oxidative stress regulation and myelopoiesis and has been linked to adverse prognosis in AML.

MICALL2 is an emerging oncogene associated with tumor progression in multiple cancers.- Conversely, PJA2 functions as an E3 ubiquitin ligase with tumor suppressor activity, and its downregulation has been associated with poor outcomes in solid tumors., These observations support the potential relevance of the identified genes in AML pathobiology.

This study has important limitations. First, the analysis was conducted in a single publicly available cohort, which may limit generalizability. Second, models were primarily univariable and did not adjust for established prognostic factors such as age, cytogenetic risk, treatment regimens, and mutational profiles. Therefore, the identified genes should be considered candidate markers rather than independent prognostic factors. Additionally, the use of stringent Bonferroni correction may have reduced sensitivity to detect genes with moderate effects. The study limits participants to newly-diagnosed AML patients to reduce confounding of chemoresistance-associated molecular mechanisms, yet emerging evidence highlights the relevance of such mechanisms and candidate therapeutic biomarkers in AML. Epitranscriptomic regulators, such as METTL3-mediated m6A RNA methylation, have been implicated in resistance to venetoclax and anthracyclines, and broader classes of leukemic stem cell, circulating, and molecular biomarkers have also been explored for their relevance to treatment response prediction., Integration of the transcriptome-wide markers identified here with such resistance-associated pathways may offer additional insight into AML prognosis and treatment response.

In summary, this transcriptome-wide Cox regression analysis identified multiple genes associated with overall survival in newly diagnosed AML. These findings provide a preliminary set of candidate biomarkers that may complement existing prognostic frameworks. Future studies should validate these results in independent cohorts and evaluate whether these genes retain prognostic significance after adjustment for known clinical and molecular factors, as well as formally assess predictive performance using time-dependent ROC/AUC analysis to establish clinical utility. The full analysis code used in this study is publicly available at:.
