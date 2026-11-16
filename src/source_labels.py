"""
One place that turns a document's SOURCE TYPE into the words a reader sees.

The label always comes from document metadata (the manifest's `source_type`),
never from the tier folder, because one tier mixes several kinds of source:
`clinical_reference` holds both NCI PDQ summaries and FDA drug labels, so a fixed
tier heading calls a DailyMed label "PDQ". Where a document has no recorded
source type the label is derived from its id and tier by `infer_source_type`, which
is a stated fallback and not a guess about content.
"""

from __future__ import annotations

SOURCE_TYPE_LABELS: dict[str, str] = {
    "fda_label": "FDA drug label",
    "pdq": "NCI PDQ",
    "nci_non_pdq": "NCI non-PDQ page",
    "medlineplus": "MedlinePlus",
    "clinical_trial_record": "ClinicalTrials.gov record",
    "research_article": "Europe PMC article",
    "wikipedia": "Wikipedia",
}


def infer_source_type(document_id: str, tier: str) -> str | None:
    """Fallback when the manifest recorded no source type. Id- and tier-based only."""
    name = document_id.rsplit("/", 1)[-1]
    if tier == "clinical_reference":
        if name.startswith("label_"):
            return "fda_label"
        if name.startswith("pdq_"):
            return "pdq"
        return "pdq"          # the original hand-picked clinical reference pages are PDQ
    if tier == "patient_facing":
        if name.startswith("mplus_"):
            return "medlineplus"
        return "pdq" if name.startswith("pdq_") else "nci_non_pdq"
    if tier == "clinical_trials":
        return "clinical_trial_record"
    if tier == "research_literature":
        return "research_article"
    if tier == "wikipedia_general":
        return "wikipedia"
    return None


def source_label(source_type: str | None, document_id: str = "", tier: str = "") -> str:
    """Reader-facing label, from metadata first and the documented fallback second."""
    kind = source_type or infer_source_type(document_id, tier)
    return SOURCE_TYPE_LABELS.get(kind or "", "source document")
