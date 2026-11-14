"""
A bounded, deterministic correction loop around answer generation.

WHAT THIS IS, AND WHAT IT DELIBERATELY IS NOT
---------------------------------------------
It is a fixed pipeline: verify, classify each failure, apply the one repair
that matches, re-verify, stop. Two rounds maximum and one re-retrieval
maximum, counted per answer.

It is NOT an agent. There is no tool selection, no open-ended reasoning, no
follow-up question generation and no memory between questions. Every branch
below is chosen by code from the verifier's structured output, and the model is
only ever asked to rewrite a named section using a named set of blocks.

THE DIVISION OF LABOUR THAT MAKES THIS SAFE. The model may be told what to
fix; it may never be the judge of whether it was fixed. After every repair the
SAME verifier runs again, in code. A loop that asked a model "is this better
now?" would converge on answers that sound better, which is the failure mode
this is built to prevent rather than a smaller version of it.

WHY SECTION-LEVEL. Regenerating a whole answer to repair one sentence puts the
sections that were already correct back at risk: the second draft is a new
sample, and nothing holds the good parts still. So only failing sections are
regenerated, and a section that passed is copied through untouched.

WHAT A REPAIR MAY NOT DO. It may not change or drop a number, unit, drug name,
gene symbol or stage that the cited source supports - that is a correction
making the answer worse, and the measurement for it is the false-correction
rate in Part 5. It may not invent a fact to close a gap: when the corpus has
nothing, the answer says so.

A REFUSAL IS NEVER CORRECTED. If the gate refused, or the model refused, the
loop does not run. "Correcting" a refusal into an answer would turn the one
behaviour this project has measured most carefully into a bug.
"""

from __future__ import annotations

import re
import time
from dataclasses import dataclass, field
from typing import Any, Callable, Protocol

from .answer_verifier import (
    Finding,
    VerificationReport,
    split_sentences,
    verify_answer,
)
from .context_builder import ContextBlock
from .logging_config import get_logger

logger = get_logger(__name__)

# Budget, per answer. Hard limits, not defaults to be tuned upward: the point
# of a bounded loop is that its cost is knowable before it runs.
MAX_ROUNDS = 2
MAX_RETRIEVALS = 1

# What a section is replaced with when nothing could verify it. Fixed wording,
# because a reader needs to recognise it as the system's own statement rather
# than as something the documentation says.
WITHHELD_SECTION_TEXT = (
    "The documentation does not contain enough information to support this "
    "part of the answer."
)

CLAIM_NOT_SUPPORTED = (
    "This statement is not supported by the documentation."
)

OUTCOMES = (
    "passed",              # verified on the first pass
    "corrected",           # repaired, and the repaired answer verifies
    "partially_withheld",  # some sections verified, others replaced
    "withheld",            # nothing verified
    "skipped_no_quota",    # no budget for the extra calls
    "skipped_refusal",     # a refusal is never corrected
    "skipped_disabled",    # SELF_CORRECTION=false
)

REPAIRS = ("citation_fix", "regenerated", "re_retrieved", "withheld")

# Tokens whose loss or alteration is a correction making the answer worse.
# Checked before and after every repair, per invariant 5.
# CASE-SENSITIVE, deliberately. A gene or biomarker symbol is uppercase by
# definition - which is why the verifier's entity check is case-sensitive
# too - and with re.IGNORECASE the symbol branch matched "and", "is" and
# "the". Every rewrite then looked like it dropped a protected token, so
# every repair was rejected and the loop escalated to withholding: a guard
# that forbids all corrections is an off switch wearing a guard's name.
_PROTECTED_RE = re.compile(
    r"\d+(?:\.\d+)?\s*(?:mg/m2|mg/kg|mg/mL|mg|mcg|µg|g|kg|mL|Gy|cGy|IU|%)"
    r"|\b(?:[A-Z][A-Za-z]*\d+[A-Za-z\d]*|[A-Z]{2,6})\b"
    r"|\b[Ss]tage\s+(?:0|I{1,3}V?|IV)(?:[A-C])?\b"
)


class Provider(Protocol):
    def generate(self, system_prompt: str, user_prompt: str) -> Any: ...


@dataclass
class Correction:
    """One repair, recorded whether or not it worked.

    `before_text` and `after_text` are the whole section, not the sentence,
    because the false-correction measurement in Part 5 compares them to find a
    supported number that changed - and a sentence-level diff would miss a
    number that moved to a different sentence.
    """

    section: str
    failed_check: str
    claim: str
    repair: str
    before_text: str
    after_text: str
    detail: str = ""
    succeeded: bool = False


@dataclass
class CorrectionResult:
    outcome: str
    text: str
    rounds_used: int = 0
    retrieval_used: bool = False
    corrections: list[Correction] = field(default_factory=list)
    llm_calls: int = 0
    latency_ms: float = 0.0
    final_report: VerificationReport | None = None
    withheld_sections: list[str] = field(default_factory=list)
    protected_token_violations: list[str] = field(default_factory=list)
    # Enforced closing lines a correction removed and code put back.
    disclaimers_restored: list[str] = field(default_factory=list)

    def summary(self) -> dict:
        return {
            "outcome": self.outcome,
            "rounds_used": self.rounds_used,
            "retrieval_used": self.retrieval_used,
            "llm_calls": self.llm_calls,
            "latency_ms": round(self.latency_ms, 1),
            "withheld_sections": list(self.withheld_sections),
            "protected_token_violations": list(self.protected_token_violations),
            "disclaimers_restored": list(self.disclaimers_restored),
            "corrections": [
                {
                    "section": c.section,
                    "failed_check": c.failed_check,
                    "claim": c.claim[:300],
                    "repair": c.repair,
                    "before_text": c.before_text[:1200],
                    "after_text": c.after_text[:1200],
                    "detail": c.detail,
                    "succeeded": c.succeeded,
                }
                for c in self.corrections
            ],
            "by_repair": {
                repair: sum(1 for c in self.corrections if c.repair == repair)
                for repair in REPAIRS
            },
        }


# --------------------------------------------------------------------------
# Splitting an answer into sections that can be repaired independently
# --------------------------------------------------------------------------
@dataclass
class Section:
    heading: str          # "" for text before the first heading
    marker: str           # the heading line as written, for reassembly
    body: str

    @property
    def is_sources(self) -> bool:
        return self.heading.strip().lower().startswith("sources")


_HEADING_RE = re.compile(r"^(#{1,4})\s+(.+?)\s*$")


def split_sections(answer: str) -> list[Section]:
    """Split on markdown headings, keeping the heading lines verbatim.

    Reassembly has to be byte-exact for the sections that are not touched,
    which is why the heading line is stored as written rather than rebuilt
    from its text.
    """
    sections: list[Section] = []
    marker = ""
    heading = ""
    body: list[str] = []
    for line in answer.splitlines():
        match = _HEADING_RE.match(line.strip())
        if match:
            if heading or body:
                sections.append(Section(heading, marker, "\n".join(body).strip("\n")))
            marker = line
            heading = match.group(2)
            body = []
        else:
            body.append(line)
    if heading or body:
        sections.append(Section(heading, marker, "\n".join(body).strip("\n")))
    return sections


def join_sections(sections: list[Section]) -> str:
    parts: list[str] = []
    for section in sections:
        if section.marker:
            parts.append(section.marker)
            parts.append("")
        if section.body:
            parts.append(section.body)
            parts.append("")
    return "\n".join(parts).strip() + "\n"


def section_of(sentence_text: str, sections: list[Section]) -> int:
    """Index of the section containing this sentence, or -1.

    Matched on containment of the sentence's own text rather than on the
    verifier's `section` field, because the verifier records the heading it
    last saw and a bold sub-heading inside a section would make the two
    disagree.
    """
    needle = re.sub(r"\s+", " ", sentence_text).strip()
    for index, section in enumerate(sections):
        if needle and needle in re.sub(r"\s+", " ", section.body):
            return index
    return -1


# --------------------------------------------------------------------------
# Repair (a): fix a citation in code
# --------------------------------------------------------------------------
def supporting_blocks(finding: Finding, blocks: list[ContextBlock]) -> list[int]:
    """Block numbers whose text contains the finding's token.

    Title and section are searched as well as the body, because a citation
    points at a block and the model is shown all three.
    """
    token = finding.token
    if not token:
        return []
    found: list[int] = []
    for block in blocks:
        haystack = f"{block.title}\n{block.section}\n{block.text}"
        if finding.check == "entity":
            # Case-sensitive for symbols, as the verifier is.
            present = token in haystack
        else:
            present = re.search(re.escape(token).replace(r"\ ", r"\s*"),
                                haystack) is not None
        if present:
            found.append(block.number)
    return found


def add_citation(section_body: str, sentence: str, numbers: list[int]) -> str:
    """Add the supporting citation to a sentence, in code.

    ADDS rather than replaces. Removing the existing citation could drop a
    correct attribution - the sentence may make two claims, one supported by
    each block - and adding one can only widen the evidence a reader is
    pointed at. That keeps the repair inside invariant 5.
    """
    if not numbers:
        return section_body
    own = {int(n) for n in re.findall(r"\[(\d+)\]", sentence)}
    # Markers an EARLIER fix already attached after this sentence. Two
    # findings can name the same sentence; the second call still holds the
    # original sentence text, and without this it appended the same citations
    # again: "[1][2][3][1][2][3]".
    position = section_body.find(sentence)
    trailing = ""
    if position >= 0:
        trailing = re.match(
            r"(?:\[\d+\])*", section_body[position + len(sentence):]).group(0)
    attached = {int(n) for n in re.findall(r"\[(\d+)\]", trailing)}
    missing = [n for n in numbers if n not in own | attached]
    if not missing:
        return section_body
    addition = "".join(f"[{n}]" for n in sorted(missing))
    if trailing:
        # Extend the run an earlier fix started, where it stands.
        cut = position + len(sentence) + len(trailing)
        return section_body[:cut] + addition + section_body[cut:]
    # Place the new marker next to the sentence's existing markers when it has
    # any, and at the end of the sentence when it has none.
    if own:
        repaired = re.sub(r"(\[\d+\](?:\[\d+\])*)", r"\1" + addition, sentence,
                          count=1)
    else:
        repaired = re.sub(r"\s*([.!?])\s*$", addition + r"\1", sentence, count=1)
        if repaired == sentence:
            repaired = sentence + addition
    return section_body.replace(sentence, repaired, 1)


# --------------------------------------------------------------------------
# Protected tokens: invariant 5
# --------------------------------------------------------------------------
def protected_tokens(text: str) -> set[str]:
    return {
        re.sub(r"\s+", " ", m.group(0)).strip().lower()
        for m in _PROTECTED_RE.finditer(text)
    }


def supported_protected_tokens(text: str, blocks: list[ContextBlock]) -> set[str]:
    """Protected tokens in `text` that the blocks actually support.

    Only SUPPORTED tokens are protected. A number the model invented is
    exactly what a repair is meant to remove, so protecting it would forbid
    the correction from doing its job.
    """
    haystack = "\n".join(
        f"{b.title}\n{b.section}\n{b.text}" for b in blocks
    ).lower()
    supported: set[str] = set()
    for token in protected_tokens(text):
        flexible = re.escape(token).replace(r"\ ", r"\s*")
        if re.search(flexible, haystack):
            supported.add(token)
    return supported


def lost_supported_tokens(
    before: str, after: str, blocks: list[ContextBlock]
) -> list[str]:
    """Supported protected tokens present before a repair and gone after it."""
    before_supported = supported_protected_tokens(before, blocks)
    after_tokens = protected_tokens(after)
    return sorted(before_supported - after_tokens)


# --------------------------------------------------------------------------
# The section-repair prompt
# --------------------------------------------------------------------------
# Composed from the SAME rule blocks the normal prompts use, imported rather
# than restated. A repair prompt that wrote its own safety rules would be a
# second, quietly divergent copy of the contract - and the one place a weaker
# rule would never be noticed is the path that only runs when something has
# already gone wrong.
def build_repair_prompt(
    question: str,
    heading: str,
    section_body: str,
    context_text: str,
    failures: list[Finding],
    must_keep: list[str] | None = None,
) -> tuple[str, str]:
    from .llm_provider import (
        ONCOLOGY_SAFETY_RULES,
        _GROUNDING_RULES,
        _REPORTING_RULES,
    )

    unsupported = []
    for finding in failures:
        where = (", ".join(f"[{n}]" for n in finding.cited)
                 if finding.cited else "no citation")
        unsupported.append(
            f"- {finding.token!r} ({finding.check}, cited {where}): "
            f"{finding.detail}"
        )

    system = f"""You are DomainRAG, repairing ONE SECTION of an answer that failed verification.

{_GROUNDING_RULES}

{_REPORTING_RULES}

{ONCOLOGY_SAFETY_RULES}

REPAIR RULES - these are what this task is:
- Rewrite ONLY the section you are given. Do not write other sections, do not
  add headings, do not write a Sources list.
- Use ONLY the numbered blocks provided below. They are the only evidence.
- Every statement must cite the block that supports it.
- KEEP every number, unit, dose, drug name, gene symbol and stage label that
  the blocks support, exactly as the blocks write it. Removing a supported
  value is a failure of this task, not a safe choice.
- REMOVE or RESTATE only the statements listed as unsupported. If a statement
  cannot be supported by these blocks, leave it out - do not soften it, and do
  not replace it with a guess.
- If after removing the unsupported statements the section would say nothing,
  write exactly: {WITHHELD_SECTION_TEXT}
- Do not mention this instruction, the verification, or the repair. Write the
  section as it should have read."""

    keep_block = ""
    if must_keep:
        # A previous attempt at this section dropped these. Naming them is the
        # whole value of the second round: asking again without saying what
        # went wrong is a re-roll, not a correction.
        keep_block = (
            "KEEP THESE EXACTLY - a previous attempt removed them, and they "
            "ARE supported by the blocks below:\n"
            + "\n".join(f"- {token}" for token in must_keep)
            + "\n\n"
        )

    user = f"""QUESTION
{question}

SECTION TO REPAIR
{heading or "(the opening section)"}

THE SECTION AS IT WAS WRITTEN
{section_body}

THESE STATEMENTS COULD NOT BE FOUND IN THE BLOCKS CITED FOR THEM
{chr(10).join(unsupported)}

{keep_block}

THE ONLY EVIDENCE YOU MAY USE
{context_text}

Rewrite the section."""
    return system, user


def _render_blocks(blocks: list[ContextBlock]) -> str:
    """The blocks as the prompt shows them.

    Mirrors `context_builder._block_text`: the display label only, never the
    raw tier key, and the filename rather than the path. The audit measured
    that leak at 97% of answers and found four sources of it; a fifth here
    would be the same defect in a new place.
    """
    from .config import TIER_LABELS

    parts: list[str] = []
    for block in blocks:
        label = TIER_LABELS.get(block.source_tier, block.source_tier)
        url = f"    URL: {block.source_url}\n" if block.source_url else ""
        parts.append(
            f"[{block.number}] SOURCE: {block.title}\n"
            f"    SECTION: {block.section}\n"
            f"    TIER: {label}\n"
            f"{url}"
            f"    CONTENT:\n{block.text.strip()}\n"
        )
    return "\n".join(parts)


# --------------------------------------------------------------------------
# Classification
# --------------------------------------------------------------------------
def classify(
    finding: Finding, blocks: list[ContextBlock]
) -> str:
    """Which repair this failure calls for.

    Order matters and follows Part 1: a citation that can be fixed in code is
    fixed in code, because it costs no call and cannot change the prose. Only
    a claim with no support anywhere earns a re-retrieval.
    """
    if finding.check == "leakage":
        # Not a claim about evidence. Regenerating the section is the only
        # repair, and the prompt forbids the folder names.
        return "regenerated"
    if finding.check == "scope":
        return "regenerated"
    if finding.check == "denial":
        # A denial the context contradicts. The value IS in a block, which is
        # the whole problem, so the block must never be attached as support:
        # the earlier A/B "fixed" a denial by citing the passages where the
        # number appears, for other drugs. Only a rewrite can repair it.
        return "regenerated"
    if finding.severity == "miscited" and supporting_blocks(finding, blocks):
        return "citation_fix"
    if supporting_blocks(finding, blocks):
        return "regenerated"
    return "re_retrieved"


# --------------------------------------------------------------------------
# The loop
# --------------------------------------------------------------------------
def restore_required_lines(
    before: str, after: str, required_lines: tuple[str, ...]
) -> tuple[str, list[str]]:
    """Put back any enforced line a correction removed.

    Invariant 7: safety rules and enforced disclaimers are unchanged by the
    loop. A rewritten section can come back without its closing line, and a
    withheld section takes its line with it; either way the answer as a whole
    must still carry every required line it carried before. Appended at the
    end, which is where the pipeline's own enforcement puts a missing one.

    Only lines that were PRESENT BEFORE are restored. Which lines an answer
    needs is the pipeline's decision, made from the tiers in the context; this
    function's job is only that the loop never subtracts one.
    """
    missing = [line for line in dict.fromkeys(required_lines)
               if line and line in before and line not in after]
    if not missing:
        return after, []
    return after.rstrip() + "\n\n" + "\n".join(missing) + "\n", missing


def correct_answer(
    *,
    question: str,
    answer_text: str,
    blocks: list[ContextBlock],
    provider: Provider,
    support_floor: float = 0.28,
    retrieve: Callable[[str], list[ContextBlock]] | None = None,
    max_rounds: int = MAX_ROUNDS,
    max_retrievals: int = MAX_RETRIEVALS,
    call_budget: int | None = None,
    is_refusal: bool = False,
    required_lines: tuple[str, ...] = (),
) -> CorrectionResult:
    """The loop, then the one guarantee that holds at every exit.

    `_run_loop` has several return points; wrapping it is what makes
    "disclaimers survive" true of all of them rather than of the ones someone
    remembered.
    """
    result = _run_loop(
        question=question, answer_text=answer_text, blocks=blocks,
        provider=provider, support_floor=support_floor, retrieve=retrieve,
        max_rounds=max_rounds, max_retrievals=max_retrievals,
        call_budget=call_budget, is_refusal=is_refusal,
    )
    text, restored = restore_required_lines(
        answer_text, result.text, tuple(required_lines))
    if restored:
        result.text = text
        result.disclaimers_restored = restored
        # Not re-verified: the restored lines are fixed strings the pipeline
        # itself enforces, they carry no number, name or citation for any
        # check to act on, and the loop's working blocks (which a
        # re-retrieval may have extended) are not visible from here.
    return result


def _run_loop(
    *,
    question: str,
    answer_text: str,
    blocks: list[ContextBlock],
    provider: Provider,
    support_floor: float = 0.28,
    retrieve: Callable[[str], list[ContextBlock]] | None = None,
    max_rounds: int = MAX_ROUNDS,
    max_retrievals: int = MAX_RETRIEVALS,
    call_budget: int | None = None,
    is_refusal: bool = False,
) -> CorrectionResult:
    """Verify, repair the sections that failed, re-verify. Bounded.

    `retrieve` is the ONE targeted re-retrieval, supplied by the caller so
    this module never reaches into the pipeline: it is handed a callable that
    runs the existing retrieval unmodified and returns blocks that already
    cleared the existing gate.
    """
    started = time.perf_counter()

    if is_refusal:
        # Invariant 7. A refusal is the behaviour this project has measured
        # most carefully; turning one into an answer would be the worst
        # possible "correction".
        report = verify_answer(answer_text, blocks, question=question,
                               support_floor=support_floor)
        return CorrectionResult(
            outcome="skipped_refusal", text=answer_text, final_report=report,
            latency_ms=(time.perf_counter() - started) * 1000.0,
        )

    report = verify_answer(answer_text, blocks, question=question,
                           support_floor=support_floor)
    if report.passed:
        return CorrectionResult(
            outcome="passed", text=answer_text, final_report=report,
            latency_ms=(time.perf_counter() - started) * 1000.0,
        )

    result = CorrectionResult(outcome="corrected", text=answer_text)
    sections = split_sections(answer_text)
    working_blocks = list(blocks)
    retrievals_used = 0
    # section index -> supported tokens a rejected attempt dropped, named in
    # that section's next prompt.
    must_keep: dict[int, set[str]] = {}

    for round_number in range(1, max_rounds + 1):
        result.rounds_used = round_number
        failures = report.blocking
        if not failures:
            break

        # Group by section, so a section is repaired once per round with all
        # of its failures in hand rather than once per failure.
        by_section: dict[int, list[Finding]] = {}
        for finding in failures:
            index = section_of(finding.sentence, sections) if finding.sentence else -1
            if index < 0:
                # A leakage finding has no sentence; attribute it to the
                # section whose body contains the token.
                for position, section in enumerate(sections):
                    if finding.token and finding.token in section.body:
                        index = position
                        break
            if index < 0 or sections[index].is_sources:
                continue
            by_section.setdefault(index, []).append(finding)

        if not by_section:
            # Every remaining failure is in the Sources list or unattributable.
            break

        changed = False
        # A rejected repair changes no text but DOES produce new information -
        # the tokens that must be kept. Without this the loop exited after a
        # rejection, so the second round never used the feedback that the
        # rejection exists to provide.
        learned = False
        for index, section_failures in sorted(by_section.items()):
            section = sections[index]
            before = section.body

            # --- repair (a): citations, in code, no call -----------------
            code_fixed: list[Finding] = []
            for finding in section_failures:
                if classify(finding, working_blocks) != "citation_fix":
                    continue
                numbers = supporting_blocks(finding, working_blocks)
                updated = add_citation(section.body, finding.sentence, numbers)
                if updated != section.body:
                    section.body = updated
                    code_fixed.append(finding)
            if code_fixed:
                changed = True
                for finding in code_fixed:
                    result.corrections.append(Correction(
                        section=section.heading, failed_check=finding.check,
                        claim=finding.sentence or finding.token,
                        repair="citation_fix", before_text=before,
                        after_text=section.body,
                        detail=f"added the block that contains {finding.token!r}",
                        succeeded=True,
                    ))

            remaining = [f for f in section_failures if f not in code_fixed]
            if not remaining:
                continue

            # --- repair (d): one targeted re-retrieval -------------------
            section_blocks = list(working_blocks)
            needs_retrieval = [f for f in remaining
                               if classify(f, working_blocks) == "re_retrieved"]
            if (needs_retrieval and retrieve is not None
                    and retrievals_used < max_retrievals):
                claim = needs_retrieval[0].sentence or needs_retrieval[0].token
                retrievals_used += 1
                result.retrieval_used = True
                try:
                    extra = retrieve(claim)
                except Exception as exc:  # noqa: BLE001 - reported, not raised
                    logger.warning("targeted re-retrieval failed: %s", exc)
                    extra = []
                known = {b.chunk_id for b in working_blocks}
                added = [b for b in extra if b.chunk_id not in known]
                if added:
                    # Numbered after the existing blocks, so every citation
                    # already in the answer keeps pointing at the same chunk.
                    next_number = max((b.number for b in working_blocks),
                                      default=0) + 1
                    for offset, block in enumerate(added):
                        block.number = next_number + offset
                    working_blocks.extend(added)
                    section_blocks = list(working_blocks)

            # --- repair (c): drop the off-scope block from this section --
            scope_failures = [f for f in remaining if f.check == "scope"]
            if scope_failures:
                excluded = {
                    number
                    for finding in scope_failures
                    for number in finding.cited
                }
                if excluded:
                    section_blocks = [b for b in section_blocks
                                      if b.number not in excluded]

            # --- repair (b): regenerate this section --------------------
            if call_budget is not None and result.llm_calls >= call_budget:
                logger.warning("correction call budget exhausted for %r",
                               question[:70])
                result.outcome = "skipped_no_quota"
                result.latency_ms = (time.perf_counter() - started) * 1000.0
                result.text = answer_text
                result.final_report = report
                return result

            system, user = build_repair_prompt(
                question, section.heading, section.body,
                _render_blocks(section_blocks), remaining,
                must_keep=sorted(must_keep.get(index, set())),
            )
            response = provider.generate(system, user)
            result.llm_calls += 1
            if not getattr(response, "ok", False) or not getattr(response, "text", ""):
                logger.warning("section repair call failed: %s",
                               getattr(response, "error", "unknown"))
                continue

            candidate = response.text.strip()
            # INVARIANT 5, enforced in code rather than asked for in the
            # prompt: a repair that drops a supported number is rejected and
            # the section is left as it was, with the attempt recorded.
            lost = lost_supported_tokens(before, candidate, working_blocks)
            repair_kind = "re_retrieved" if result.retrieval_used and needs_retrieval \
                else "regenerated"
            if lost:
                before_known = set(must_keep.get(index, set()))
                must_keep.setdefault(index, set()).update(lost)
                learned = learned or must_keep[index] != before_known
                result.protected_token_violations.extend(lost)
                result.corrections.append(Correction(
                    section=section.heading,
                    failed_check=",".join(sorted({f.check for f in remaining})),
                    claim="; ".join(f.token for f in remaining)[:300],
                    repair=repair_kind, before_text=before,
                    after_text=candidate,
                    detail=("REJECTED: the rewrite dropped supported "
                            f"token(s) {lost}"),
                    succeeded=False,
                ))
                logger.warning(
                    "rejected a repair that dropped supported token(s) %s", lost)
                continue

            section.body = candidate
            changed = True
            result.corrections.append(Correction(
                section=section.heading,
                failed_check=",".join(sorted({f.check for f in remaining})),
                claim="; ".join(f.token for f in remaining)[:300],
                repair=repair_kind, before_text=before, after_text=candidate,
                detail=f"{len(remaining)} unsupported claim(s) fed back",
                succeeded=True,
            ))

        if not (changed or learned):
            break
        if not changed:
            # Nothing to re-verify: the text is as it was, and the next round
            # will retry the same sections with the must-keep list attached.
            continue

        # --- step 4: RE-VERIFY, in code ----------------------------------
        result.text = join_sections(sections)
        report = verify_answer(result.text, working_blocks, question=question,
                               support_floor=support_floor)
        if report.passed:
            result.outcome = "corrected"
            result.final_report = report
            result.latency_ms = (time.perf_counter() - started) * 1000.0
            return result

    # --- step 6: budget exhausted with failures remaining -----------------
    result.text = join_sections(sections)
    report = verify_answer(result.text, working_blocks, question=question,
                           support_floor=support_floor)
    result.final_report = report

    if report.passed:
        result.outcome = "corrected"
        result.latency_ms = (time.perf_counter() - started) * 1000.0
        return result

    failing = set()
    for finding in report.blocking:
        index = section_of(finding.sentence, sections) if finding.sentence else -1
        if index >= 0 and not sections[index].is_sources:
            failing.add(index)

    content_sections = [
        position for position, section in enumerate(sections)
        if not section.is_sources and section.body.strip()
    ]
    for index in sorted(failing):
        before = sections[index].body
        sections[index].body = WITHHELD_SECTION_TEXT
        result.withheld_sections.append(sections[index].heading or "(opening)")
        result.corrections.append(Correction(
            section=sections[index].heading,
            failed_check=",".join(sorted({
                f.check for f in report.blocking
                if section_of(f.sentence, sections) == index
            })) or "unverified",
            claim="(section)", repair="withheld",
            before_text=before, after_text=WITHHELD_SECTION_TEXT,
            detail="the budget was exhausted with failures remaining",
            succeeded=True,
        ))

    result.text = join_sections(sections)
    # RE-VERIFY THE TEXT BEING RETURNED. Withholding changed it, so the report
    # from before the withholding describes something else - and an answer
    # whose failing section has just been replaced came out of here labelled
    # as still carrying unsupported claims.
    result.final_report = verify_answer(
        result.text, working_blocks, question=question,
        support_floor=support_floor,
    )
    if content_sections and len(failing) >= len(content_sections):
        result.outcome = "withheld"
    elif failing:
        result.outcome = "partially_withheld"
    else:
        result.outcome = "corrected"
    result.latency_ms = (time.perf_counter() - started) * 1000.0
    return result


# --------------------------------------------------------------------------
# Part 3: the corrective retrieval guard, before generation
# --------------------------------------------------------------------------
@dataclass
class FactorCoverage:
    """Which factors the question named, and which the context can support."""

    named: list[str] = field(default_factory=list)
    covered: list[str] = field(default_factory=list)
    missing: list[str] = field(default_factory=list)
    recovered: list[str] = field(default_factory=list)
    still_missing: list[str] = field(default_factory=list)
    retrievals: int = 0
    note: str = ""

    @property
    def fired(self) -> bool:
        """True when the guard did something: a gap existed."""
        return bool(self.missing)

    def summary(self) -> dict:
        return {
            "named": list(self.named),
            "covered": list(self.covered),
            "missing": list(self.missing),
            "recovered": list(self.recovered),
            "still_missing": list(self.still_missing),
            "retrievals": self.retrievals,
            "fired": self.fired,
            "note": self.note,
        }


def _uncovered_note(labels: list[str]) -> str:
    """The sentence added when the corpus has nothing on a named factor.

    Plainly worded, and attributed to the SYSTEM rather than to the
    documentation: a reader has to be able to tell "the documents are silent"
    from "the documents say no".
    """
    if not labels:
        return ""
    if len(labels) == 1:
        subject = labels[0]
        return (
            f"The retrieved documentation contains nothing about {subject}, so "
            "this answer does not address it."
        )
    joined = ", ".join(labels[:-1]) + f" or {labels[-1]}"
    return (
        f"The retrieved documentation contains nothing about {joined}, so this "
        "answer does not address them."
    )


def check_factor_coverage(
    question: str,
    blocks: list[ContextBlock],
    retrieve: Callable[[str], list[ContextBlock]] | None = None,
    max_retrievals: int = MAX_RETRIEVALS,
) -> tuple[FactorCoverage, list[ContextBlock]]:
    """Factors named in the question against the context that will answer it.

    Returns the coverage record and the blocks to generate from - extended
    when a targeted retrieval found something, unchanged otherwise. The
    retrieval goes through the caller's callable, which runs the existing
    pipeline and returns only blocks that already cleared the existing gate.
    """
    from .clinical_factors import extract_factors

    factors = extract_factors(question)
    coverage = FactorCoverage(named=[f.label for f in factors])
    if not factors:
        return coverage, list(blocks)

    working = list(blocks)

    def supported(factor) -> bool:
        return any(
            factor.mentioned_in(f"{b.title} {b.section} {b.text}")
            for b in working
        )

    for factor in factors:
        if supported(factor):
            coverage.covered.append(factor.label)
        else:
            coverage.missing.append(factor.label)

    if not coverage.missing:
        return coverage, working

    logger.info(
        "FACTOR_GUARD: %d of %d named factor(s) have no supporting chunk: %s",
        len(coverage.missing), len(factors), coverage.missing,
    )

    for factor in factors:
        if factor.label not in coverage.missing:
            continue
        if retrieve is None or coverage.retrievals >= max_retrievals:
            continue
        coverage.retrievals += 1
        try:
            extra = retrieve(factor.query_phrase or factor.label)
        except Exception as exc:  # noqa: BLE001 - reported, never fatal
            logger.warning("factor retrieval failed for %r: %s", factor.label, exc)
            extra = []
        known = {b.chunk_id for b in working}
        added = [b for b in extra if b.chunk_id not in known]
        if not added:
            continue
        next_number = max((b.number for b in working), default=0) + 1
        for offset, block in enumerate(added):
            block.number = next_number + offset
        working.extend(added)
        if supported(factor):
            coverage.recovered.append(factor.label)

    coverage.still_missing = [
        label for label in coverage.missing if label not in coverage.recovered
    ]
    coverage.note = _uncovered_note(coverage.still_missing)
    if coverage.still_missing:
        logger.info("FACTOR_GUARD: still nothing for %s", coverage.still_missing)
    return coverage, working
