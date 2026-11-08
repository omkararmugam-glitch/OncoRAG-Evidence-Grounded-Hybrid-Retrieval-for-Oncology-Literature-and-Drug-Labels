# Tumor mutational burden

> Source: https://en.wikipedia.org/wiki/Tumor_mutational_burden
> Text adapted from Wikipedia (CC BY-SA 4.0), cleaned from wikitext for
> the ClinicalRAG demo. Not medical advice.
> Wikipedia revision id: 1369602305
> Curated excerpt: leading sections only, trimmed to ~1300 words.

Tumour mutational burden (abbreviated as TMB) is a genetic characteristic of tumorous tissue that can be informative to cancer research and treatment. It is defined as the number of non-inherited mutations per million bases (Mb) of investigated genomic sequence, and its measurement has been enabled by next generation sequencing. High TMB and DNA damage repair mutations were discovered to be associated with superior clinical benefit from immune checkpoint blockade therapy by Timothy Chan and colleagues at the Memorial Sloan Kettering Cancer Center.

TMB has been validated as a predictive biomarker with several applications, including associations reported between different TMB levels and patient response to immune checkpoint inhibitor (ICI) therapy in a variety of cancers. TMB is also strongly predictive of overall as well as disease-specific survival, independently of cancer type, stage or grade. Patients with both low and high TMB fare notably better than those with intermediate burden.

While both TMB and mutational signatures provide critical information about cancer behaviour, they have different definitions. TMB is defined as the number of somatic mutations/megabase whereas mutational signatures are distinct mutational patterns of single base substitutions, double base substitutions, or small insertions and deletions in tumors. For instance, COSMIC single base substitution signature 1 is characterized by the enzymatic deamination of cytosine to thymine and has been associated with age of an individual.

Scientists postulate that high TMB is associated with an increased amount of neoantigens, which are tumour specific markers displayed by cells. An increase in these antigens may then lead to increased detection of cancer cells by the immune system and more robust activation of cytotoxic T-lymphocytes. Activation of T-cells is further regulated by immune checkpoints that can be displayed by cancer cells, thus treatment with ICIs can lead to improved patient survival.

On June 16, 2020 the U.S. Food and Drug Administration expanded the approval of the immunotherapy drug pembrolizumab to treat any advanced solid-tumor cancers with a TMB greater than 10 mutations per Mb and continued growth following prior treatments. This marks the first time that the FDA has approved a drug with its use based on TMB measurements.

## Importance

### TMB as a Biomarker

One survival mechanism in tumors is to increase the expression of immune checkpoint molecules that can bind to tumor-specific T-cells and inactivate them, so that the tumor cells cannot be detected and killed. ICIs have been shown to improve patients' response and the survival rates as they help the immune system to target tumor cells. However, there is a variation in response to ICIs among patients and it is crucial to know which patients can benefit from ICI therapy. The expression of PD-L1 (programmed death-ligand 1; one of the immune checkpoints) has been demonstrated to be a good biomarker of PD-L1 blockade therapy in some cancers. However, there is a need for better biomarkers as there are some predictive errors with PD-L1 expression. Studies on TMB have illustrated that there is an association between patients' outcome (of ICI therapy) and the TMB value. It has been proposed that TMB can be used as a predictive marker of response in ICI therapy across many cancer types. Also, TMB can be helpful to identify individuals that can benefit from ICI therapy with cancers that generally have low TMB values. Furthermore, it has been shown that tumors with higher TMB values usually result in a higher number of neoantigens, the antigens that are presented on the tumor cells surface that are usually a result of missense mutations. So, TMB can be a good estimator of neoantigen load and can help find the patients who can benefit from ICI therapy by increasing the chance of detecting the neoantigens. However, different sequencing platforms and bioinformatics pipelines have been used to estimate TMB and it is important to harmonize TMB quantification protocols and procedures before it can be used as a reliable biomarker. There have been some efforts to standardize these methods.

### Treatment Response

TMB has been found to correlate with patient response to therapies such as immune checkpoint inhibitors (ICIs). An analysis of a large cohort of patients receiving ICI therapy revealed that higher TMB levels (≥ 20 mutations/Mb) corresponded to a 58% response rate to ICIs while lower TMB levels (5 and T:A). This may generate artefacts that must be removed in the downstream pipeline.

#### Sequencing Strategy

Different sequencing strategies enable different number of genes to be included in the calculation of TMB (with WGS and WES approaches allowing a greater quantity of genes to be analyzed). While panel based approaches analyze comparatively fewer genes than other strategies, one advantage of panel based sequencing is that genes of interest can be covered in much greater sequencing depths, and rare variants can possibly be identified. The panel sizes vary across panels with 468 genes in the MSK-IMPACT panel, 315 genes in the Foundation Medicine panel, and 409 genes in the Life Technologies panel. As panel sizes are smaller, uncertainty associated with TMB estimation becomes greater, with coefficient of variance increases rapidly when the size of the targeted panels is less than 1 Mb.

#### Bioinformatics Pipeline

In most calculations of TMB, synonymous variants and germline variants are filtered out as they are unlikely to be directly involved in creating neoantigens. However, some pipelines maintain synonymous variants. To account for germline variants, ideally sequencing would have been performed on a matched non-tumor sample from each patient. However, in a clinical practice, the availability of this matched sample may vary across different institutions and diverse organizational factors, and data unavailability may inhibit germline variants to be filtered. The choice of variant callers and other software in the downstream analyses may also affect how TMB is ultimately calculated. TMB can be calculated directly from histopathology images using a multiscale deep learning pipeline, avoiding the need for sequencing and variant calling.

#### Cut-offs

Different studies have assigned different cut-offs to delineate between high and low TMB status. In the lung, the median TMB across more than 18,000 lung cancer cases was 7.2 mutations/Mb, with approximately 12% of the patients showing more than 20 mutations/Mb. The authors identified a tumor mutational burden greater than or equal to 10 mutations/Mb as the optimal cut-off to benefit from combination immunotherapy. However, in other cancer types, high TMB status has been classified as >20 mutations/Mb.
