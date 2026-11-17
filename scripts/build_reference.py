"""
Build the reference section: resolve placeholders, generate what can be
generated, and refuse to produce a page containing a stale fact.

    python scripts/build_reference.py
    python scripts/build_reference.py --check      # validate, write nothing

Reads:
  docs/reference/<topic>.<depth>.md   authored content with frontmatter
  docs/reference/glossary.yml         one source for every term
  src/config.py, service/core/config.py, the OpenAPI schema, and the
  measurement JSON under evaluation/results/

Writes:
  web/src/reference/content.json      everything the UI renders
  web/src/reference/search-index.json a client-side search index
  docs/reference/_generated/*.md      the generated topics, for review

WHY THE BUILD IS ALLOWED TO FAIL
--------------------------------
A reference section exists for readers who cannot check the numbers
themselves. That makes a silently stale number worse here than anywhere else
in the project, and this codebase has already shipped two: the README claimed
85,624 chunks against a real 85,153, and 424 unit tests against a collected
969. Both were caught by a test comparing prose with JSON.

So facts are not typed. A page writes `{{corpus.documents}}` and this script
resolves it, or the build stops. There is no fallback rendering and no
"unknown" - a page that fails to build is a far smaller problem than a page
that misinforms.

Four refusals, in the order they tend to fire:

  1. An unresolved placeholder.
  2. A hand-typed number that looks like a measurement. Checked by pattern,
     reported with the line, because the rule is not "use placeholders where
     convenient" - it is that a changeable fact must not be typed at all.
  3. An evaluation value without its sample size, or a synthetic-set value
     without its label. The resolver always emits both, so this fires on
     hand-typed text that evades rule 2.
  4. A single "refusal rate". Gate-only and end-to-end refusal measure
     different layers; this project's earlier write-ups were corrected for
     conflating them, and the build will not let a page do it again.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from src.claims_lint import find_unsupported  # noqa: E402
from src.reference_data import (  # noqa: E402
    PlaceholderError,
    Resolved,
    config_fields,
    resolve,
)

REFERENCE_DIR = ROOT / "docs" / "reference"
GENERATED_DIR = REFERENCE_DIR / "_generated"
WEB_OUT = ROOT / "web" / "src" / "reference"

DEPTHS = ("small", "medium", "large")

# Topics at every depth, in reading order.
CORE_TOPICS = (
    "what-this-is",
    "how-to-read-an-answer",
    "tiers",
    "citations",
    "refusals",
    "safety-boundaries",
    "ask-better-questions",
    "compare-methods",
    "evidence-trace",
    "corpus-and-sources",
    "evaluation",
    "limitations",
    "explain-more",
    "glossary",
    "faq",
)

# Large-only topics, for engineers.
LARGE_ONLY_TOPICS = (
    "pipeline",
    "fusion-rrf",
    "gates",
    "configuration",
    "api",
    "index-lifecycle",
    "what-is-different",
    "changelog",
)

ALL_TOPICS = CORE_TOPICS + LARGE_ONLY_TOPICS

# Topics whose body is generated rather than authored.
GENERATED_TOPICS = {"configuration": "large", "api": "large", "glossary": None}

# Hyphens are REQUIRED in the character class. Without them
# `{{example.compare-methods.movement}}` did not match, so it was never
# resolved, never reported as unresolved, and sat in six pages as literal
# text - a placeholder that silently stays literal is precisely the failure
# this whole mechanism exists to prevent. `ANY_PLACEHOLDER_RE` is the loose
# pattern used to assert nothing brace-wrapped survives a render, so a
# too-narrow expression pattern can never hide a leftover again.
PLACEHOLDER_RE = re.compile(r"\{\{\s*([a-zA-Z0-9_.\-]+)\s*\}\}")
ANY_PLACEHOLDER_RE = re.compile(r"\{\{.*?\}\}", re.DOTALL)

# ---------------------------------------------------------------- rule 2
# A decimal or a thousands-separated integer sitting near a word that means
# "measurement". Deliberately narrow: version strings, config values rendered
# by placeholders, and ordinary prose numbers like "three tiers" must not
# trip it.
METRIC_WORDS = (
    "recall", "precision", "mrr", "hit rate", "hit-rate", "accuracy",
    "refusal", "false-block", "false block", "p95", "p50", "latency",
    "regression rate", "interval", "ci ",
)
SUSPICIOUS_NUMBER_RE = re.compile(r"(?<![\w.$/-])(\d+\.\d+|\d{1,3}(?:,\d{3})+)(?![\w./-])")

# ---------------------------------------------------------------- rule 4
BARE_REFUSAL_RE = re.compile(
    r"\brefusal rate\b(?!.*(gate[- ]only|end[- ]to[- ]end))", re.IGNORECASE
)

# Two kinds of banned phrasing, treated differently, because negation does
# different things to them.
#
# ADVICE phrasing addresses the reader. "We do not recommend X" still reads as
# a recommendation to someone skimming, and a reference page has no business
# containing the construction at all - so these are banned even in a negation,
# and a page that wants to say the tool avoids advice must find other words.
ADVICE_PHRASES = (
    "you should",
    "we recommend",
    "i recommend",
    "recommended treatment",
    "you qualify",
    "you may be eligible",
    "you are eligible",
    "best treatment",
    "your best option",
)

# CLAIM phrasing is about the system. "Not clinically validated" is the
# disclosure the project is required to make, and banning it outright would
# force every page to say something weaker than the truth. So these are banned
# only when NOT negated - an unqualified "clinically validated" is a claim
# this project cannot support, and "not clinically validated" is the honest
# statement of the same fact.
CLAIM_PHRASES = (
    "is accurate",
    "is reliable",
    "highly accurate",
    "clinically validated",
    "clinically verified",
    "medically reviewed",
)

NEGATIONS = ("not ", "no ", "never ", "nor ", "without ", "n't ", "lacks ")

BANNED_PHRASES = ADVICE_PHRASES + CLAIM_PHRASES


@dataclass
class Page:
    topic: str
    depth: str
    title: str
    summary: str
    audience: str
    last_verified: str
    depends_on: list[str] = field(default_factory=list)
    body: str = ""
    words: int = 0
    reading_grade: float = 0.0
    placeholders: list[str] = field(default_factory=list)
    generated: bool = False
    next_depth: str | None = None
    anchors: list[dict[str, str]] = field(default_factory=list)


class BuildError(Exception):
    """A refusal. Carries every problem found, not just the first."""


# ==========================================================================
# Reading level
# ==========================================================================
def reading_grade(text: str) -> float:
    """Flesch-Kincaid grade level.

    Implemented here rather than pulled in as a dependency: it is a formula
    over three counts, and the brief asks for it as a REPORTED figure, not a
    gate. Treated as an indicator - it has no idea that "trastuzumab" is a
    word a reader may well know in this context, and it penalises every
    clinical term as if it were jargon.
    """
    prose = re.sub(r"`[^`]*`", " ", text)
    prose = re.sub(r"\|.*\|", " ", prose)
    prose = re.sub(r"[#>*_\[\]()]", " ", prose)
    sentences = [s for s in re.split(r"[.!?]+", prose) if s.strip()]
    words = re.findall(r"[A-Za-z][A-Za-z'-]*", prose)
    if not sentences or not words:
        return 0.0

    def syllables(word: str) -> int:
        word = word.lower()
        groups = re.findall(r"[aeiouy]+", word)
        count = len(groups)
        if word.endswith("e") and count > 1:
            count -= 1
        return max(1, count)

    total_syllables = sum(syllables(word) for word in words)
    words_per_sentence = len(words) / len(sentences)
    syllables_per_word = total_syllables / len(words)
    return round(0.39 * words_per_sentence + 11.8 * syllables_per_word - 15.59, 1)


# ==========================================================================
# Frontmatter
# ==========================================================================
def split_frontmatter(text: str, where: str) -> tuple[dict[str, Any], str]:
    import yaml

    if not text.startswith("---"):
        raise BuildError(f"{where}: no frontmatter block")
    parts = text.split("---", 2)
    if len(parts) < 3:
        raise BuildError(f"{where}: frontmatter is not closed with ---")
    try:
        meta = yaml.safe_load(parts[1]) or {}
    except yaml.YAMLError as exc:
        raise BuildError(f"{where}: frontmatter is not valid YAML: {exc}") from exc
    return meta, parts[2].lstrip("\n")


# ==========================================================================
# Placeholder resolution
# ==========================================================================
def render(text: str, where: str, problems: list[str]) -> tuple[str, list[str], list[Resolved]]:
    used: list[str] = []
    resolved_values: list[Resolved] = []

    def replace(match: re.Match[str]) -> str:
        expression = match.group(1)
        try:
            value = resolve(expression)
        except PlaceholderError as exc:
            problems.append(f"{where}: {{{{{expression}}}}} - {exc}")
            return match.group(0)
        used.append(expression)
        resolved_values.append(value)
        return value.text

    return PLACEHOLDER_RE.sub(replace, text), used, resolved_values


# ---------------------------------------------------------------- rule 2b
# v1.1: a FIGURE typed into prose, not only a decimal beside a metric word.
# "199 questions", "4 of 10", "37%", "0.58 logits", "115 of 197" are all
# figures that go stale or were never traced. Structural numbers are not:
# list numbering, "-1 to 1" score ranges, "p95" and the word forms ("three
# tiers") are definitional and pass.
FIGURE_RES = (
    re.compile(r"(?<![\w.])\d[\d,]*\s+of\s+\d[\d,]*\b"),            # 4 of 10
    re.compile(r"(?<![\w.])(?!95%)\d[\d,]*(?:\.\d+)?%"),                     # 37%
    re.compile(r"(?<![\w.])\d[\d,]*(?:\.\d+)?[- ](?:questions?|documents?|answers?|"
               r"queries|chunks?|citations?|logits?|passages?|labels?|vectors?|"
               r"concurrent|seconds?|ms|minutes?)\b", re.IGNORECASE),    # 199 questions
    re.compile(r"(?<![\w.])\d{2,}(?:,\d{3})*\b(?![.\-\w])\s+(?:fixed|verified|"
               r"multi-factor|unanswerable|model-written|hand-written)", re.IGNORECASE),
)
# History is a dated record of what was true then, with its evidence file
# named; it is the one page where past figures are the content.
FIGURE_EXEMPT_PAGES = ("changelog.large.md",)


def check_hand_typed_figures(body: str, where: str, problems: list[str]) -> None:
    if where in FIGURE_EXEMPT_PAGES:
        return
    in_code = False
    for line_number, line in enumerate(body.splitlines(), start=1):
        if line.lstrip().startswith("```"):
            in_code = not in_code
            continue
        if in_code or line.lstrip().startswith(("<!--", "#", "|")) and False:
            continue
        stripped = PLACEHOLDER_RE.sub("", line)
        stripped = re.sub(r"`[^`]*`", "", stripped)
        for pattern in FIGURE_RES:
            match = pattern.search(stripped)
            if match:
                problems.append(
                    f"{where}:{line_number}: hand-typed figure {match.group(0)!r}. "
                    "Figures come from placeholders (release.*, eval.*, corpus.*); "
                    "reword without the figure if none exists."
                    + "\n    " + line.strip()[:120]
                )
                break


def check_hand_typed_numbers(body: str, where: str, problems: list[str]) -> None:
    """Rule 2: a measurement-looking number typed into the prose.

    Runs on the AUTHORED text, before placeholders are substituted, so the
    values a placeholder legitimately produces are not mistaken for typing.
    """
    for number, line_number, line in _numbers_with_lines(body):
        context = line.lower()
        if any(word in context for word in METRIC_WORDS):
            problems.append(
                f"{where}:{line_number}: hand-typed number {number!r} next to a "
                f"measurement word. Use a placeholder - the facts in this "
                f"reference must not be typed.\n    {line.strip()[:120]}"
            )


def _numbers_with_lines(body: str):
    for line_number, line in enumerate(body.splitlines(), start=1):
        if line.lstrip().startswith(("<!--", "#")):
            continue
        # Skip lines that are entirely a placeholder expansion target.
        stripped = PLACEHOLDER_RE.sub("", line)
        for match in SUSPICIOUS_NUMBER_RE.finditer(stripped):
            yield match.group(1), line_number, line


def check_rendered_rules(rendered: str, where: str, problems: list[str],
                         resolved_values: list[Resolved]) -> None:
    """Rules 3 and 4, on the rendered text."""
    lowered = rendered.lower()

    # Rule 4: one "refusal rate" with no layer named.
    for match in BARE_REFUSAL_RE.finditer(rendered):
        line = rendered[: match.start()].count("\n") + 1
        problems.append(
            f"{where}:{line}: \"refusal rate\" with no layer named. Gate-only "
            "and end-to-end refusal measure different things and must each be "
            "labelled."
        )

    # Rule 3: anything the resolver flagged must have brought its evidence.
    for value in resolved_values:
        if value.requires_sample_size and "n=" not in value.text and " of " not in value.text:
            problems.append(
                f"{where}: an evaluation value rendered without its sample "
                f"size: {value.text!r}"
            )
        if value.requires_synthetic_label and "synthetic" not in value.text.lower():
            problems.append(
                f"{where}: a synthetic-set value rendered without its label: "
                f"{value.text!r}"
            )

    # A synthetic figure must be labelled wherever it appears.
    if "chunk_grounded" in lowered and "synthetic" not in lowered:
        problems.append(
            f"{where}: mentions the chunk_grounded set without the word "
            "'synthetic'."
        )


def check_superlatives(source: str, where: str, problems: list[str]) -> None:
    """Task 47: a superlative or comparative claim word needs a placeholder in its paragraph."""
    for line_no, word, excerpt in find_unsupported(source):
        problems.append(
            f"{where}:{line_no}: unsupported claim word {word!r} with no placeholder in its paragraph: {excerpt}"
        )


def check_banned_phrasing(rendered: str, where: str, problems: list[str]) -> None:
    """Advice phrasing always; claim phrasing only when unqualified.

    A claim phrase is permitted when it is NEGATED ("not clinically
    validated") or when a measured figure sits on the same line - the rule is
    against an unsupported claim, not against discussing accuracy. An advice
    phrase is never permitted, because a reader skimming a negated
    recommendation still reads a recommendation.
    """
    lowered = rendered.lower()
    lines = rendered.splitlines()
    for phrase in BANNED_PHRASES:
        index = lowered.find(phrase)
        while index != -1:
            line_number = rendered[:index].count("\n") + 1
            line_text = lines[line_number - 1] if line_number - 1 < len(lines) else ""
            snippet = rendered[max(0, index - 48) : index + 60].replace("\n", " ")

            permitted = False
            if phrase in CLAIM_PHRASES:
                # Look back a short way for a negation, and allow a measured
                # figure on the same line as qualification.
                preceding = lowered[max(0, index - 32) : index]
                negated = any(marker in preceding for marker in NEGATIONS)
                measured = "n=" in line_text or "95% ci" in line_text.lower()
                permitted = negated or measured

            if not permitted:
                problems.append(
                    f"{where}:{line_number}: banned phrasing {phrase!r}"
                    f"\n    ...{snippet}..."
                )
            index = lowered.find(phrase, index + 1)


# ==========================================================================
# Generated topics
# ==========================================================================
def generate_configuration() -> str:
    """The config reference, from the pydantic-settings model and the dataclass.

    Two tables because there are genuinely two configs with different jobs:
    `service/core/config.py::Settings` is pydantic-settings and governs the
    HTTP service; `src/config.py::Config` is a frozen dataclass and governs
    retrieval. Documenting only the first would omit every number a reader of
    this reference actually wants.
    """
    from service.core.config import Settings

    lines = [
        "## Service settings",
        "",
        "Generated from `service/core/config.py::Settings` "
        "(pydantic-settings). Every variable is read from the environment "
        "with the `CONSOLE_` prefix.",
        "",
        "| Variable | Type | Default | What it affects |",
        "|---|---|---|---|",
    ]
    for name, info in sorted(Settings.model_fields.items()):
        annotation = info.annotation
        type_name = getattr(annotation, "__name__", None) or str(annotation)
        type_name = type_name.replace("typing.", "").replace("Literal", "one of")
        default = info.default
        if default is Ellipsis or default is None and info.is_required():
            rendered_default = "*required*"
        elif isinstance(default, str) and not default:
            rendered_default = "*(empty)*"
        else:
            rendered_default = f"`{default}`"
        description = (info.description or "").strip().replace("\n", " ")
        if not description:
            raise BuildError(
                f"service Settings.{name} has no description. Every setting in "
                "the generated config reference must document what it affects "
                "- an undocumented variable in a reference section is worse "
                "than an absent one."
            )
        lines.append(
            f"| `CONSOLE_{name.upper()}` | {type_name} | {rendered_default} | "
            f"{description} |"
        )

    lines += [
        "",
        "## Retrieval configuration",
        "",
        "Generated from `src/config.py::Config`. These are the constants every "
        "published measurement was taken under; the cache key includes a "
        "fingerprint of them, so changing one invalidates cached answers "
        "rather than mixing two configurations' output.",
        "",
        "| Constant | Value | Stage |",
        "|---|---|---|",
    ]
    stage_of = {
        "CHUNK_SIZE_TOKENS": "chunking",
        "CHUNK_OVERLAP_TOKENS": "chunking",
        "MIN_CHUNK_TOKENS": "chunking",
        "EMBEDDING_MODEL": "dense retrieval",
        "EMBEDDING_BATCH_SIZE": "indexing",
        "VECTOR_TOP_K": "dense retrieval",
        "BM25_TOP_K": "sparse retrieval",
        "RRF_K": "fusion",
        "RRF_ALPHA": "fusion",
        "RERANK_CANDIDATES": "reranking",
        "FINAL_TOP_K": "context assembly",
        "USE_RERANKER": "reranking",
        "CROSS_ENCODER_MODEL": "reranking",
        "POOL_FLOOR": "relevance gate 1",
        "RELATIVE_MARGIN": "relevance gate 2",
        "ABSOLUTE_FLOOR": "relevance gate 2",
        "USE_RELATIVE_GATE": "relevance gate",
        "RELEVANCE_THRESHOLD": "relevance gate (legacy)",
        "TIER_RELEVANCE_THRESHOLD": "tier selection",
        "MULTI_TIER_ANSWER": "tier selection",
        "VECTOR_BACKEND": "dense retrieval",
        "QDRANT_URL": "dense retrieval",
        "QDRANT_COLLECTION": "dense retrieval",
    }
    from src.reference_data import is_secret_field

    for name, value in sorted(config_fields().items()):
        if is_secret_field(name):
            # The dataclass holds the provider API keys. A generated config
            # table that printed their values would publish live secrets.
            continue
        if isinstance(value, Path):
            continue  # paths are deployment detail, not retrieval behaviour
        if isinstance(value, tuple):
            continue
        stage = stage_of.get(name, "")
        lines.append(f"| `{name}` | `{value}` | {stage} |")
    return "\n".join(lines)


def generate_api() -> str:
    """The API reference, from the OpenAPI schema. Never hand-written."""
    snapshot = ROOT / "web" / "src" / "api" / "openapi.json"
    if not snapshot.exists():
        raise BuildError(
            f"{snapshot} is missing, so the API reference cannot be generated. "
            "Dump it from the running app first."
        )
    schema = json.loads(snapshot.read_text(encoding="utf-8"))

    lines = [
        f"Generated from the OpenAPI {schema['openapi']} schema that the "
        "service serves. Not hand-written: a hand-written API reference "
        "drifts from the API silently, and the TypeScript client is generated "
        "from this same schema.",
        "",
        f"**{schema['info']['title']}** v{schema['info']['version']}",
        "",
    ]
    for path, operations in sorted(schema["paths"].items()):
        for method, operation in sorted(operations.items()):
            if method not in ("get", "post", "put", "patch", "delete"):
                continue
            lines.append(f"### `{method.upper()} {path}`")
            lines.append("")
            lines.append(f"{operation.get('summary', '').strip()}")
            lines.append("")
            description = (operation.get("description") or "").strip()
            if description:
                lines.append(description)
                lines.append("")
            parameters = operation.get("parameters") or []
            if parameters:
                lines.append("| Parameter | In | Required | Description |")
                lines.append("|---|---|---|---|")
                for parameter in parameters:
                    lines.append(
                        f"| `{parameter['name']}` | {parameter['in']} | "
                        f"{'yes' if parameter.get('required') else 'no'} | "
                        f"{(parameter.get('description') or '').strip()} |"
                    )
                lines.append("")
            responses = sorted((operation.get("responses") or {}).keys())
            if responses:
                lines.append(f"Responses: {', '.join(f'`{code}`' for code in responses)}")
                lines.append("")
    return "\n".join(lines)


def generate_glossary(depth: str, glossary: list[dict[str, Any]]) -> str:
    """The glossary topic at one depth, from the one YAML file."""
    key = {"small": "short", "medium": "medium", "large": "large"}[depth]
    lines = []
    for entry in glossary:
        text = entry.get(key) or entry.get("medium") or entry["short"]
        lines.append(f"### {entry['term']}")
        lines.append("")
        lines.append(text.strip())
        lines.append("")
        related = entry.get("related") or []
        if related and depth != "small":
            lines.append(
                "Related: " + ", ".join(f"**{item}**" for item in related)
            )
            lines.append("")
    return "\n".join(lines)


# ==========================================================================
# Glossary
# ==========================================================================
def load_glossary(problems: list[str]) -> list[dict[str, Any]]:
    import yaml

    path = REFERENCE_DIR / "glossary.yml"
    if not path.exists():
        raise BuildError(f"{path} is missing")
    payload = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    terms = payload.get("terms") or []
    if not terms:
        raise BuildError("glossary.yml has no terms")

    ids = {entry.get("id") for entry in terms}
    out: list[dict[str, Any]] = []
    for entry in terms:
        where = f"glossary.yml[{entry.get('id', '?')}]"
        for required in ("id", "term", "short"):
            if not entry.get(required):
                problems.append(f"{where}: missing {required!r}")
        resolved_entry = dict(entry)
        for field_name in ("short", "medium", "large"):
            if entry.get(field_name):
                rendered, _, values = render(
                    str(entry[field_name]), f"{where}.{field_name}", problems
                )
                check_rendered_rules(rendered, f"{where}.{field_name}", problems, values)
                check_banned_phrasing(rendered, f"{where}.{field_name}", problems)
                resolved_entry[field_name] = rendered.strip()
        for related in entry.get("related") or []:
            if related not in ids:
                problems.append(
                    f"{where}: related term {related!r} is not in the glossary"
                )
        for topic in entry.get("see_also") or []:
            if topic not in ALL_TOPICS:
                problems.append(
                    f"{where}: see_also {topic!r} is not a reference topic"
                )
        out.append(resolved_entry)
    return out


# ==========================================================================
# Pages
# ==========================================================================
def build_pages(glossary: list[dict[str, Any]], problems: list[str]) -> list[Page]:
    pages: list[Page] = []
    for topic in ALL_TOPICS:
        depths = DEPTHS if topic in CORE_TOPICS else ("large",)
        for depth in depths:
            generated_depth = GENERATED_TOPICS.get(topic, "__none__")
            is_generated = topic in GENERATED_TOPICS and (
                generated_depth is None or generated_depth == depth
            )
            path = REFERENCE_DIR / f"{topic}.{depth}.md"
            where = f"{topic}.{depth}.md"

            if not path.exists():
                if is_generated:
                    problems.append(
                        f"{where}: generated topics still need a frontmatter "
                        "stub (title, summary, audience, last_verified)."
                    )
                else:
                    problems.append(f"{where}: missing")
                continue

            meta, body = split_frontmatter(path.read_text(encoding="utf-8"), where)
            for required in ("id", "depth", "title", "summary", "audience", "last_verified"):
                if not meta.get(required):
                    problems.append(f"{where}: frontmatter missing {required!r}")
            if meta.get("id") != topic:
                problems.append(
                    f"{where}: frontmatter id {meta.get('id')!r} != filename topic "
                    f"{topic!r}"
                )
            if meta.get("depth") != depth:
                problems.append(
                    f"{where}: frontmatter depth {meta.get('depth')!r} != filename "
                    f"depth {depth!r}"
                )

            # Rule 2 runs on the AUTHORED body only, before anything
            # generated is appended. Generated content is produced from the
            # real sources - the glossary's own resolved placeholder output
            # contains measured figures by construction, and flagging those as
            # hand-typed would make the rule fire on its own success.
            check_hand_typed_numbers(body, where, problems)
            check_hand_typed_figures(body, where, problems)
            # A superlative or comparative claim must sit beside a placeholder, which points at its evidence.
            # Checked on the SOURCE text, where the placeholder is still a placeholder.
            check_superlatives(body, where, problems)

            if is_generated:
                if topic == "configuration":
                    body = body.rstrip() + "\n\n" + generate_configuration()
                elif topic == "api":
                    body = body.rstrip() + "\n\n" + generate_api()
                elif topic == "glossary":
                    body = body.rstrip() + "\n\n" + generate_glossary(depth, glossary)
            rendered, used, values = render(body, where, problems)
            check_rendered_rules(rendered, where, problems, values)
            check_banned_phrasing(rendered, where, problems)

            # Anything still brace-wrapped after rendering is a placeholder
            # the expression pattern failed to recognise. Checked with the
            # LOOSE pattern on purpose: a narrow expression pattern once hid
            # six literal placeholders from both the build and its tests.
            for leftover in ANY_PLACEHOLDER_RE.findall(rendered):
                problems.append(
                    f"{where}: {leftover} survived rendering. It is "
                    "brace-wrapped but did not match the placeholder "
                    "expression pattern, so it was never resolved."
                )

            depends_on = meta.get("depends_on") or []
            if not isinstance(depends_on, list):
                problems.append(f"{where}: depends_on must be a list")
                depends_on = []
            for dependency in depends_on:
                if dependency not in ALL_TOPICS:
                    problems.append(
                        f"{where}: depends_on {dependency!r} is not a topic"
                    )

            index = DEPTHS.index(depth) if depth in DEPTHS else len(DEPTHS) - 1
            next_depth = (
                DEPTHS[index + 1]
                if topic in CORE_TOPICS and index + 1 < len(DEPTHS)
                else None
            )

            anchors = [
                {
                    "id": _slug(line.lstrip("#").strip()),
                    "text": line.lstrip("#").strip(),
                    "level": len(line) - len(line.lstrip("#")),
                }
                for line in rendered.splitlines()
                if line.startswith(("## ", "### "))
            ]

            pages.append(
                Page(
                    topic=topic,
                    depth=depth,
                    title=str(meta["title"]),
                    summary=str(meta["summary"]),
                    audience=str(meta.get("audience", "")),
                    last_verified=str(meta.get("last_verified", "")),
                    depends_on=list(depends_on),
                    body=rendered.strip(),
                    words=len(re.findall(r"\S+", rendered)),
                    reading_grade=reading_grade(rendered),
                    placeholders=sorted(set(used)),
                    generated=is_generated,
                    next_depth=next_depth,
                    anchors=anchors,
                )
            )
    return pages


def _slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


def check_links(pages: list[Page], glossary: list[dict[str, Any]],
                problems: list[str]) -> None:
    """Internal links, anchors and glossary references."""
    by_key = {(page.topic, page.depth) for page in pages}
    anchors = {
        (page.topic, page.depth): {anchor["id"] for anchor in page.anchors}
        for page in pages
    }
    term_ids = {entry["id"] for entry in glossary}

    link_re = re.compile(r"\[([^\]]+)\]\((/reference/[^)]+)\)")
    term_re = re.compile(r"\[\[([a-z0-9-]+)\]\]")

    for page in pages:
        where = f"{page.topic}.{page.depth}"
        for _, target in link_re.findall(page.body):
            path, _, fragment = target.partition("#")
            parts = [p for p in path.split("/") if p]
            if len(parts) < 2:
                problems.append(f"{where}: link {target!r} is not /reference/<topic>")
                continue
            topic = parts[1]
            depth = page.depth
            if "?" in topic:
                topic, _, query = topic.partition("?")
                match = re.search(r"depth=(\w+)", query)
                if match:
                    depth = match.group(1)
            if (topic, depth) not in by_key:
                fallback = next((d for d in DEPTHS if (topic, d) in by_key), None)
                if fallback is None:
                    problems.append(f"{where}: link to unknown topic {topic!r}")
                    continue
                depth = fallback
            if fragment and fragment not in anchors.get((topic, depth), set()):
                problems.append(
                    f"{where}: link {target!r} has no matching heading in "
                    f"{topic}.{depth}"
                )
        for term in term_re.findall(page.body):
            if term not in term_ids:
                problems.append(f"{where}: [[{term}]] is not a glossary term")


def build_search_index(pages: list[Page], glossary: list[dict[str, Any]]) -> list[dict]:
    """A flat index built at build time, searched in the browser.

    Sections rather than pages, so a hit lands on a heading. Text is kept so
    the client can snippet it; the whole index is a few hundred KB, which is
    small next to the bundle and avoids a search endpoint.
    """
    records: list[dict[str, Any]] = []
    for page in pages:
        blocks = re.split(r"\n(?=#{2,3} )", page.body)
        for block in blocks:
            heading_match = re.match(r"#{2,3} (.+)", block)
            heading = heading_match.group(1).strip() if heading_match else page.title
            text = re.sub(r"[#*`|>_\[\]]", " ", block)
            text = re.sub(r"\s+", " ", text).strip()
            if not text:
                continue
            records.append(
                {
                    "kind": "page",
                    "topic": page.topic,
                    "depth": page.depth,
                    "title": page.title,
                    "heading": heading,
                    "anchor": _slug(heading),
                    "text": text[:1200],
                }
            )
    for entry in glossary:
        records.append(
            {
                "kind": "glossary",
                "topic": "glossary",
                "depth": "small",
                "title": entry["term"],
                "heading": entry["term"],
                "anchor": entry["id"],
                "text": re.sub(r"\s+", " ", entry["short"]).strip(),
            }
        )
    return records


# ==========================================================================
# Main
# ==========================================================================
def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true",
                        help="Validate and report; write nothing.")
    parser.add_argument("--report", action="store_true",
                        help="Print the coverage and reading-grade tables.")
    args = parser.parse_args()

    problems: list[str] = []
    glossary = load_glossary(problems)
    pages = build_pages(glossary, problems)
    check_links(pages, glossary, problems)

    if problems:
        print("=" * 100)
        print(f"  REFERENCE BUILD FAILED: {len(problems)} problem(s)")
        print("=" * 100)
        for problem in problems:
            print(f"  - {problem}")
        print("=" * 100)
        print("  Nothing was written. Every one of these is a fact that could "
              "go stale or a link that would 404.")
        return 1

    placeholder_sources: dict[str, str] = {}
    for page in pages:
        for expression in page.placeholders:
            if expression not in placeholder_sources:
                placeholder_sources[expression] = resolve(expression).source
    for entry in glossary:
        for field_name in ("short", "medium", "large"):
            for expression in PLACEHOLDER_RE.findall(str(entry.get(field_name) or "")):
                placeholder_sources.setdefault(expression, resolve(expression).source)

    payload = {
        "depths": list(DEPTHS),
        "core_topics": list(CORE_TOPICS),
        "large_only_topics": list(LARGE_ONLY_TOPICS),
        "pages": [asdict(page) for page in pages],
        "glossary": glossary,
        "placeholder_sources": placeholder_sources,
    }
    search_index = build_search_index(pages, glossary)

    if not args.check:
        WEB_OUT.mkdir(parents=True, exist_ok=True)
        (WEB_OUT / "content.json").write_text(
            json.dumps(payload, indent=2), encoding="utf-8"
        )
        (WEB_OUT / "search-index.json").write_text(
            json.dumps(search_index, indent=2), encoding="utf-8"
        )
        # The glossary separately, because the "?" panel is on every page and
        # must not pull the 49 reference pages into the initial bundle with
        # it. Same data, written twice on purpose: `content.json` stays whole
        # for anything that wants the lot, and the UI imports whichever it
        # needs.
        (WEB_OUT / "glossary.json").write_text(
            json.dumps(glossary, indent=2), encoding="utf-8"
        )
        GENERATED_DIR.mkdir(parents=True, exist_ok=True)
        for page in pages:
            if page.generated:
                (GENERATED_DIR / f"{page.topic}.{page.depth}.md").write_text(
                    f"<!-- GENERATED by scripts/build_reference.py. Do not edit. -->\n\n"
                    f"# {page.title}\n\n{page.body}\n",
                    encoding="utf-8",
                )

    print("=" * 100)
    print("  REFERENCE BUILD OK")
    print("=" * 100)
    print(f"  pages        : {len(pages)}")
    print(f"  glossary     : {len(glossary)} terms")
    print(f"  placeholders : {len(placeholder_sources)} distinct")
    print(f"  search index : {len(search_index)} records")

    if args.report:
        print()
        print("  Coverage (topic x depth):")
        print(f"  {'topic':24s} {'small':>14s} {'medium':>14s} {'large':>14s}")
        have = {(page.topic, page.depth): page for page in pages}
        for topic in ALL_TOPICS:
            cells = []
            for depth in DEPTHS:
                page = have.get((topic, depth))
                cells.append(f"{page.words:,}w g{page.reading_grade:.0f}" if page else "-")
            print(f"  {topic:24s} {cells[0]:>14s} {cells[1]:>14s} {cells[2]:>14s}")

        print()
        print("  Reading grade (target: Small <=8, Medium 10-12; report only):")
        for page in sorted(pages, key=lambda p: -p.reading_grade):
            target = 8.0 if page.depth == "small" else 12.0 if page.depth == "medium" else None
            flag = ""
            if target is not None and page.reading_grade > target:
                flag = f"  ABOVE TARGET (<={target:.0f})"
            if page.depth in ("small", "medium"):
                print(f"    {page.topic:24s} {page.depth:7s} grade "
                      f"{page.reading_grade:5.1f}  {page.words:5,d}w{flag}")

    if not args.check:
        print()
        print(f"  wrote {WEB_OUT / 'content.json'}")
        print(f"  wrote {WEB_OUT / 'search-index.json'}")
    print("=" * 100)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
