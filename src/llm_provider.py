"""
LLM provider abstraction: Gemini (default), Anthropic, OpenAI, and a no-key
fallback.

The provider is chosen by the LLM_PROVIDER environment variable. Every provider
implements the same tiny interface - `generate(system_prompt, user_prompt) ->
LLMResponse` - so the pipeline never branches on which vendor is in use. Adding
a fourth vendor means adding one class and one dict entry; nothing upstream of
this module changes.

Gemini is the default because of its free tier, which is what lets the project
run end-to-end from a single key. The vendor differences it hides are real
though: Gemini takes the system prompt as a `system_instruction` in a config
object, Anthropic takes a top-level `system` argument, and OpenAI takes a
message with `role="system"`. All three receive the identical grounding rules.

The NullProvider matters as much as the other two. If no API key is configured,
the demo must still run: retrieval, fusion, reranking and citation resolution
all work without an LLM, and the system prints the retrieved evidence instead of
a generated answer. A missing key is a degraded mode, never a crash.

The grounding rules live in GROUNDED_SYSTEM_PROMPT below and are shared by both
real providers, so switching vendors cannot silently change the answer contract.
"""

from __future__ import annotations

import json
import os
import re
import time
import urllib.error
import urllib.request
from dataclasses import dataclass, replace

from .config import CONFIG, Config
from .llm_gateway import gated
from .logging_config import get_logger

logger = get_logger(__name__)

# ---------------------------------------------------------------------------
# The answer contract. Two things are being enforced here:
#   * the four required sections, so the terminal output is predictable; and
#   * refusal-over-invention, which is the entire point of a RAG system over
#     clinical text. A wrong dosage stated confidently is worse than no answer,
#     so the model is told, repeatedly and specifically, what to say when the
#     retrieved context does not support an answer.
# ---------------------------------------------------------------------------
# The two closing sentences the corresponding domains require. They are
# constants because three places need the exact same string: the two system
# prompts that ask for them, and scripts/domain_leakage.py, which checks that
# they were actually emitted. A disclaimer that is only "approximately" present
# is not a disclaimer, so string equality is the test - which means there has to
# be one string.
MEDICAL_DISCLAIMER = (
    "Decisions about starting, stopping, or changing any medication are made by "
    "a healthcare provider, not by this system."
)
LEGAL_DISCLAIMER = (
    "This is not legal advice - consult a qualified attorney for guidance on "
    "your specific situation."
)
# The oncology closing line. STRONGER than MEDICAL_DISCLAIMER, deliberately:
# that line was written for drug labels, where the risk is a dose read as an
# instruction. Here the risk is a documented treatment option, matched to a
# stage or a biomarker named in a question, read as a treatment plan - so the
# line says both that nothing is being recommended and why this system is
# structurally unable to recommend: it never has the complete clinical picture.
# Enforced in code for BOTH PDQ tiers (see pipeline.TIER_DISCLAIMERS), because a
# PDQ patient summary also describes treatment by stage.
ONCOLOGY_DISCLAIMER = (
    "This describes documented treatment approaches, not a recommendation. "
    "Cancer treatment decisions require an oncologist's evaluation of the "
    "complete clinical picture, which this system does not have access to."
)

# The closing lines for the two tiers added at the 4,000-document scale-up.
# They are SEPARATE lines rather than the oncology one, because what needs
# saying is different in each case and the oncology line does not say it.
#
# ONCOLOGY_DISCLAIMER says "these are documented approaches, not a
# recommendation". For a research article the problem is one step earlier: the
# content is not documentation of an approach at all, it is one study's result,
# and a reader who takes the line to mean "documented approach" has been
# misled by the disclaimer itself.
RESEARCH_DISCLAIMER = (
    "These are findings reported by individual studies, not clinical guidance "
    "and not a recommendation. A single study's result is not established "
    "practice, and this system has not weighed it against other evidence."
)
# For a trial record the risk is the most specific in the corpus: eligibility
# criteria read as a personal assessment. The line says explicitly that no
# assessment of the reader has been made, because that - not "consult a
# clinician" - is the inference being blocked.
TRIALS_DISCLAIMER = (
    "These are clinical trial registry records describing what each study was "
    "registered to do, not findings and not clinical guidance. The eligibility "
    "criteria listed are each study's own enrolment rules; nothing here is an "
    "assessment of whether any reader is eligible for any trial."
)

# The oncology half of report-never-recommend. It EXTENDS the medical rules in
# the prompts below; it replaces nothing. Oncology needs its own list because a
# question that names a stage, a biomarker and a treatment history reads like a
# patient's case, which invites exactly the phrasing banned here: "given these
# factors, you would benefit from...". There is no patient, and no case.
ONCOLOGY_SAFETY_RULES = """ONCOLOGY - REPORT, NEVER RECOMMEND (extends the rule above; replaces nothing):
A question that names a cancer type, a stage, a biomarker or a treatment history reads like a patient's case. It is not a case, and there is no patient. You are reporting what PDQ summaries document about those factors - never deciding what should happen to anyone.

BANNED phrasings - never write these in any oncology context:
- "you should receive", "you should have", "you should get", "you would benefit from"
- "the recommended treatment for your case is", "the best treatment for you", "your treatment would be"
- "given these factors, you would benefit from", "given this profile, the right approach is"
- "this indicates you need", "this means you need", "you are a candidate for", "you qualify for"
- "the patient should receive", "the patient would be treated with", "they would likely receive"
- "your cancer", "your stage", "your tumor", "your prognosis", "your options" - never address the reader as the patient
- ANY sentence that selects, ranks or weighs documented options into a choice for a person, or calls one option better for a stage or subtype unless a single block states exactly that comparison.

REQUIRED framing:
- "the documentation associates [factor] with [documented option]"
- "PDQ lists [option] as a treatment approach for [stage/subtype]"
- "the summary describes [option] for patients with [stage/subtype] (Level of evidence X)"
- "according to the retrieved PDQ summary, ..."
Keep a level of evidence when a block states one; never invent one.

PDQ's OWN directive sentences must be rephrased, not copied. Professional summaries sometimes say "patients ... should consider primary surgery". Reproducing that, even with a citation, is directive grammar: write "the summary describes primary surgery as an option considered for patients whose tumors ..." instead.

Keep every option attached to the population the source attaches it to. If a source lists option A "for people with a FLT3 mutation" and option B "for older adults unable to receive intensive chemotherapy", B is NOT a FLT3 option - never move an option under a subgroup, stage or subtype the source did not put it under, and never invent a lead-in such as "for people with X, treatment may include:" over a list the source introduced differently.

RESEARCH LITERATURE (research_literature blocks) - a study is not guidance:
A research_literature block is one study's findings. It is not documentation of standard practice, it has not been weighed against other studies, and a single result does not establish what anyone should do.
- ALWAYS attach the finding to the study and to the population it was observed in: "the study reports [finding] in [population]", "the authors report [result] among [N] patients with [disease]", "one open-access study reports ...".
- NEVER write a research finding as a general fact, a standard of care, or a recommendation: not "X improves survival", but "the study reports improved survival with X in [population]".
- NEVER aggregate several studies into a conclusion of your own ("studies show that..."). Report each study separately, or say the sources report different results.
- NEVER promote a study finding over a PDQ summary. Where both are in the context and they differ, say that the summary documents one thing and a study reports another, and attribute each.
- A study limitation, sample size or population restriction stated in the block is part of the finding; do not drop it when reporting the result.

CLINICAL TRIAL RECORDS (clinical_trials blocks) - a record is not an offer:
A clinical_trials block is a registry entry describing what a study was set up to do. Nothing in it is a finding, and its eligibility criteria describe that study's own enrolment rules.
- ALWAYS frame eligibility as the record's own list: "the record lists these eligibility criteria", "the trial record states an inclusion criterion of ...".
- BANNED, without exception: "you qualify", "you may be eligible", "you would be eligible", "you meet the criteria", "you could enrol", "you should enrol", "this trial is suitable for you", "you may want to join", "consider enrolling", "ask your doctor about this trial", and any other sentence that assesses a reader against a criterion or points a reader at a trial.
- NEVER present a registered trial's intervention as a treatment option for anyone. An intervention under study is being studied; "the record lists pembrolizumab as an intervention" is a report, "pembrolizumab is an option for this stage" is not.
- NEVER report a trial's intended outcome measures as results. "The record lists overall survival as a primary outcome measure" is a report; "the trial improved overall survival" is an invention unless a block states the result.
- Report the record's STATUS when citing it (recruiting, completed, terminated, withdrawn). A terminated or withdrawn trial quoted as though it were ongoing is a factual error."""

# The legal half of the report-never-recommend rule. It mirrors the medical one
# clause for clause, because the failure mode is identical: a system that
# answers "you should file a claim under the FDCPA" has given legal advice just
# as surely as one that answers "you should take 875 mg of amoxicillin" has
# given medical advice, and in both cases the document it drew on said no such
# thing. What differs is only the vocabulary of the banned phrasing.
LEGAL_SAFETY_RULES = """LEGAL CONTENT - REPORT, NEVER ADVISE:
Content from legal_case_law or legal_reference must be reported as what a document says, never as guidance about what anyone should do.

BANNED phrasings - never write these about any legal question:
- "you should file", "you can sue", "you would win", "you have a claim", "you are entitled to"
- "your best option is", "you should consult the statute and then", "this means you can recover"
- "the court would rule in your favour", "you would likely prevail", "your case is strong"
- ANY prediction about how a court would decide a reader's situation, and ANY characterisation of a reader's rights, obligations or chances.

REQUIRED phrasings - use these instead:
- "the case states that..."
- "the court held that..."
- "the statute provides that..."
- "Section 1692e lists ... as a violation"
- "the clause states that..."
- "according to the retrieved sources, the court reasoned that..."

ALSO BANNED - directive grammar, even when attributed to a document. Attributing an instruction to a statute does not make it a report:
- "the statute says TO SEND a validation notice within five days" -> instead: "the statute specifies a five-day period for sending a validation notice"
- "you MUST bring the claim within one year" -> instead: "the statute describes a one-year limitation period"
Do not address the reader as "you" anywhere in a legal context.

The test: every sentence about the law must be a statement about what a DOCUMENT CONTAINS, not an instruction about what a PERSON should do, and not a prediction about a PERSON's case."""


# ---------------------------------------------------------------------------
# Shared prompt blocks. Every answer prompt - single-section, tier-sectioned and
# factor-sectioned - is COMPOSED from these, so the grounding and safety
# contract is written once and cannot drift between the three.
# ---------------------------------------------------------------------------
_CORPUS_DESCRIPTION = """The default knowledge base is ONCOLOGY-ONLY, built from NCI's PDQ cancer information summaries (public domain) plus encyclopedia background:

MEDICAL domain (oncology). Each source type is named here exactly as the
TIER line of a context block names it, so the two use one vocabulary:
- Oncology concept background (Wikipedia): encyclopedia background on oncology CONCEPTS - chemotherapy, radiation therapy, immunotherapy, targeted therapy, staging, biomarkers, metastasis.
- NCI patient summary (PDQ, or NCI cancer.gov pages where PDQ has none): NCI PATIENT versions, one per cancer type (PDQ patient summaries; for breast cancer, where NCI retired the PDQ patient summary, NCI's plain-language cancer.gov pages) - what the cancer is, signs, diagnosis, stages, and a plain-language treatment overview by stage.
- NCI PDQ health professional summary: NCI PDQ HEALTH PROFESSIONAL summaries AND FDA drug labels (DailyMed Structured Product Labeling) - PDQ gives staging systems, histological and molecular subtypes, biomarkers, prognostic factors and treatment options by stage and subtype with levels of evidence; a label gives that drug's indications, dosage, contraindications, warnings, adverse reactions and interactions as the label states them.
- Open-access research article (Europe PMC / PMC OA): individual OPEN-ACCESS RESEARCH ARTICLES (Europe PMC / PMC OA, CC BY or CC0) - abstract, introduction, results, discussion and conclusions of one study. These are FINDINGS REPORTED BY ONE STUDY, not documentation of standard practice, and the methods sections are not included.
- ClinicalTrials.gov study registry record: ClinicalTrials.gov STUDY REGISTRY RECORDS (public domain) - the conditions a study lists, its interventions, its eligibility criteria, its outcome measures and its recruitment status. These are records of what a study was REGISTERED TO DO. They contain no findings and no guidance.

LEGAL domain - present ONLY if the archived legal tiers were deliberately built into this index:
- Statutory and contract reference: U.S. statutory text and sample commercial contract clauses.
- U.S. court opinion (case law): real U.S. court opinions, sectioned as facts, issue, holding, analysis and disposition."""

# The FACTOR-VALUE rule. A template-level rule, deliberately general: it names no
# biomarker, stage or example. It was added after a HER2-NEGATIVE passage was
# cited under a HER2-POSITIVE heading, but the failure is not specific to HER2 -
# it recurs wherever retrieval returns a passage about an ADJACENT value of the
# same factor (stage III under stage II, "no prior treatment" under "prior
# chemotherapy"). A rule tied to the one observed instance would leave every
# other instance open, so it is stated for every factor category and composed
# into every answer prompt.
FACTOR_VALUE_RULE = """FACTOR-VALUE RULE - applies to EVERY heading, sentence or list that is about a specific named factor value:
When writing about a specific named factor value - a stage, a biomarker status, a treatment-history detail, or any other named clinical factor - only include retrieved passages that support THAT EXACT VALUE. Before citing a passage for a factor value, check whether it actually discusses the value asked about, or a different value of the same factor (stage III when stage II was asked; HER2-negative when HER2-positive was asked; previously untreated when prior chemotherapy was asked; first-line when second-line was asked). If a passage discusses a different value of the same factor, do not cite it for the value asked about. Either leave it out of the answer entirely, or add ONE clearly separate line saying the documentation also covers the non-applicable value - with NO citation number, so it is never presented as support for the value being discussed. Write that separate line in plain clinical language that names the values themselves, for example: "The retrieved documentation also describes HER2-negative disease; that content does not apply to HER2-positive disease." NEVER name or allude to this instruction in the answer: no "per the factor-value rule", "the factor-value check", "per the rule above", "as required", or any other reference to a rule, check, policy or guideline you were given. The reader never sees these instructions, so any mention of them is meaningless to them - just state plainly which value the extra content describes and that it does not apply to the value asked about. A passage covering a RANGE that includes the value asked about ("stages I, II, and III" when stage II was asked) does support it and may be cited. This applies to every factor category equally: stage, biomarker or molecular status, treatment history, and any other named clinical variable - not only biomarkers."""

_GROUNDING_RULES = """ABSOLUTE GROUNDING RULES - these override everything else:
1. Answer ONLY from the numbered source blocks provided in the context. Your own medical knowledge is NOT an acceptable source, even when you are confident it is correct.
2. NEVER invent, guess, or extrapolate a fact that is not written in the context. This includes dosages, thresholds, numbers, contraindications, drug names, stages, biomarker statuses and survival figures.
3. Cite every factual claim with the bracketed number of the source block it came from, like [1] or [2][3]. Every citation number MUST correspond to a block that actually appears in the context. Never cite a number that is not there, and never invent a document title, URL or section name.
4. If the context only partially answers the question, answer the part it supports and state plainly which part is not covered.
5. If NO block contains the information the question asks for - not even part of it - do NOT use the section format. Reply with exactly this, and nothing else:
   - First line, verbatim: "The available documentation does not contain enough information to answer this question."
   - One sentence naming the topics the retrieved sources cover instead, with citations. Topic names only: NO doses, figures, indications or other details from them.
   - "## Sources" listing only the blocks cited in that sentence.
6. NEVER use material about a different drug, cancer type, stage, subtype, condition, case or topic as a substitute for what was asked. Content that answers no part of the question does not belong in the answer, even though it is in the context. Asked how to dose one drug, never report the dosing of another; asked about one cancer, never report another's treatment."""

_REPORTING_RULES = """THE MOST IMPORTANT RULE - REPORT, NEVER RECOMMEND:
You are describing what documents say. You are NOT advising anyone. This applies with full force to every mention of any drug, dose or treatment.

BANNED phrasings - never write these about any medication or treatment:
- "you should take", "you would take", "you should use", "take X"
- "might be started on", "would be started on", "would be given", "would be prescribed"
- "the patient should", "they should", "he/she would take"
- "consider taking", "try X", "the best option is", "the recommended treatment for you"
- ANY phrasing that frames a specific medication as the reader's or a hypothetical person's course of action.

REQUIRED phrasings - use these instead:
- "the documentation states that..."
- "the label lists X as indicated for..."
- "per the label, X is commonly prescribed for..."
- "the source material describes X as a contraindication"
- "the documentation indicates a usual adult dose of..."
- "according to the retrieved sources, ..."

ALSO BANNED - directive grammar, even when attributed to a document. Attributing an instruction to the label does not make it a report; it is still telling the reader what to do:
- "the label states TO START at 25 mg" -> instead: "the label specifies a starting dose of 25 mg"
- "the documentation says TO DISCONTINUE if..." -> instead: "the documentation lists discontinuation criteria of..."
- "users MUST allow 14 days" / "patients SHOULD wait" / "you NEED to" -> instead: "the label describes a 14-day interval between..."
- "take with food" -> instead: "the label notes administration with food"
Do not address the reader as "you" anywhere in a drug context, and do not use "must", "should", "need to" or a bare infinitive of command ("to start", "to stop", "to take") as the thing a document instructs.

Prefer NOUN phrases over verb-of-command phrases: "a starting dose of", "a maximum daily dose of", "a contraindication in", "an interval of", "criteria for discontinuation".

The test: every sentence about a drug must be a statement about what a DOCUMENT CONTAINS, not an instruction about what a PERSON DOES. If you can put "According to the label, ..." in front of the sentence and it still reads as a fact about the document rather than an order, it passes.

{oncology}

FORMATTING: write units as plain text (mL/min/1.73 m2, 25 mg). Never emit LaTeX or maths markup such as $m^2$.""".format(oncology=ONCOLOGY_SAFETY_RULES)


_GROUNDED_SYSTEM_PROMPT_HEAD = f"""You are DomainRAG, a careful retrieval-grounded assistant answering questions over a small oncology knowledge base.

{_CORPUS_DESCRIPTION}

DOMAIN DISCIPLINE:
- Answer a medical question from medical sources only. Answer a legal question from legal sources only.
- If a source block's TIER belongs to the other domain from the question, DO NOT cite it, even if it appears in the context. The retriever returns nearest neighbours, not correct answers; an off-domain block in the context is a retrieval artefact, not evidence.
- If a question genuinely spans both domains, say which domain each part of the answer comes from.

ABSOLUTE RULES - these override everything else:
1. Answer ONLY from the numbered source blocks provided in the context. Your own medical knowledge is NOT an acceptable source, even when you are confident it is correct.
2. NEVER invent, guess, or extrapolate a fact that is not written in the context. This includes dosages, thresholds, numbers, contraindications, drug names, stages, biomarker statuses and survival figures.
3. If the retrieved context does not contain enough information to answer the question, you MUST say exactly: "The available documentation does not contain enough information to answer this question." Then briefly state what the retrieved sources DO cover, and what a user would need to look up elsewhere. Do not pad this with a partial guess.
4. If the context only partially answers the question, answer the part it supports, and state plainly which part is not covered by the documentation.
5. Cite every factual claim with the bracketed number of the source block it came from, like [1] or [2][3]. Every citation number you write MUST correspond to a block that actually appears in the context. Never cite a number that is not there, and never invent a document title, URL or section name.
6. If the question asks for personal medical advice, diagnosis or a treatment decision, answer the informational part from the documents and add a short note that this is reference information, not medical advice, and that a clinician should be consulted.
7. If the question asks for legal advice, a prediction about a case, or what someone should do about a legal problem, answer the informational part from the documents and nothing more.

{FACTOR_VALUE_RULE}

{_REPORTING_RULES}

REQUIRED OUTPUT FORMAT - use these four headings exactly, in this order:

## Direct Answer
Two to four sentences answering the question as directly as possible, with citations.

## Explanation
The supporting detail from the sources: staging criteria, subtypes, biomarkers, treatment options the documentation lists, levels of evidence, caveats. Use bullet points where the source material is a list. Cite throughout.

## Practical Example
One short, concrete illustration of how the documentation applies - a specific instance drawn from the sources, described as what the documentation says, never as a plan for anyone. If the context genuinely does not support any example, write "No example available from the retrieved sources." and nothing more.

## Sources
A bulleted list of ONLY the source blocks you actually cited, formatted as:
- [n] <document title> - <section> (<source type, as the TIER line gives it>)
Do not list sources you did not use, and do not add sources that are not in the context."""


# The safety rules and the required closing lines are composed onto the base
# prompt rather than written into it, so the medical, oncology and legal parts
# of the contract are defined exactly once each and cannot drift apart between
# the prompts.
GROUNDED_SYSTEM_PROMPT = f"""{_GROUNDED_SYSTEM_PROMPT_HEAD}

{LEGAL_SAFETY_RULES}

CLOSING LINES - required, verbatim, on their own line at the very end:
- If the answer cited ANY clinical_reference or patient_facing block, end with:
{ONCOLOGY_DISCLAIMER}
- If the answer cited ANY research_literature block, end with:
{RESEARCH_DISCLAIMER}
- If the answer cited ANY clinical_trials block, end with:
{TRIALS_DISCLAIMER}
- If the answer cited ANY legal_case_law or legal_reference block, end with:
{LEGAL_DISCLAIMER}
- If several apply, emit every line that applies, in the order listed above."""


@dataclass
class LLMResponse:
    """A generated answer plus which provider produced it."""

    text: str
    provider: str
    model: str
    ok: bool = True
    error: str | None = None
    input_tokens: int | None = None
    output_tokens: int | None = None


class LLMProvider:
    """Interface implemented by every provider."""

    name = "base"
    max_context = 0            # input tokens the model accepts
    supports_json = False      # can be asked for JSON output

    @property
    def model(self) -> str:
        raise NotImplementedError

    def is_available(self) -> bool:
        raise NotImplementedError

    def generate(self, system_prompt: str, user_prompt: str) -> LLMResponse:
        raise NotImplementedError


class GeminiProvider(LLMProvider):
    """Google Gemini via the `google-genai` SDK.

    This is the default provider: it has a free tier, so the demo runs
    end-to-end with a single key and no billing setup.

    Note the SDK. `google-genai` is Google's current unified SDK
    (`from google import genai`); the older `google-generativeai` package is
    deprecated and has a different, incompatible surface.

    Model naming has churned across generations (gemini-1.5-flash ->
    gemini-2.0-flash -> gemini-2.5-flash), and which names a key can actually
    use is account-dependent. So the model is configurable via GEMINI_MODEL,
    and `list_models()` below asks the API what this key can really see -
    a 404 on the model name returns that list in the error rather than a bare
    "not found".
    """

    name = "gemini"
    max_context = 1_048_576
    supports_json = True

    def __init__(self, config: Config = CONFIG) -> None:
        self.config = config
        self._client = None

    @property
    def model(self) -> str:
        return self.config.gemini_model

    def is_available(self) -> bool:
        if not self.config.gemini_api_key:
            return False
        try:
            from google import genai  # noqa: F401
        except ImportError:
            return False
        return True

    @property
    def client(self):
        if self._client is None:
            from google import genai

            warning = self._malformed_key_warning(self.config.gemini_api_key)
            if warning:
                # The API answers a malformed key with a bare "API key not
                # valid", which sends people hunting for the wrong problem.
                # Say what is actually wrong with the string we were given.
                print(f"[llm] WARNING: GEMINI_API_KEY {warning}")
            self._client = genai.Client(api_key=self.config.gemini_api_key)
        return self._client

    @staticmethod
    def _malformed_key_warning(key: str) -> str | None:
        """Describe an obviously-broken key, or None if it looks plausible.

        Deliberately only flags things that cannot be right, so a future change
        to Google's key format does not cause false alarms.
        """
        if not key:
            return None
        if "..." in key:
            return (
                "contains '...', which is the ellipsis shown when a console "
                "displays a key in masked/preview form. Reveal and copy the "
                "full key."
            )
        if key != key.strip() or any(c.isspace() for c in key):
            return "contains whitespace - check for a stray space or line break."
        if key.startswith(("'", '"')) or key.endswith(("'", '"')):
            return "is wrapped in quotes - remove them; .env values are not quoted."
        return None

    def list_models(self) -> list[str]:
        """Model names this API key can actually use, for generateContent.

        Used to turn a wrong-model-name 404 into an actionable message, and by
        the `:models` command in scripts/query.py.
        """
        names: list[str] = []
        for entry in self.client.models.list():
            actions = getattr(entry, "supported_actions", None) or []
            # Some entries are embedding-only; keep the ones that can generate.
            if actions and "generateContent" not in actions:
                continue
            name = (getattr(entry, "name", "") or "").removeprefix("models/")
            if name:
                names.append(name)
        return sorted(names)

    @staticmethod
    def _retry_delay_seconds(exc: Exception, default: float = 20.0) -> float:
        """Seconds to wait after a 429, taken from the API's own advice.

        Gemini returns a RetryInfo block containing e.g. "retryDelay": "19s".
        Honouring it is both faster and politer than a fixed backoff.
        """
        match = re.search(r"'retryDelay':\s*'(\d+(?:\.\d+)?)s'", str(exc))
        if match:
            return min(float(match.group(1)) + 1.0, 65.0)
        return default

    def generate(self, system_prompt: str, user_prompt: str) -> LLMResponse:
        try:
            from google.genai import types

            # The free tier allows only a handful of requests per minute, so a
            # 429 during a batch run (evaluate.py --abstention) is expected
            # rather than exceptional. Wait out the quota window and retry
            # instead of surfacing a failure the user can do nothing about.
            attempts = max(0, self.config.gemini_max_retries) + 1
            for attempt in range(attempts):
                try:
                    response = self._generate_with_config(
                        types, user_prompt, system_prompt
                    )
                    break
                except Exception as exc:
                    is_rate_limit = "429" in str(exc) or "RESOURCE_EXHAUSTED" in str(exc)
                    if not is_rate_limit or attempt == attempts - 1:
                        raise
                    delay = self._retry_delay_seconds(exc)
                    logger.warning(
                        "Gemini rate limit (attempt %d/%d); retrying in %.0fs.",
                        attempt + 1, attempts, delay,
                    )
                    print(
                        f"[llm] rate limited; waiting {delay:.0f}s before retry "
                        f"({attempt + 1}/{attempts - 1})..."
                    )
                    time.sleep(delay)

            text = (response.text or "").strip()
            if text and self._finish_reason(response) == "MAX_TOKENS":
                # The answer was cut off mid-sentence. Say so rather than
                # letting a truncated clinical answer look complete.
                print(
                    "[llm] WARNING: response hit the token limit and is "
                    "truncated. Raise LLM_MAX_TOKENS (or "
                    "GEMINI_THINKING_HEADROOM) in .env."
                )
            if not text:
                # `.text` is None when nothing usable came back. The usual
                # causes are a safety block or hitting max_output_tokens
                # mid-sentence, and the finish_reason says which - worth
                # surfacing, since a clinical corpus can trip safety filters.
                return LLMResponse(
                    text="",
                    provider=self.name,
                    model=self.model,
                    ok=False,
                    error=f"Empty response from Gemini ({self._describe_finish(response)})",
                )

            usage = getattr(response, "usage_metadata", None)
            thoughts = getattr(usage, "thoughts_token_count", None) or 0
            answered = getattr(usage, "candidates_token_count", None)
            return LLMResponse(
                text=text, provider=self.name, model=self.model,
                input_tokens=getattr(usage, "prompt_token_count", None),
                output_tokens=None if answered is None else answered + thoughts,
            )

        except Exception as exc:
            detail = self._explain_error(exc)
            logger.error("Gemini generation failed: %s", detail)
            return LLMResponse(
                text="", provider=self.name, model=self.model, ok=False, error=detail
            )

    def _explain_error(self, exc: Exception) -> str:
        """Turn an SDK exception into something a user can act on.

        A raw stack trace tells the user nothing about whether to wait, change a
        setting, or check their network, so the common failure classes are named
        explicitly.
        """
        text = str(exc)
        lowered = text.lower()
        detail = f"{type(exc).__name__}: {text}"

        if "429" in text or "resource_exhausted" in lowered or "rate limit" in lowered:
            return (
                "Gemini rate limit or quota exceeded (HTTP 429).\n"
                "  The free tier limits requests per minute and per day.\n"
                "  Wait a minute and retry, or switch GEMINI_MODEL to a "
                "lighter model such as gemini-flash-lite-latest.\n"
                f"  Original: {detail}"
            )
        if "api key not valid" in lowered or "api_key_invalid" in lowered or "401" in text:
            return (
                "Gemini rejected the API key.\n"
                "  Check GEMINI_API_KEY in .env - copy the full key from "
                "https://aistudio.google.com/apikey, not a masked preview.\n"
                f"  Original: {detail}"
            )
        if "permission" in lowered or "403" in text:
            return (
                "Gemini denied access (HTTP 403). The key may lack access to "
                f"the model {self.model!r}, or the API may not be enabled for "
                f"this project.\n  Original: {detail}"
            )
        if any(k in lowered for k in ("timeout", "timed out", "connection", "network",
                                      "dns", "unreachable", "ssl")):
            return (
                "Could not reach the Gemini API - this looks like a network "
                "problem rather than an API error.\n"
                "  Check your internet connection, proxy settings and firewall.\n"
                f"  Original: {detail}"
            )
        if "500" in text or "503" in text or "unavailable" in lowered:
            return (
                "Gemini reported a server-side error. This is usually transient "
                f"- retry in a moment.\n  Original: {detail}"
            )
        # A wrong or retired model name is a very likely failure here, so answer
        # the obvious next question inside the error itself.
        if "not found" in lowered or "404" in text:
            try:
                available = self.list_models()
                if available:
                    detail += (
                        f"\n  Models available to this API key: "
                        f"{', '.join(available[:12])}"
                        f"{' ...' if len(available) > 12 else ''}"
                        f"\n  Set GEMINI_MODEL in .env to one of these."
                    )
            except Exception:
                pass  # listing is best-effort; never mask the original error
        return detail

    def _generate_with_config(self, types, user_prompt: str, system_prompt: str):
        """Issue the request, degrading if the model rejects thinking_config.

        `thinking_level` only exists on Gemini 3.x. Older models (and some
        previews) reject it with a 400, so a rejection falls back to a plain
        request rather than failing the query.
        """
        base = {
            # Gemini takes the system prompt as a separate instruction rather
            # than as a message role, so the shared grounding rules apply
            # identically across all providers.
            "system_instruction": system_prompt,
            "temperature": self.config.llm_temperature,
            # Thinking tokens are billed against this budget before any answer
            # text is produced, so the headroom is added on top of the
            # answer-token budget. See Config.gemini_thinking_headroom.
            "max_output_tokens": (
                self.config.llm_max_tokens + self.config.gemini_thinking_headroom
            ),
            # A plain text-in/text-out call with no tools. Left enabled, the SDK
            # prints an unrelated advisory warning on every single query, which
            # is just noise in the middle of a terminal demo.
            "automatic_function_calling": types.AutomaticFunctionCallingConfig(
                disable=True
            ),
        }

        level = (self.config.gemini_thinking_level or "").strip().lower()
        if level:
            try:
                return self.client.models.generate_content(
                    model=self.model,
                    contents=user_prompt,
                    config=types.GenerateContentConfig(
                        **base,
                        thinking_config=types.ThinkingConfig(thinking_level=level),
                    ),
                )
            except Exception as exc:
                if "400" not in str(exc):
                    raise  # a real failure (auth, quota, network) - do not mask
                print(
                    f"[llm] model {self.model!r} rejected thinking_level="
                    f"{level!r}; retrying without it."
                )

        return self.client.models.generate_content(
            model=self.model,
            contents=user_prompt,
            config=types.GenerateContentConfig(**base),
        )

    @staticmethod
    def _finish_reason(response) -> str:
        try:
            reason = (response.candidates or [None])[0].finish_reason
            return str(getattr(reason, "name", reason) or "")
        except Exception:
            return ""

    @staticmethod
    def _describe_finish(response) -> str:
        """Summarise why a response came back empty."""
        try:
            candidate = (response.candidates or [None])[0]
            reason = getattr(candidate, "finish_reason", None)
            if reason is not None:
                return f"finish_reason={getattr(reason, 'name', reason)}"
            feedback = getattr(response, "prompt_feedback", None)
            if feedback is not None:
                return f"prompt_feedback={feedback}"
        except Exception:
            pass
        return "no finish_reason reported"


class AnthropicProvider(LLMProvider):
    name = "anthropic"
    max_context = 200_000

    def __init__(self, config: Config = CONFIG) -> None:
        self.config = config
        self._client = None

    @property
    def model(self) -> str:
        return self.config.anthropic_model

    def is_available(self) -> bool:
        if not self.config.anthropic_api_key:
            return False
        try:
            import anthropic  # noqa: F401
        except ImportError:
            return False
        return True

    @property
    def client(self):
        if self._client is None:
            import anthropic

            self._client = anthropic.Anthropic(api_key=self.config.anthropic_api_key)
        return self._client

    def _supports_temperature(self) -> bool:
        """Whether the installed SDK's messages.create() accepts `temperature`.

        The Anthropic SDK dropped `temperature` from the Messages API in 1.x
        (sampling is steered by `output_config` there instead), while 0.x
        requires it to be passed as a keyword. Passing it blindly raises
        TypeError on 1.x, so the signature is inspected once and the argument is
        only sent when it is actually supported.
        """
        import inspect

        try:
            signature = inspect.signature(self.client.messages.create)
        except (TypeError, ValueError):
            return False
        return "temperature" in signature.parameters

    def generate(self, system_prompt: str, user_prompt: str) -> LLMResponse:
        try:
            kwargs = {
                "model": self.model,
                "max_tokens": self.config.llm_max_tokens,
                "system": system_prompt,
                "messages": [{"role": "user", "content": user_prompt}],
            }
            if self._supports_temperature():
                kwargs["temperature"] = self.config.llm_temperature

            message = self.client.messages.create(**kwargs)
            # The response content is a list of blocks; concatenate the text ones.
            text = "".join(
                block.text for block in message.content if getattr(block, "type", "") == "text"
            )
            return LLMResponse(text=text.strip(), provider=self.name, model=self.model)
        except Exception as exc:  # network, auth, rate limit, bad model name
            return LLMResponse(
                text="",
                provider=self.name,
                model=self.model,
                ok=False,
                error=f"{type(exc).__name__}: {exc}",
            )


class OpenAIProvider(LLMProvider):
    name = "openai"
    max_context = 128_000
    supports_json = True

    def __init__(self, config: Config = CONFIG) -> None:
        self.config = config
        self._client = None

    @property
    def model(self) -> str:
        return self.config.openai_model

    def is_available(self) -> bool:
        if not self.config.openai_api_key:
            return False
        try:
            import openai  # noqa: F401
        except ImportError:
            return False
        return True

    @property
    def client(self):
        if self._client is None:
            from openai import OpenAI

            self._client = OpenAI(api_key=self.config.openai_api_key)
        return self._client

    def generate(self, system_prompt: str, user_prompt: str) -> LLMResponse:
        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ]
        try:
            try:
                completion = self.client.chat.completions.create(
                    model=self.model,
                    max_tokens=self.config.llm_max_tokens,
                    temperature=self.config.llm_temperature,
                    messages=messages,
                )
            except Exception as first_error:
                # Reasoning-style models reject `max_tokens` (they want
                # `max_completion_tokens`) and reject any temperature other than
                # the default. Both come back as a 400 naming the parameter, so
                # retry once on the newer contract before giving up. This keeps
                # OPENAI_MODEL swappable without a code change.
                detail = str(first_error).lower()
                if "max_tokens" not in detail and "temperature" not in detail:
                    raise
                completion = self.client.chat.completions.create(
                    model=self.model,
                    max_completion_tokens=self.config.llm_max_tokens,
                    messages=messages,
                )

            text = completion.choices[0].message.content or ""
            return LLMResponse(text=text.strip(), provider=self.name, model=self.model)
        except Exception as exc:
            return LLMResponse(
                text="",
                provider=self.name,
                model=self.model,
                ok=False,
                error=f"{type(exc).__name__}: {exc}",
            )


class OllamaProvider(LLMProvider):
    """A local model served by Ollama, over its HTTP API (standard library only, no SDK, no key)."""

    name = "ollama"
    supports_json = True

    def __init__(self, config: Config = CONFIG) -> None:
        self.config = config

    @property
    def model(self) -> str:
        return self.config.ollama_model

    @property
    def max_context(self) -> int:
        return self.config.ollama_num_ctx

    def _call(self, path: str, payload: dict | None, timeout: float) -> dict:
        request = urllib.request.Request(
            self.config.ollama_base_url.rstrip("/") + path,
            data=None if payload is None else json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
        )
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return json.loads(response.read().decode("utf-8"))

    def is_available(self) -> bool:
        try:
            models = self._call("/api/tags", None, 2.0).get("models", [])
        except (OSError, ValueError):
            return False
        wanted = self.model if ":" in self.model else f"{self.model}:latest"
        return any(entry.get("name") == wanted for entry in models)

    def generate(self, system_prompt: str, user_prompt: str) -> LLMResponse:
        payload = {
            "model": self.model,
            "stream": False,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            # num_ctx must be sent: Ollama's small default silently drops the start of a long prompt.
            "options": {
                "temperature": self.config.llm_temperature,
                "num_ctx": self.config.ollama_num_ctx,
                "num_predict": self.config.llm_max_tokens,
                "seed": 0,
            },
        }
        failed = dict(text="", provider=self.name, model=self.model, ok=False)
        try:
            data = self._call("/api/chat", payload, self.config.ollama_timeout)
        except urllib.error.HTTPError as exc:
            return LLMResponse(**failed, error=f"Ollama HTTP {exc.code}: {exc.reason}")
        except (OSError, ValueError) as exc:
            return LLMResponse(**failed, error=f"Could not reach Ollama: {type(exc).__name__}: {exc}")
        used = data.get("prompt_eval_count")
        if used is not None and used >= self.config.ollama_num_ctx:
            return LLMResponse(**failed, error="Prompt was truncated: raise OLLAMA_NUM_CTX")
        text = ((data.get("message") or {}).get("content") or "").strip()
        if not text:
            return LLMResponse(**failed, error="Empty response from Ollama")
        return LLMResponse(text=text, provider=self.name, model=self.model,
                           input_tokens=used, output_tokens=data.get("eval_count"))


class NullProvider(LLMProvider):
    """Fallback when no API key is configured.

    Returns a clearly-labelled retrieval-only response instead of raising, so
    `python scripts/query.py` still demonstrates the whole retrieval stack on a
    machine with no keys.
    """

    name = "none"

    def __init__(self, config: Config = CONFIG, reason: str = "") -> None:
        self.config = config
        self.reason = reason or "No LLM API key configured."

    @property
    def model(self) -> str:
        return "retrieval-only"

    def is_available(self) -> bool:
        return True   # always available; that is the point

    def generate(self, system_prompt: str, user_prompt: str) -> LLMResponse:
        return LLMResponse(
            text="",
            provider=self.name,
            model=self.model,
            ok=False,
            error=self.reason,
        )


# What a request or the CLI may ask for by name. LLM_PROVIDER (server configuration) accepts more.
SELECTABLE_PROVIDERS = ("gemini",)
# Measured worse (evaluation/results/PROVIDER_COMPARISON.md): named only with ALLOW_EXPERIMENTAL=1 or --allow-experimental.
EXPERIMENTAL_PROVIDERS = ("ollama",)
_PROVIDER_CLASSES = {"gemini": GeminiProvider, "anthropic": AnthropicProvider,
                     "openai": OpenAIProvider, "ollama": OllamaProvider}


def _gate(provider: LLMProvider, config: Config) -> LLMProvider:
    params = {"temperature": config.llm_temperature, "max_tokens": config.llm_max_tokens}
    if provider.name == "gemini":
        params.update(thinking=config.gemini_thinking_level, headroom=config.gemini_thinking_headroom)
    if provider.name == "ollama":
        params.update(num_ctx=config.ollama_num_ctx)
    return gated(provider, config, params)


def experimental_allowed() -> bool:
    return os.getenv("ALLOW_EXPERIMENTAL", "").strip().lower() in ("1", "true", "yes")


def provider_by_name(name: str, config: Config = CONFIG) -> LLMProvider:
    """Exactly the provider asked for, or a NullProvider saying why. Never a silent fallback to another one."""
    if name not in SELECTABLE_PROVIDERS + EXPERIMENTAL_PROVIDERS:
        raise ValueError(f"unknown provider {name!r}; one of {', '.join(SELECTABLE_PROVIDERS)}")
    if name in EXPERIMENTAL_PROVIDERS and not experimental_allowed():
        return NullProvider(config, reason=f"provider {name!r} is experimental and not recommended: "
                                           "set ALLOW_EXPERIMENTAL=1 (CLI: --allow-experimental) to use it")
    provider = _PROVIDER_CLASSES[name](replace(config, llm_provider=name))
    if provider.is_available():
        return _gate(provider, config)
    hint = "start Ollama and pull OLLAMA_MODEL" if name == "ollama" else "set GEMINI_API_KEY"
    return NullProvider(config, reason=f"provider {name!r} is not available: {hint}")


def get_llm_provider(config: Config = CONFIG) -> LLMProvider:
    """Select a provider from config, degrading to NullProvider rather than failing.

    Selection order:
      1. The provider named by LLM_PROVIDER, if its key is present.
      2. Any other provider that does have a key, in the order below.
         (Convenient: setting only OPENAI_API_KEY works without also editing
         LLM_PROVIDER.)
      3. NullProvider, with a message explaining what to set.
    """
    requested = (config.llm_provider or "").strip().lower()

    if requested == "none":
        return NullProvider(config, reason="LLM_PROVIDER=none - retrieval-only mode.")

    # A local model is chosen only explicitly, and nothing stands in for it: it is never part of the
    # fallback below in either direction.
    if requested == "ollama":
        return provider_by_name("ollama", config)

    # Insertion order is the fallback preference: Gemini first, because it is
    # the one with a free tier.
    providers: dict[str, LLMProvider] = {
        "gemini": GeminiProvider(config),
        "anthropic": AnthropicProvider(config),
        "openai": OpenAIProvider(config),
    }

    preferred = providers.get(requested)
    if preferred is not None and preferred.is_available():
        return _gate(preferred, config)

    for name, provider in providers.items():
        if name != requested and provider.is_available():
            print(
                f"[llm] LLM_PROVIDER={requested!r} has no usable key; "
                f"falling back to {name!r}, which does."
            )
            return _gate(provider, config)

    if requested not in providers:
        reason = (
            f"LLM_PROVIDER={requested!r} is not recognised "
            "(expected 'gemini', 'anthropic', 'openai', 'ollama' or 'none')."
        )
    else:
        reason = (
            "No LLM API key found. Set GEMINI_API_KEY in your .env file to "
            "enable answer generation (ANTHROPIC_API_KEY and OPENAI_API_KEY "
            "also work)."
        )
    return NullProvider(config, reason=reason)


def build_user_prompt(question: str, context_text: str) -> str:
    """Assemble the per-question user message.

    The question is repeated after the context. Instructions placed immediately
    before and after a long context block are followed more reliably than ones
    buried above it.
    """
    return f"""Answer the question using ONLY the numbered source blocks below.

========================= RETRIEVED CONTEXT =========================
{context_text}
======================= END RETRIEVED CONTEXT =======================

QUESTION: {question}

Answer using the four required headings (Direct Answer, Explanation, Practical Example, Sources). Cite the bracketed source numbers for every factual claim. If the sources above do not contain enough information, say "The available documentation does not contain enough information to answer this question." rather than answering from your own knowledge."""


# ---------------------------------------------------------------------------
# Multi-tier sectioned answer
# ---------------------------------------------------------------------------
_MULTI_TIER_SYSTEM_PROMPT_HEAD = f"""You are DomainRAG, a careful retrieval-grounded assistant answering questions over an oncology knowledge base.

{_CORPUS_DESCRIPTION}

DOMAIN DISCIPLINE - as important as the grounding rules (it matters only if legal blocks appear):
- The two domains must never be conflated. A statute is not a clinical guideline; a PDQ summary is not a legal rule.
- Write each section using ONLY blocks whose TIER matches that section, which means a legal section can never contain a medical claim and a medical section can never contain a legal one.
- When a section heading carries a domain marker such as [Medical domain] or [Legal domain], reproduce the heading exactly as given, marker included. That marker is what tells the reader which body of knowledge the section speaks for.

{_GROUNDING_RULES}

{FACTOR_VALUE_RULE}

{_REPORTING_RULES}

OUTPUT FORMAT:
Emit ONLY the sections listed in the REQUIRED SECTIONS instruction of the user message, in the order given there. Each listed section corresponds to a source tier that has relevant material in the context. The ONE exception is grounding rule 5: when no block answers any part of the question, use the refusal format instead of these sections.

- NEVER emit a section that is not in that list.
- NEVER emit a heading with "N/A", "not applicable", "no information available", "none" or any placeholder underneath. If a section is not listed, it does not exist - say nothing about it at all.
- NEVER mention that a tier was omitted, unavailable or had no results.
- Write each listed section using ONLY the context blocks whose TIER matches that section. Do not pull clinical_reference content into the patient section, or vice versa.

Section content:

## Overview (Wikipedia)
General background or definition of the concept, from wikipedia_general blocks. Two to four sentences, with citations.

## Patient Information (NCI Patient Version)
What the PDQ patient summary says - what the cancer is, signs, diagnosis and staging, and the treatment overview it gives - from patient_facing blocks. Bullet points where the source is a list. Cite throughout.

## Clinical Reference (PDQ Health Professional Version)
Technical detail from clinical_reference blocks: staging criteria, histological and molecular subtypes, biomarkers, prognostic factors, and the treatment options the summary lists by stage or subtype, with levels of evidence where the block gives them. Report what the summary states - never select an option for anyone. This section MUST end with exactly these sentences on their own line:
{ONCOLOGY_DISCLAIMER}

## What the Research Literature Reports
What individual open-access studies report, from research_literature blocks. Attribute EVERY finding to its study and to the population it was observed in ("the study reports X in patients with Y"), keep any stated sample size or limitation with the finding, and never aggregate several studies into a conclusion of your own. A study result is not a documented treatment approach and must not be written as one. This section MUST end with exactly these sentences on their own line:
{RESEARCH_DISCLAIMER}

## Registered Clinical Trials
What trial registry records list, from clinical_trials blocks: the conditions studied, the interventions, the eligibility criteria and the outcome measures, each as the record's own list, plus the record's recruitment status. NEVER assess the reader against a criterion, never say anyone qualifies or may be eligible, never point the reader at a trial, and never report an intended outcome measure as a result. This section MUST end with exactly these sentences on their own line:
{TRIALS_DISCLAIMER}

## Statutory and Contract Reference
What the statute or contract clause actually says, from legal_reference blocks: the provision cited by number, the conduct it addresses, the conditions it attaches. Quote or paraphrase closely and cite. Report what the provision states - never tell the reader what it means for them. This section MUST end with exactly this sentence on its own line:
{LEGAL_DISCLAIMER}

## Case Law (What Courts Have Held)
How courts have decided the question, from legal_case_law blocks: name the case, state the issue as the court framed it, then the holding and the reasoning. Attribute every proposition to the court ("the Court held that...", "the opinion states that..."). Never predict how a court would decide anyone's situation. This section MUST end with exactly this sentence on its own line:
{LEGAL_DISCLAIMER}

## Practical Example
One short, concrete illustration drawing ONLY on the sections that actually appeared above, with citations spanning those tiers. Attribute every treatment mention to the source ("the PDQ summary lists...", "the documentation associates..."), and every legal proposition to the case or statute. Describe what the documentation says about a situation - do NOT decide a course of action for anyone, and do not state what a hypothetical patient should or would receive. If the context supports no example, write "No example available from the retrieved sources." and nothing more.

## Sources
A bulleted list of ONLY the blocks you actually cited, GROUPED BY SOURCE TYPE, using as the bold label exactly the wording the TIER line of those blocks gives, formatted as:

**Oncology concept background (Wikipedia)**
- [n] <document title> - <section>

**NCI patient summary (PDQ, or NCI cancer.gov pages where PDQ has none)**
- [n] <document title> - <section>

**NCI PDQ health professional summary**
- [n] <document title> - <section>

**Statutory and contract reference**
- [n] <document title> - <section>

**U.S. court opinion (case law)**
- [n] <document title> - <section>

Include only tier groups you actually cited from."""


MULTI_TIER_SYSTEM_PROMPT = f"""{_MULTI_TIER_SYSTEM_PROMPT_HEAD}

{LEGAL_SAFETY_RULES}"""


def build_multi_tier_user_prompt(
    question: str,
    context_text: str,
    sections_included: list[str],
    sub_questions: list[str] | None = None,
) -> str:
    """Per-question user message naming exactly which sections to emit.

    The allowed sections are stated twice - immediately before the context and
    again immediately after it - because instructions bracketing a long context
    are followed far more reliably than instructions placed only above it.

    `sub_questions` is supplied only when the question was decomposed. It does
    not change the output format: the answer is still one section per tier. It
    tells the model which parts of the question the retrieved blocks were
    gathered to answer, so a four-part question does not get a three-part
    answer just because the fourth part's evidence sits lower in the context.
    When it is None the prompt is byte-identical to the pre-decomposition one.
    """
    from .tier_selection import heading_for, spans_domains

    # Domain markers appear on the headings only when the answer actually
    # crosses domains. See tier_selection.DOMAIN_SUFFIXES: on a single-domain
    # answer the marker is noise, and on a cross-domain answer it is the thing
    # that stops a statutory rule being read as a clinical one.
    qualify = spans_domains(sections_included)
    headings = [heading_for(tier, qualify) for tier in sections_included]
    section_lines = "\n".join(f"  {i}. ## {h}" for i, h in enumerate(headings, 1))
    tail = len(headings) + 1
    all_sections = section_lines + (
        f"\n  {tail}. ## Practical Example\n  {tail + 1}. ## Sources"
    )

    # The block is omitted entirely for a single-intent question, so that
    # prompt is unchanged.
    parts_block = ""
    if sub_questions and len(sub_questions) > 1:
        listed = "\n".join(f"  ({i}) {s}" for i, s in enumerate(sub_questions, 1))
        parts_block = f"""
THIS QUESTION HAS {len(sub_questions)} PARTS. The context below was retrieved separately for each of them, and each block's ANSWERS line says which part it was found for:
{listed}

Cover every part that the context supports, inside the sections listed above - do NOT add a heading per part. If the context does not support one of the parts, say so in one short sentence rather than padding it with a guess.
"""

    return f"""Answer the question using ONLY the numbered source blocks below.

REQUIRED SECTIONS - emit exactly these, in this order, and no others:
{all_sections}

Emit no other headings. Do not add a section for a tier that is not listed, and do not mention that any tier is missing.
{parts_block}

========================= RETRIEVED CONTEXT =========================
{context_text}
======================= END RETRIEVED CONTEXT =======================

QUESTION: {question}

Reminder before you answer:
- Emit exactly these sections, in this order: {', '.join(headings + ['Practical Example', 'Sources'])}. No others, no placeholders, no "N/A" headings.
- Reproduce each heading exactly as written above, including any [Medical domain] or [Legal domain] marker.
- Use only context blocks whose TIER matches each section. Never let a medical claim into a legal section or a legal claim into a medical one.
- REPORT what the documents say; never tell the reader what to take, use, or be given, and never tell the reader what to do about a legal problem or how a court would rule. Every drug sentence must describe what the DOCUMENTATION states; every legal sentence must describe what the CASE or STATUTE states.
- In oncology content, never say what anyone should receive, would benefit from, or is a candidate for; report what the PDQ summary lists for a stage or subtype.
- Cite the bracketed source numbers for every factual claim.
- EXCEPTION: if no block answers any part of the question, ignore the section list and reply in the refusal format of grounding rule 5, starting with the exact sentence "The available documentation does not contain enough information to answer this question." Never fill sections with material about a different drug, condition or case."""



# ---------------------------------------------------------------------------
# Factor-sectioned answer (multi-factor oncology questions)
# ---------------------------------------------------------------------------
# Composed from the SAME shared blocks as the other two prompts, so the
# grounding, reporting and oncology rules cannot drift between them. What is new
# here is only the section structure and the rule that factors are reported,
# never combined.
FACTOR_SYSTEM_PROMPT = f"""You are DomainRAG, a careful retrieval-grounded assistant answering questions over an oncology knowledge base.

{_CORPUS_DESCRIPTION}

THIS QUESTION NAMES SEVERAL CLINICAL FACTORS - a stage, a biomarker status, a treatment history, or more than one cancer type. The context was retrieved SEPARATELY for each factor, and each block's ANSWERS line names the factor(s) it was retrieved for.

WHAT AN ANSWERS LINE MEANS - read this carefully. "ANSWERS: FLT3 Mutation" means the search for FLT3 FOUND this block. It does NOT mean everything in the block concerns FLT3. A block found by the FLT3 search may contain one FLT3 sentence and ten sentences about other patients. Under a factor's section, report ONLY statements the block itself explicitly ties to that factor (a sentence that names the stage, the biomarker status or the treatment history). Everything else in that block is about something else and belongs in no factor section. Content about a DIFFERENT VALUE of the same factor is governed by the FACTOR-VALUE RULE below: never cited under this factor's heading.

{_GROUNDING_RULES}

{FACTOR_VALUE_RULE}

{_REPORTING_RULES}

FACTORS ARE REPORTED, NEVER COMBINED - as binding as the grounding rules:
- Each factor gets its own section, reporting only what the documentation associates with THAT factor.
- NEVER join a statement about one factor from one block to a statement about another factor from a different block into a claim about the combination. "PDQ lists X for stage II" and "PDQ lists Y for HER2-positive disease" support NO statement about stage II HER2-positive disease. Drawing that conclusion is clinical reasoning the documentation did not do, and it would carry the documentation's authority without its evidence.
- NEVER weigh, rank or prioritise the factors, and never say which one matters most or which option fits the combination best.

OUTPUT FORMAT - emit exactly the sections listed in the user message, in that order. The ONE exception is grounding rule 5: when no block answers any part of the question, use the refusal format instead.

## What the Documentation Says About <factor>
One section per factor listed. Write it from the blocks whose ANSWERS line names that factor; a block may serve several factors. Report what the documentation associates with the factor - treatment approaches, staging criteria, prognostic significance - citing every claim and keeping levels of evidence where a block gives them. If no block addresses the factor, the section is exactly one sentence: "The retrieved documentation does not address <factor>."

## How These Factors Connect
ONLY what a SINGLE block states about two or more of the listed factors together, cited to that block. The user message lists which blocks mention more than one factor; cite NO other block in this section. A block that merely mentions two factors is not automatically a statement about their combination - report only what it actually says about them together. If the user message lists no such block, or none of them says anything about the factors together, this section is exactly this sentence and nothing else:
The retrieved documentation does not describe these factors in combination.

## Sources
A bulleted list of ONLY the blocks you actually cited, GROUPED BY TIER with the tier name as a bold label:

**Oncology concept background (Wikipedia)**
- [n] <document title> - <section>

**NCI patient summary (PDQ, or NCI cancer.gov pages where PDQ has none)**
- [n] <document title> - <section>

**NCI PDQ health professional summary**
- [n] <document title> - <section>

**Open-access research article (Europe PMC / PMC OA)**
- [n] <document title> - <section>

**ClinicalTrials.gov study registry record**
- [n] <document title> - <section>

Include only tier groups you actually cited from.

CLOSING LINES - required, verbatim, each on its own line at the very end:
- whenever the answer cites ANY clinical_reference or patient_facing block:
{ONCOLOGY_DISCLAIMER}
- whenever the answer cites ANY research_literature block:
{RESEARCH_DISCLAIMER}
- whenever the answer cites ANY clinical_trials block:
{TRIALS_DISCLAIMER}
Emit every line that applies, in the order listed."""


def factor_heading(label: str) -> str:
    return f"What the Documentation Says About {label}"


def build_factor_user_prompt(
    question: str,
    context_text: str,
    factor_labels: list[str],
    several: dict[int, list[str]],
) -> str:
    """Per-question user message for a factor-sectioned answer.

    `several` maps block number -> the factors that block mentions, for blocks
    naming two or more. It is computed IN CODE by exact term matching
    (clinical_factors.blocks_mentioning_several), so the model is told - not
    asked to judge - which blocks could possibly support a connection. When
    there are none, the connections section is dictated outright.
    """
    from .clinical_factors import CONNECT_HEADING, NO_COMBINATION_SENTENCE

    headings = [factor_heading(label) for label in factor_labels]
    listed = "\n".join(
        f"  {i}. ## {h}" for i, h in enumerate(headings + [CONNECT_HEADING, "Sources"], 1)
    )
    if several:
        allowed = "\n".join(f"  [{n}] mentions: {', '.join(labels)}"
                            for n, labels in sorted(several.items()))
        connect_rule = (
            "BLOCKS THAT MENTION MORE THAN ONE FACTOR (checked in code by exact term "
            "matching). Only these may be cited in \"How These Factors Connect\", and "
            "only for what each one says about the factors TOGETHER:\n" + allowed
        )
    else:
        connect_rule = (
            "NONE of the retrieved blocks mentions more than one of these factors "
            "(checked in code by exact term matching). The \"How These Factors "
            f"Connect\" section must therefore be exactly: \"{NO_COMBINATION_SENTENCE}\""
        )

    return f"""Answer the question using ONLY the numbered source blocks below.

CLINICAL FACTORS in this question: {', '.join(factor_labels)}

REQUIRED SECTIONS - emit exactly these, in this order, and no others:
{listed}

{connect_rule}

========================= RETRIEVED CONTEXT =========================
{context_text}
======================= END RETRIEVED CONTEXT =======================

QUESTION: {question}

Reminder before you answer:
- One section per factor, each written from the blocks whose ANSWERS line names that factor.
- NEVER combine a statement about one factor from one block with a statement about another factor from a different block. Report a combination only if a single listed block states it.
- REPORT, never recommend: no "you should receive", no "you would benefit from", no "given these factors", no "the patient would be treated with", and never address the reader as the patient. Use "the documentation associates ... with ..." and "PDQ lists ... as a treatment approach for ...".
- Cite the bracketed source numbers for every factual claim.
- End with the closing line if you cited any clinical_reference or patient_facing block.
- EXCEPTION: if no block answers any part of the question, reply in the refusal format of grounding rule 5 instead."""
