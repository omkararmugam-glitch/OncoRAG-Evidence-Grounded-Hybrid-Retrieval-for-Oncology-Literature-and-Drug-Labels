"""
The cancer types the corpus is built around, and how each upstream source
names them.

WHY THIS EXISTS
---------------
Scaling the corpus from 24 documents to 4,000+ makes "which cancer is this
document about?" a question the system has to answer about every document,
for two reasons that have nothing to do with retrieval quality:

1. CORPUS BALANCE IS A REPORTABLE PROPERTY. A corpus that is 60% breast cancer
   will look excellent on breast-cancer questions and the aggregate retrieval
   numbers will hide that. The scale-up brief caps any single cancer type at
   ~35% of the corpus, and a cap can only be enforced against a label that is
   recorded per document.

2. EVERY SOURCE SPELLS IT DIFFERENTLY. PDQ says "Non-Small Cell Lung Cancer",
   Europe PMC indexes "Carcinoma, Non-Small-Cell Lung", ClinicalTrials.gov
   conditions say "Non Small Cell Lung Cancer", and a DailyMed label says
   "metastatic NSCLC". One registry, one key per disease, and each source's
   own vocabulary attached to it.

The cancer_type label is METADATA. Nothing in retrieval, fusion, reranking or
gating reads it. It exists to be counted in a report and to stratify the
evaluation sample, which is exactly the kind of claim that should be checkable
rather than asserted.

CLASSIFICATION IS BEST-EFFORT AND SAYS SO. A document that names no cancer type
in its title, conditions or keywords gets "general" - not a guess. A document
that names several (common in trials and in review articles) gets the one with
the most distinct synonym matches, and ties are broken by registry order, so
the result is deterministic. "general" is reported as its own row and is never
folded into the largest type.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field


@dataclass(frozen=True)
class CancerType:
    """One disease, plus how each upstream source refers to it."""

    key: str              # stable slug used in filenames and metadata
    label: str            # human-readable name for reports
    # Phrases that identify this cancer type in free text (title, conditions,
    # keywords). Matched case-insensitively on word boundaries.
    synonyms: tuple[str, ...]
    # Europe PMC query fragments, used title/abstract/keyword-scoped rather
    # than as bare terms, so an article that merely cites a breast-cancer paper
    # is not pulled in as a breast-cancer article.
    epmc_terms: tuple[str, ...]
    # ClinicalTrials.gov query.cond value. Their condition search expands
    # synonyms through MeSH, so one canonical phrase is enough.
    ctgov_condition: str
    # MedlinePlus / Wikipedia-side hints, used only for topic selection.
    topic_hints: tuple[str, ...] = field(default_factory=tuple)


# Ordered. The order is the deterministic tie-break for classification, and
# the first ten alone satisfy the brief's "at least 10 cancer types".
CANCER_TYPES: tuple[CancerType, ...] = (
    CancerType(
        key="breast", label="Breast cancer",
        synonyms=("breast cancer", "breast carcinoma", "breast neoplasm",
                  "breast neoplasms", "mammary carcinoma", "triple-negative breast",
                  "tnbc", "ductal carcinoma in situ", "dcis", "inflammatory breast"),
        epmc_terms=("breast cancer", "breast carcinoma"),
        ctgov_condition="breast cancer",
        topic_hints=("breast cancer", "male breast cancer"),
    ),
    CancerType(
        key="lung", label="Lung cancer",
        synonyms=("lung cancer", "lung carcinoma", "lung neoplasm", "lung neoplasms",
                  "non-small cell lung", "non small cell lung", "nsclc",
                  "small cell lung", "sclc", "pulmonary carcinoma", "mesothelioma"),
        epmc_terms=("lung cancer", "non-small cell lung carcinoma",
                    "small cell lung carcinoma"),
        ctgov_condition="lung cancer",
        topic_hints=("lung cancer", "mesothelioma"),
    ),
    CancerType(
        key="colorectal", label="Colorectal cancer",
        synonyms=("colorectal cancer", "colorectal carcinoma", "colorectal neoplasm",
                  "colorectal neoplasms", "colon cancer", "colonic neoplasms",
                  "rectal cancer", "rectal neoplasms", "colon carcinoma",
                  "anal cancer"),
        epmc_terms=("colorectal cancer", "colon cancer", "rectal cancer"),
        ctgov_condition="colorectal cancer",
        topic_hints=("colorectal cancer", "colonic polyps", "anal cancer"),
    ),
    CancerType(
        key="prostate", label="Prostate cancer",
        synonyms=("prostate cancer", "prostatic neoplasms", "prostate carcinoma",
                  "prostatic carcinoma", "castration-resistant prostate",
                  "crpc", "mcrpc"),
        epmc_terms=("prostate cancer", "prostatic neoplasms"),
        ctgov_condition="prostate cancer",
        topic_hints=("prostate cancer",),
    ),
    CancerType(
        key="leukemia", label="Leukemia (incl. AML)",
        synonyms=("leukemia", "leukaemia", "acute myeloid leukemia", "aml",
                  "acute lymphoblastic leukemia",
                  "chronic lymphocytic leukemia", "cll",
                  "chronic myeloid leukemia", "cml", "myelodysplastic",
                  "myeloproliferative"),
        epmc_terms=("acute myeloid leukemia", "leukemia"),
        ctgov_condition="leukemia",
        topic_hints=("leukemia", "acute myeloid leukemia",
                     "acute lymphocytic leukemia", "chronic myeloid leukemia",
                     "chronic lymphocytic leukemia", "myelodysplastic syndromes"),
    ),
    CancerType(
        key="lymphoma", label="Lymphoma",
        synonyms=("lymphoma", "hodgkin", "non-hodgkin", "non hodgkin",
                  "diffuse large b-cell", "dlbcl", "follicular lymphoma",
                  "mantle cell lymphoma", "cutaneous t-cell lymphoma"),
        epmc_terms=("lymphoma", "hodgkin disease"),
        ctgov_condition="lymphoma",
        topic_hints=("lymphoma", "hodgkin disease", "non-hodgkin lymphoma"),
    ),
    CancerType(
        key="pancreatic", label="Pancreatic cancer",
        synonyms=("pancreatic cancer", "pancreatic neoplasms", "pancreatic carcinoma",
                  "pancreatic ductal adenocarcinoma", "pdac"),
        epmc_terms=("pancreatic cancer", "pancreatic neoplasms"),
        ctgov_condition="pancreatic cancer",
        topic_hints=("pancreatic cancer",),
    ),
    CancerType(
        key="melanoma", label="Melanoma and skin cancer",
        synonyms=("melanoma", "skin cancer", "cutaneous melanoma",
                  "basal cell carcinoma", "merkel cell"),
        epmc_terms=("melanoma", "skin neoplasms"),
        ctgov_condition="melanoma",
        topic_hints=("melanoma", "skin cancer"),
    ),
    CancerType(
        key="ovarian", label="Ovarian and gynaecologic cancer",
        synonyms=("ovarian cancer", "ovarian neoplasms", "ovarian carcinoma",
                  "fallopian tube cancer", "primary peritoneal",
                  "endometrial cancer", "uterine cancer", "cervical cancer",
                  "vulvar cancer", "gestational trophoblastic"),
        epmc_terms=("ovarian cancer", "endometrial cancer", "cervical cancer"),
        ctgov_condition="ovarian cancer",
        topic_hints=("ovarian cancer", "cervical cancer", "uterine cancer",
                     "endometrial cancer", "vaginal cancer", "vulvar cancer"),
    ),
    CancerType(
        key="brain", label="Brain and CNS tumours",
        synonyms=("glioblastoma", "glioma", "brain tumor", "brain tumour",
                  "brain neoplasms", "astrocytoma", "medulloblastoma",
                  "meningioma", "ependymoma", "cns lymphoma", "neuroblastoma"),
        epmc_terms=("glioblastoma", "brain neoplasms"),
        ctgov_condition="brain tumor",
        topic_hints=("brain tumors", "childhood brain tumors", "neuroblastoma"),
    ),
    CancerType(
        key="gastric", label="Gastric and oesophageal cancer",
        synonyms=("gastric cancer", "stomach cancer", "stomach neoplasms",
                  "gastric carcinoma", "esophageal cancer", "oesophageal cancer",
                  "esophageal neoplasms", "gastroesophageal junction"),
        epmc_terms=("gastric cancer", "esophageal cancer"),
        ctgov_condition="gastric cancer",
        topic_hints=("stomach cancer", "esophageal cancer"),
    ),
    CancerType(
        key="liver", label="Liver and biliary cancer",
        synonyms=("hepatocellular carcinoma", "liver cancer",
                  "liver neoplasms", "cholangiocarcinoma", "biliary tract cancer",
                  "gallbladder cancer"),
        epmc_terms=("hepatocellular carcinoma", "liver neoplasms"),
        ctgov_condition="liver cancer",
        topic_hints=("liver cancer", "bile duct cancer", "gallbladder cancer"),
    ),
    CancerType(
        key="genitourinary", label="Kidney and bladder cancer",
        synonyms=("renal cell carcinoma", "kidney cancer",
                  "kidney neoplasms", "bladder cancer", "urothelial carcinoma",
                  "urinary bladder neoplasms", "testicular cancer",
                  "penile cancer", "wilms tumor"),
        epmc_terms=("renal cell carcinoma", "urinary bladder neoplasms"),
        ctgov_condition="kidney cancer",
        topic_hints=("kidney cancer", "bladder cancer", "testicular cancer",
                     "wilms tumor"),
    ),
    CancerType(
        key="head_and_neck", label="Head and neck cancer",
        synonyms=("head and neck cancer", "head and neck squamous",
                  "hnscc", "oral cancer", "oropharyngeal", "laryngeal cancer",
                  "nasopharyngeal carcinoma", "thyroid cancer",
                  "salivary gland cancer", "hypopharyngeal"),
        epmc_terms=("head and neck neoplasms", "thyroid cancer"),
        ctgov_condition="head and neck cancer",
        topic_hints=("head and neck cancer", "oral cancer", "throat cancer",
                     "thyroid cancer"),
    ),
    CancerType(
        key="myeloma", label="Multiple myeloma",
        synonyms=("multiple myeloma", "plasma cell myeloma", "plasmacytoma",
                  "monoclonal gammopathy"),
        epmc_terms=("multiple myeloma",),
        ctgov_condition="multiple myeloma",
        topic_hints=("multiple myeloma",),
    ),
    CancerType(
        key="sarcoma", label="Sarcoma and bone cancer",
        synonyms=("sarcoma", "osteosarcoma", "ewing sarcoma",
                  "soft tissue sarcoma", "gastrointestinal stromal tumor",
                  "rhabdomyosarcoma", "chondrosarcoma", "bone cancer"),
        epmc_terms=("sarcoma", "osteosarcoma"),
        ctgov_condition="sarcoma",
        topic_hints=("soft tissue sarcoma", "bone cancer", "osteosarcoma"),
    ),
)

BY_KEY: dict[str, CancerType] = {c.key: c for c in CANCER_TYPES}

# The label used when no registry type is named. Reported as its own row.
GENERAL_KEY = "general"
GENERAL_LABEL = "General oncology (no single cancer type)"

# Terms that make a document oncology-relevant without naming one disease.
# Used to keep a general document (a chemotherapy label, a staging article) and
# to reject a non-oncology one.
ONCOLOGY_TERMS: tuple[str, ...] = (
    "cancer", "carcinoma", "tumor", "tumour", "neoplasm", "neoplasia",
    "oncology", "oncologic", "oncological", "malignancy", "malignant",
    "metastasis", "metastatic", "chemotherapy", "chemotherapeutic",
    "radiotherapy", "radiation therapy", "immunotherapy",
    "checkpoint inhibitor", "antineoplastic", "leukemia", "leukaemia",
    "lymphoma", "myeloma", "sarcoma", "melanoma", "adenocarcinoma",
    "glioma", "glioblastoma", "her2", "egfr", "braf", "pd-l1", "brca",
    "kras", "palliative care", "cancer survivor", "tumorigenesis",
)


def _word_pattern(phrase: str) -> re.Pattern[str]:
    """Word-boundary pattern for a phrase, tolerant of hyphen/space variation.

    Space and hyphen are both written as "one or more of either", because the
    same disease is spelled "non-small cell", "non small cell" and
    "non-small-cell" across the five sources. Note that `re.escape` leaves a
    space UNescaped on Python 3.7+, so the substitution is on the raw
    characters, not on backslash-space - getting that wrong silently turns
    every multi-word synonym into a pattern that never matches.
    """
    parts = re.split(r"[\s\-]+", phrase.strip())
    body = r"[\s\-]+".join(re.escape(p) for p in parts if p)
    return re.compile(rf"(?<![A-Za-z0-9]){body}(?![A-Za-z0-9])", re.IGNORECASE)


_SYNONYM_PATTERNS: tuple[tuple[str, tuple[re.Pattern[str], ...]], ...] = tuple(
    (c.key, tuple(_word_pattern(s) for s in c.synonyms)) for c in CANCER_TYPES
)
_ONCOLOGY_PATTERNS: tuple[re.Pattern[str], ...] = tuple(
    _word_pattern(t) for t in ONCOLOGY_TERMS
)


def classify_cancer_type(*texts: str) -> str:
    """Return the registry key the texts most clearly name, or "general".

    Evidence is the number of DISTINCT matching synonyms, so an article whose
    title and keywords both say "glioblastoma" does not win on repetition
    alone. Ties go to registry order, so the result is deterministic.
    """
    blob = " \n ".join(t for t in texts if t)
    if not blob.strip():
        return GENERAL_KEY
    best_key, best_score = GENERAL_KEY, 0
    for key, patterns in _SYNONYM_PATTERNS:
        score = sum(1 for p in patterns if p.search(blob))
        if score > best_score:
            best_key, best_score = key, score
    return best_key


def cancer_keys_in(*texts: str) -> set[str]:
    """Every registry cancer type the texts name at least once (display-time scope check only)."""
    blob = " \n ".join(t for t in texts if t)
    return {key for key, patterns in _SYNONYM_PATTERNS if any(p.search(blob) for p in patterns)}


def is_oncology_text(*texts: str) -> bool:
    """True when the text is about cancer at all.

    The quality bar for the corpus: every document must be oncology. A document
    that names no cancer type AND no oncology term is rejected rather than
    filed under "general".

    Naming a registry cancer type counts on its own, so a text whose only
    oncology word is a specific disease the generic list happens not to carry
    ("osteosarcoma of the femur") is not thrown away over a vocabulary gap.
    """
    blob = " \n ".join(t for t in texts if t)
    if any(p.search(blob) for p in _ONCOLOGY_PATTERNS):
        return True
    return classify_cancer_type(blob) != GENERAL_KEY


def cancer_label(key: str) -> str:
    return GENERAL_LABEL if key == GENERAL_KEY else BY_KEY[key].label


# Exported so a fetcher can count DISTINCT oncology terms in a text rather than
# only ask the yes/no question `is_oncology_text` answers. The MedlinePlus
# fetcher needs the count: its search engine returns loosely related topics, and
# "names cancer four different ways" separates a cancer document from a
# side-effect topic that mentions it once.
ONCOLOGY_TERM_PATTERNS: tuple[re.Pattern[str], ...] = _ONCOLOGY_PATTERNS
