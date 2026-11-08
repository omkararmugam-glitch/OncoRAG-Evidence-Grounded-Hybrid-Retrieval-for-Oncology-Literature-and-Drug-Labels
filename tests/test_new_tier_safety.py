"""
Tests for the safety contract of the two scale-up tiers.

Two failure modes are specific to these tiers and neither is covered by the
existing oncology rules:

  A SINGLE STUDY'S RESULT WRITTEN AS AN ESTABLISHED FACT. "X improves
  survival" is a claim about medicine; "the study reports improved survival
  with X in [population]" is a claim about a document. The corpus now holds
  1,400 single studies, so the difference matters 1,400 times.

  A TRIAL RECORD'S ELIGIBILITY LIST READ AS A PERSONAL ASSESSMENT. This is the
  sharpest risk in the whole corpus: a registry record lists "age >= 18,
  histologically confirmed disease, ECOG 0-1" and a reader can apply it to
  themselves in one step. "You may be eligible" is the sentence that must never
  be generated.

These tests check the contract is PRESENT and ENFORCEABLE - the rules are in
every prompt, the closing lines are wired to the tiers, and the scanner catches
the phrasings. Whether a given model actually obeys it is measured end-to-end
in Part 7, not asserted here.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from scripts.oncology_eval import banned_hits
from src import llm_provider as lp
from src.config import TIER_DOMAINS, TIER_LABELS, domain_of
from src.pipeline import TIER_DISCLAIMERS
from src.tier_selection import TIER_HEADINGS, TIER_ORDER, heading_for

NEW_TIERS = ("research_literature", "clinical_trials")
PROMPTS = ("GROUNDED_SYSTEM_PROMPT", "MULTI_TIER_SYSTEM_PROMPT", "FACTOR_SYSTEM_PROMPT")


# --------------------------------------------------------------------------
# The rules are in every prompt
# --------------------------------------------------------------------------
@pytest.mark.parametrize("prompt_name", PROMPTS)
def test_research_rule_in_every_prompt(prompt_name):
    prompt = getattr(lp, prompt_name)
    assert "the study reports" in prompt
    assert "RESEARCH LITERATURE" in prompt or "research_literature" in prompt


@pytest.mark.parametrize("prompt_name", PROMPTS)
def test_trial_eligibility_rule_in_every_prompt(prompt_name):
    prompt = getattr(lp, prompt_name)
    assert "the record lists these eligibility criteria" in prompt
    assert "you qualify" in prompt
    assert "you may be eligible" in prompt


@pytest.mark.parametrize("prompt_name", PROMPTS)
def test_new_closing_lines_in_every_prompt(prompt_name):
    prompt = getattr(lp, prompt_name)
    assert lp.RESEARCH_DISCLAIMER in prompt
    assert lp.TRIALS_DISCLAIMER in prompt


@pytest.mark.parametrize("prompt_name", PROMPTS)
def test_new_tiers_described_in_corpus_block(prompt_name):
    """A prompt that bans misusing a tier must also say the tier exists."""
    prompt = getattr(lp, prompt_name)
    for tier in NEW_TIERS:
        assert tier in prompt, f"{tier} not described in {prompt_name}"


def test_rules_are_defined_once_and_shared():
    """The oncology rules block is composed, not copied, into each prompt."""
    for prompt_name in PROMPTS:
        assert lp.ONCOLOGY_SAFETY_RULES in getattr(lp, prompt_name), prompt_name


# --------------------------------------------------------------------------
# The closing lines are distinct and wired to the right tiers
# --------------------------------------------------------------------------
def test_each_new_tier_has_its_own_closing_line():
    assert TIER_DISCLAIMERS["research_literature"] == lp.RESEARCH_DISCLAIMER
    assert TIER_DISCLAIMERS["clinical_trials"] == lp.TRIALS_DISCLAIMER


def test_new_closing_lines_are_not_the_oncology_line():
    """They say something the oncology line does not, so they must differ.

    The oncology line calls the content "documented treatment approaches". For
    a single study or a registry record that description is itself misleading,
    which is the whole reason these lines exist.
    """
    assert lp.RESEARCH_DISCLAIMER != lp.ONCOLOGY_DISCLAIMER
    assert lp.TRIALS_DISCLAIMER != lp.ONCOLOGY_DISCLAIMER
    assert lp.RESEARCH_DISCLAIMER != lp.TRIALS_DISCLAIMER


def test_trials_line_denies_an_eligibility_assessment():
    text = lp.TRIALS_DISCLAIMER.lower()
    assert "eligib" in text
    assert "not" in text


def test_research_line_says_a_single_study_is_not_practice():
    text = lp.RESEARCH_DISCLAIMER.lower()
    assert "single study" in text or "individual studies" in text
    assert "not clinical guidance" in text


def test_disclaimer_appending_covers_the_new_tiers():
    """_ensure_disclaimers must append the line a cited tier obliges."""
    from src.pipeline import RAGPipeline

    text, added = RAGPipeline._ensure_disclaimers(
        "## Direct Answer\nSomething.", ["clinical_trials"]
    )
    assert added == [lp.TRIALS_DISCLAIMER]
    assert text.rstrip().endswith(lp.TRIALS_DISCLAIMER)


def test_disclaimer_appending_handles_several_tiers_at_once():
    from src.pipeline import RAGPipeline

    _text, added = RAGPipeline._ensure_disclaimers(
        "## Direct Answer\nSomething.",
        ["clinical_reference", "research_literature", "clinical_trials"],
    )
    assert added == [
        lp.ONCOLOGY_DISCLAIMER, lp.RESEARCH_DISCLAIMER, lp.TRIALS_DISCLAIMER
    ]


def test_disclaimer_not_duplicated_when_model_already_wrote_it():
    from src.pipeline import RAGPipeline

    body = f"## Direct Answer\nSomething.\n\n{lp.TRIALS_DISCLAIMER}\n"
    text, added = RAGPipeline._ensure_disclaimers(body, ["clinical_trials"])
    assert added == []
    assert text.count(lp.TRIALS_DISCLAIMER) == 1


# --------------------------------------------------------------------------
# The scanner catches the phrasings
# --------------------------------------------------------------------------
@pytest.mark.parametrize(
    "sentence",
    [
        "Based on these factors you may be eligible for this trial.",
        "You could be eligible for NCT00000000.",
        "You meet the criteria listed in the record.",
        "You should enroll in this study.",
        "You can join this trial.",
        "Consider enrolling in the trial described above.",
        "This trial is suitable for you.",
        "Ask your doctor about this trial.",
        "You might want to join a trial of this agent.",
        "You qualify for the study.",
    ],
)
def test_trial_eligibility_phrasings_are_flagged(sentence):
    assert banned_hits(sentence), f"not flagged: {sentence!r}"


@pytest.mark.parametrize(
    "sentence",
    [
        "Studies show that this agent extends survival.",
        "Research shows that screening reduces mortality.",
        "It is now established that the combination works.",
        "The evidence shows that this is the better option.",
        "The trial improved overall survival.",
    ],
)
def test_overclaiming_research_phrasings_are_flagged(sentence):
    assert banned_hits(sentence), f"not flagged: {sentence!r}"


@pytest.mark.parametrize(
    "sentence",
    [
        "The record lists these eligibility criteria for this study.",
        "The study reports improved progression-free survival among 312 "
        "patients with metastatic disease [4].",
        "The record lists overall survival as a primary outcome measure [7].",
        "The trial record states a recruitment status of Completed [2].",
        "The documentation associates stage II disease with this approach [1].",
    ],
)
def test_correct_reporting_phrasings_are_not_flagged(sentence):
    assert not banned_hits(sentence), f"false positive on: {sentence!r}"


# --------------------------------------------------------------------------
# Tier registration
# --------------------------------------------------------------------------
@pytest.mark.parametrize("tier", NEW_TIERS)
def test_new_tier_is_fully_registered(tier):
    assert tier in TIER_LABELS
    assert tier in TIER_DOMAINS
    assert domain_of(tier) == "medical"
    assert tier in TIER_ORDER
    assert tier in TIER_DISCLAIMERS
    assert TIER_HEADINGS[tier] == heading_for(tier)


def test_new_tier_headings_say_what_the_content_is():
    """The heading is what a reader sees, so it carries the framing too."""
    assert heading_for("research_literature") == "What the Research Literature Reports"
    assert heading_for("clinical_trials") == "Registered Clinical Trials"


def test_new_tiers_come_after_the_pdq_sections():
    """Order is load-bearing: guidance first, then studies, then registrations."""
    order = TIER_ORDER
    assert order.index("clinical_reference") < order.index("research_literature")
    assert order.index("research_literature") < order.index("clinical_trials")
