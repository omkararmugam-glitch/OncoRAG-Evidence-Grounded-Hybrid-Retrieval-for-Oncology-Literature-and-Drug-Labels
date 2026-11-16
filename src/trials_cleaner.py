"""
ClinicalTrials.gov API v2 study records -> clean markdown.

A trial registry record is a different kind of document from everything else in
this corpus, and the difference matters for how it is written out.

A PDQ summary and a research article are PROSE: they state findings. A registry
record is a FORM: it states what a study was set up to do, who it was willing to
enrol, and what it intended to measure. Nothing in it is a finding, and almost
nothing in it is a recommendation - but an eligibility criteria list reads
exactly like advice if it is quoted without its frame ("Age >= 18 years,
histologically confirmed breast cancer, ECOG 0-1" looks like a checklist a
reader could apply to themselves).

So three things are deliberate here:

1. THE RECORD'S OWN FRAME IS KEPT IN THE TEXT. The eligibility section is
   written under a heading that says these are the criteria the record LISTS,
   and the provenance stanza says the document is a registry record and not
   clinical guidance. The safety rules in llm_provider.py then forbid phrasing
   it as "you qualify" / "you may be eligible". Both layers exist because
   neither is sufficient: a prompt rule can be argued with, and a heading can
   be ignored.

2. STATUS IS INDEXED, NOT JUST STORED. "Recruiting", "Terminated" and
   "Completed" change what the record means, and a terminated trial quoted as
   though it were ongoing is a real error. Status and phase go in the body
   where a retrieval can find them, not only in the header.

3. RESULTS ARE NOT INCLUDED. The API can return a resultsSection for some
   studies. It is excluded: a registry results table is numbers without the
   analysis that makes them interpretable, and this corpus has a literature
   tier for findings. Reported in the limitations.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

_WS_RE = re.compile(r"[ \t\u00a0]+")
# The API escapes markdown-ish characters in free text: "Age \\>=18 years",
# "50 mg/m\\^2". Left in place these reach the index as literal backslashes, so
# a BM25 query for "mg/m2" misses and the LLM is shown "m\\^2" to copy into an
# answer. The caret matters most: every body-surface-area dose in the registry
# carries one.
_ESCAPED_RE = re.compile(r"\\([<>*_\[\]#^~`\\])")


class TrialParseError(ValueError):
    """The record is unusable. Caller logs and skips."""


@dataclass
class TrialRecord:
    """One cleaned registry record."""

    nct_id: str
    title: str
    official_title: str
    status: str
    phases: tuple[str, ...]
    study_type: str
    conditions: tuple[str, ...]
    keywords: tuple[str, ...]
    brief_summary: str
    detailed_description: str
    interventions: list[str] = field(default_factory=list)
    arm_groups: list[str] = field(default_factory=list)
    eligibility: str = ""
    sex: str = ""
    minimum_age: str = ""
    maximum_age: str = ""
    healthy_volunteers: bool = False
    primary_outcomes: list[str] = field(default_factory=list)
    secondary_outcomes: list[str] = field(default_factory=list)
    enrollment: str = ""
    start_date: str = ""
    completion_date: str = ""
    sponsor: str = ""
    allocation: str = ""
    masking: str = ""
    primary_purpose: str = ""


def _clean(text: str | None) -> str:
    if not text:
        return ""
    cleaned = _ESCAPED_RE.sub(r"\1", text)
    cleaned = cleaned.replace("\r\n", "\n").replace("\r", "\n")
    cleaned = _WS_RE.sub(" ", cleaned)
    cleaned = re.sub(r"\n{3,}", "\n\n", cleaned)
    return cleaned.strip()


def _humanise(token: str) -> str:
    """"ACTIVE_NOT_RECRUITING" -> "Active, not recruiting"."""
    if not token:
        return ""
    words = token.replace("_", " ").strip().lower()
    return words[:1].upper() + words[1:]


def _bullets(lines: list[str]) -> str:
    return "\n".join(f"- {line}" for line in lines if line)


def parse_study(study: dict[str, Any]) -> TrialRecord:
    """Pull the fields this corpus indexes out of one API v2 study object."""
    protocol = study.get("protocolSection") or {}
    if not protocol:
        raise TrialParseError("no protocolSection")

    identification = protocol.get("identificationModule") or {}
    nct_id = (identification.get("nctId") or "").strip()
    if not nct_id:
        raise TrialParseError("no nctId")

    title = _clean(identification.get("briefTitle"))
    official = _clean(identification.get("officialTitle"))
    if not title and not official:
        raise TrialParseError(f"{nct_id}: no title")

    status_module = protocol.get("statusModule") or {}
    design = protocol.get("designModule") or {}
    description = protocol.get("descriptionModule") or {}
    conditions_module = protocol.get("conditionsModule") or {}
    arms = protocol.get("armsInterventionsModule") or {}
    outcomes = protocol.get("outcomesModule") or {}
    eligibility_module = protocol.get("eligibilityModule") or {}
    sponsors = protocol.get("sponsorCollaboratorsModule") or {}

    design_info = design.get("designInfo") or {}
    enrollment_info = design.get("enrollmentInfo") or {}

    interventions: list[str] = []
    for intervention in arms.get("interventions") or []:
        kind = _humanise(intervention.get("type") or "")
        name = _clean(intervention.get("name"))
        detail = _clean(intervention.get("description"))
        if not name:
            continue
        line = f"{kind}: {name}" if kind else name
        if detail:
            line += f" - {detail}"
        interventions.append(line)

    arm_groups: list[str] = []
    for arm in arms.get("armGroups") or []:
        label = _clean(arm.get("label"))
        kind = _humanise(arm.get("type") or "")
        detail = _clean(arm.get("description"))
        if not label:
            continue
        line = f"{label} ({kind})" if kind else label
        if detail:
            line += f": {detail}"
        arm_groups.append(line)

    def outcome_lines(key: str) -> list[str]:
        out: list[str] = []
        for outcome in outcomes.get(key) or []:
            measure = _clean(outcome.get("measure"))
            if not measure:
                continue
            detail = _clean(outcome.get("description"))
            window = _clean(outcome.get("timeFrame"))
            line = measure
            if detail:
                line += f" - {detail}"
            if window:
                line += f" (time frame: {window})"
            out.append(line)
        return out

    return TrialRecord(
        nct_id=nct_id,
        title=title or official,
        official_title=official,
        status=_humanise(status_module.get("overallStatus") or ""),
        phases=tuple(_humanise(p) for p in (design.get("phases") or [])),
        study_type=_humanise(design.get("studyType") or ""),
        conditions=tuple(
            _clean(c) for c in (conditions_module.get("conditions") or []) if _clean(c)
        ),
        keywords=tuple(
            _clean(k) for k in (conditions_module.get("keywords") or []) if _clean(k)
        ),
        brief_summary=_clean(description.get("briefSummary")),
        detailed_description=_clean(description.get("detailedDescription")),
        interventions=interventions,
        arm_groups=arm_groups,
        eligibility=_clean(eligibility_module.get("eligibilityCriteria")),
        sex=_humanise(eligibility_module.get("sex") or ""),
        minimum_age=_clean(eligibility_module.get("minimumAge")),
        maximum_age=_clean(eligibility_module.get("maximumAge")),
        healthy_volunteers=bool(eligibility_module.get("healthyVolunteers")),
        primary_outcomes=outcome_lines("primaryOutcomes"),
        secondary_outcomes=outcome_lines("secondaryOutcomes"),
        enrollment=(
            f"{enrollment_info.get('count')} ({_humanise(enrollment_info.get('type') or '')})"
            if enrollment_info.get("count") is not None else ""
        ),
        start_date=_clean((status_module.get("startDateStruct") or {}).get("date")),
        completion_date=_clean(
            (status_module.get("completionDateStruct") or {}).get("date")
        ),
        sponsor=_clean(((sponsors.get("leadSponsor") or {}).get("name"))),
        allocation=_humanise(design_info.get("allocation") or ""),
        masking=_humanise((design_info.get("maskingInfo") or {}).get("masking") or ""),
        primary_purpose=_humanise(design_info.get("primaryPurpose") or ""),
    )


def _format_eligibility(raw: str) -> str:
    """Keep the record's inclusion/exclusion structure as markdown.

    The API delivers one string with "Inclusion Criteria:" / "Exclusion
    Criteria:" headings and "* " bullets. Those headings are load-bearing - an
    exclusion criterion quoted as an inclusion criterion inverts the meaning -
    so they are promoted to bold run-ins rather than flattened into prose.
    """
    if not raw:
        return ""
    out: list[str] = []
    for line in raw.split("\n"):
        stripped = line.strip()
        if not stripped:
            continue
        heading = re.match(
            r"^(inclusion criteria|exclusion criteria|key inclusion criteria|"
            r"key exclusion criteria)\s*:?\s*$",
            stripped, re.IGNORECASE,
        )
        if heading:
            out.append("")
            out.append(f"**{stripped.rstrip(':').title()}:**")
            out.append("")
            continue
        if stripped.startswith(("*", "-", "\u2022")):
            out.append("- " + stripped.lstrip("*-\u2022 ").strip())
        else:
            out.append(stripped)
    return "\n".join(out).strip()


def to_markdown_document(record: TrialRecord, max_words: int = 1800) -> str:
    """Render one registry record as a corpus document."""
    from .corpus_fetch import provenance_header, truncate_words

    url = f"https://clinicaltrials.gov/study/{record.nct_id}"
    descriptors = [d for d in (record.study_type, "/".join(record.phases)) if d]
    header_lines = [
        "ClinicalTrials.gov study registry record (U.S. National Library of "
        "Medicine). Public domain (U.S. Government work).",
        f"Registry identifier: {record.nct_id}",
        f"Record status: {record.status or 'not stated'}"
        + (f"; {', '.join(descriptors)}" if descriptors else ""),
    ]
    if record.sponsor:
        header_lines.append(f"Lead sponsor: {record.sponsor}")
    header_lines.append(
        "This is a record of what a study was registered to do. It is NOT "
        "clinical guidance, NOT a finding, and the eligibility criteria below "
        "are the criteria the record lists for that study - not an assessment "
        "of any reader. Not medical advice."
    )

    blocks: list[str] = []

    status_lines = [f"Overall status: {record.status or 'not stated'}."]
    if record.study_type:
        status_lines.append(f"Study type: {record.study_type}.")
    if record.phases:
        # The registry's enum is literally "PHASE1", so prefixing it with
        # "Phase: " printed the word twice - "Phase: Phase1", 855 times across
        # this tier. Cosmetic, but it is text a reader sees inside a cited
        # passage, so it belongs in the cleaner rather than in a display rule.
        phases = ", ".join(
            re.sub(r"^phase\s*", "", phase, flags=re.IGNORECASE) or phase
            for phase in record.phases
        )
        status_lines.append(f"Phase: {phases}.")
    if record.primary_purpose:
        status_lines.append(f"Primary purpose: {record.primary_purpose}.")
    if record.allocation:
        status_lines.append(f"Allocation: {record.allocation}.")
    if record.masking:
        status_lines.append(f"Masking: {record.masking}.")
    if record.enrollment:
        status_lines.append(f"Enrollment: {record.enrollment}.")
    if record.start_date:
        status_lines.append(f"Start date: {record.start_date}.")
    if record.completion_date:
        status_lines.append(f"Completion date: {record.completion_date}.")
    blocks.append("## Study Status and Design\n\n" + " ".join(status_lines))

    if record.conditions or record.keywords:
        lines = []
        if record.conditions:
            lines.append(
                "The record lists these conditions: " + "; ".join(record.conditions) + "."
            )
        if record.keywords:
            lines.append("Registry keywords: " + "; ".join(record.keywords) + ".")
        blocks.append("## Conditions\n\n" + " ".join(lines))

    if record.brief_summary or record.detailed_description:
        summary = record.brief_summary
        if record.detailed_description:
            summary = (summary + "\n\n" + record.detailed_description).strip()
        blocks.append("## Study Summary\n\n" + summary)

    if record.interventions or record.arm_groups:
        parts = []
        if record.interventions:
            parts.append(
                "The record lists these interventions:\n\n" + _bullets(record.interventions)
            )
        if record.arm_groups:
            parts.append("Study arms:\n\n" + _bullets(record.arm_groups))
        blocks.append("## Interventions\n\n" + "\n\n".join(parts))

    if record.eligibility or record.sex or record.minimum_age:
        parts = []
        demographic = []
        if record.sex:
            demographic.append(f"eligible sex {record.sex.lower()}")
        if record.minimum_age:
            demographic.append(f"minimum age {record.minimum_age}")
        if record.maximum_age:
            demographic.append(f"maximum age {record.maximum_age}")
        demographic.append(
            "healthy volunteers accepted" if record.healthy_volunteers
            else "healthy volunteers not accepted"
        )
        parts.append(
            "The record lists the following eligibility criteria for this study ("
            + ", ".join(demographic) + ")."
        )
        if record.eligibility:
            parts.append(_format_eligibility(record.eligibility))
        blocks.append("## Eligibility Criteria\n\n" + "\n\n".join(parts))

    if record.primary_outcomes or record.secondary_outcomes:
        parts = []
        if record.primary_outcomes:
            parts.append(
                "Primary outcome measures the record lists:\n\n"
                + _bullets(record.primary_outcomes)
            )
        if record.secondary_outcomes:
            parts.append(
                "Secondary outcome measures the record lists:\n\n"
                + _bullets(record.secondary_outcomes[:12])
            )
        blocks.append("## Outcome Measures\n\n" + "\n\n".join(parts))

    body, truncated = truncate_words("\n\n".join(blocks), max_words)
    if truncated:
        header_lines.append(f"Trimmed to ~{max_words} words.")

    title = record.title
    if record.nct_id not in title:
        title = f"{title} ({record.nct_id})"
    markdown = provenance_header(title, url, header_lines) + "\n" + body
    markdown = re.sub(r"\n{3,}", "\n\n", markdown).rstrip() + "\n"
    # Registry text arrives with HTML entities left encoded (`\&gt;18`, `&#34;`).
    from .corpus_repair import repair_markdown

    return repair_markdown(markdown)
