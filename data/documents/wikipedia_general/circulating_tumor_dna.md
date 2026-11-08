# Circulating tumor DNA

> Source: https://en.wikipedia.org/wiki/Circulating_tumor_DNA
> Text adapted from Wikipedia (CC BY-SA 4.0), cleaned from wikitext for
> the ClinicalRAG demo. Not medical advice.
> Wikipedia revision id: 1371897289
> Curated excerpt: leading sections only, trimmed to ~1300 words.

Circulating tumor DNA (ctDNA) is tumor-derived fragmented DNA in the bloodstream that is not associated with cells. ctDNA should not be confused with cell-free DNA (cfDNA), a broader term which describes DNA that is freely circulating in the bloodstream, but is not necessarily of tumor origin. Because ctDNA may reflect the entire tumor genome, it has gained traction for its potential clinical utility; "liquid biopsies" in the form of blood draws may be taken at various time points to monitor tumor progression throughout the treatment regimen.

Recent studies have laid the foundation for inferring gene expression from cfDNA (and ctDNA), with EPIC-seq emerging as a notable advancement. This method has substantially raised the bar for the noninvasive inference of expression levels of individual genes, thereby augmenting the assay's applicability in disease characterization, histological classification, and monitoring treatment efficacy.

ctDNA originates directly from the tumor or from circulating tumor cells (CTCs), which describes viable, intact tumor cells that shed from primary tumors and enter the bloodstream or lymphatic system. The precise mechanism of ctDNA release is unclear. The biological processes postulated to be involved in ctDNA release include apoptosis and necrosis from dying cells, or active release from viable tumor cells. Studies in both human (healthy and cancer patients) and xenografted mice show that the size of fragmented cfDNA is predominantly 166bp long, which corresponds to the length of DNA wrapped around a nucleosome plus a linker. Fragmentation of this length might be indicative of apoptotic DNA fragmentation, suggesting that apoptosis may be the primary method of ctDNA release. The fragmentation of cfDNA is altered in the plasma of cancer patients.
In healthy tissue, infiltrating phagocytes are responsible for clearance of apoptotic or necrotic cellular debris, which includes cfDNA. ctDNA in healthy patients is only present at low levels but higher levels of ctDNA in cancer patients can be detected with increasing tumor sizes. This possibly occurs due to inefficient immune cell infiltration to tumor sites, which reduces effective clearance of ctDNA from the bloodstream. Comparison of mutations in ctDNA and DNA extracted from primary tumors of the same patients revealed the presence of identical cancer-relevant genetic changes. This led to the possibility of using ctDNA for earlier cancer detection and treatment follow up.

## Methods

### Pre-analytical considerations

When blood is collected in EDTA tubes and stored, the white blood cells begin to lyse and release genomic wild type DNA in to the sample in quantities typically many fold higher than the ctDNA is present in. This makes detection of mutations or other ctDNA biomarkers more difficult. The use of commercially available cell stabilisation tubes can prevent or delay the lysis of white cells thereby reducing the dilution effect of the ctDNA. Sherwood et al. demonstrated superior detection of KRAS mutations in matched samples collected in both EDTA K3 and Streck BCT tubes. The advantages of cell stabilisation tubes can be realised in situation where blood cannot be processed to plasma immediately.

Other procedures can also reduce the amount of "contaminating" wild type DNA and make detection of ctDNA more feasible:
- Never freeze a blood sample before extracting the plasma for ctDNA analysis
- Process the sample to plasma within 2–4 hours (if collected in EDTA tube)
- Never use heparinised tubes, heparin inhibits PCR by mimicking the helical structure of DNA
- Perform a double centrifugation step (centrifuge the blood to extract plasma, then repeat on the plasma to remove from debris in the bottom of the tube) to remove more cellular debris prior to DNA extraction.
- Plasma is better than serum for ctDNA recovery

### Extraction of ctDNA

The main appeal of ctDNA analysis is that it is extracted in a minimally-invasive manner through blood collection. Acquisition of cfDNA or ctDNA typically requires collection of approximately 3mL of blood into EDTA-coated tubes. The use of EDTA is important to reduce coagulation of blood. The plasma fractions of blood can be separated through a centrifugation step. ctDNA or cfDNA can be subsequently extracted from these fractions. Although serum tends to have greater levels of cfDNA, this is primarily attributed to DNA from lymphocytes. High levels of contaminating cfDNA is sub-optimal because this can decrease the sensitivity of ctDNA detection. Therefore, the majority of studies use plasma for ctDNA isolation. Plasma is then processed again by centrifugation to remove residual intact blood cells. The supernatant is used for DNA extraction, which can be performed using commercially available kits.

### Analysis of ctDNA

The analysis of ctDNA after extraction requires the use of various amplification and sequencing methods. These methods can be separated into two main groups based on whether the goal is to interrogate all genes in an untargeted approach, or if the goal is to monitor specific genes and mutations in a targeted approach.

#### Untargeted approaches

A whole genome or whole exome sequencing approaches may be necessary to discover new mutations in tumor DNA while monitoring disease burden or tracking drug resistance. Untargeted approaches are also useful in research to observe tumor heterogeneity or to discover new drug targets. However, while untargeted methods may be necessary in certain applications, it is more expensive and has lower resolution. This makes it difficult to detect rare mutations, or in situations where low ctDNA levels are present (such as minimal residual disease). Furthermore, there can be problems distinguishing between DNA from tumor cells and DNA from normal cells using a whole genome approach.

Whole genome or exome sequencing typically use high throughput DNA sequencing technologies. Limiting the sequencing to only the whole exome instead can decrease expense and increase speed, but at the cost of losing information about mutations in the non-coding regulatory regions of DNA. While simply looking at DNA polymorphisms through sequencing does not differentiate DNA from tumor or normal cells, this problem can be resolved by comparing against a control sample of normal DNA (for example, DNA obtained through a buccal swab.) Importantly, whole genome and whole exome sequencing are useful for initial mutation discovery. This provides information for the use of more sensitive targeted techniques, which can then be used for disease monitoring purposes.

Whole genome sequencing enables to recover the structural properties of cfDNA, the size of fragments and their fragmentation patterns. These unique patterns can be an important source of information to improve the detection of ctDNA or localize the tissue of origin of these fragments. Size-selection of short fragments (4 to 4.3 in 105.

##### Cancer Personalized Profiling by deep Sequencing

Cancer personalized profiling by deep sequencing (CAPP-Seq) was originally described by Ash Alizadeh and Maximilian Diehn's groups at Stanford University. This technique uses biotinylated oligonucleotide selector probes to target sequences of DNA relevant to ctDNA detection. Publicly available cancer databases were used to construct a library of probes against recurrent mutations in cancer by calculating their recurrence index. The protocol was optimized for the low DNA levels observed in ctDNA collection. Then the isolated DNA undergoes deep sequencing for increased sensitivity. This technique allows for the interrogation of hundreds of DNA regions. The ctDNA detection sensitivity of CAPP-Seq is reported to be 2.5 molecules in 1,000,000.

##### Tagged amplicon deep sequencing

Tagged amplicon deep sequencing (TAM-Seq) allows targeted sequencing of entire genes to detect mutations in ctDNA. First a general amplification step is performed using primers that span the entire gene of interest in 150-200bp sections. Then, a microfluidics system is used to attached adaptors with a unique identifier to each amplicon to further amplify the DNA in parallel singleplex reactions. This technique was shown to successfully identify mutations scattered in the TP53 tumor suppressor gene in advanced ovarian cancer patients. The sensitivity of this technique is 1 in 50.
