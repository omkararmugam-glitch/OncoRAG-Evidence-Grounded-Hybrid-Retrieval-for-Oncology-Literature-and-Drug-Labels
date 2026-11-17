"""Task 47, part 3: no superlative without a placeholder beside it."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest

from src.claims_lint import find_unsupported

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def build():
    if "build_reference" in sys.modules:
        return sys.modules["build_reference"]
    spec = importlib.util.spec_from_file_location("build_reference", ROOT / "scripts" / "build_reference.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules["build_reference"] = module
    spec.loader.exec_module(module)
    return module


@pytest.mark.parametrize("text", [
    "This system outperforms naive retrieval.",
    "Our verifier is state of the art.",
    "Hybrid retrieval is the best approach.",
    "It is better than vector search.",
    "A superior method.",
    "The most accurate pipeline here.",
])
def test_a_claim_word_with_no_placeholder_is_flagged(text):
    assert find_unsupported(text), text


@pytest.mark.parametrize("text", [
    "Hybrid scored {{eval.recall_at_5.hybrid}}, which outperforms nothing the intervals separate.",
    "It is better than vector alone on {{diff.fusion_value_b}}.",
])
def test_the_same_word_beside_a_placeholder_in_its_paragraph_is_allowed(text):
    assert not find_unsupported(text)


def test_a_placeholder_in_another_paragraph_does_not_excuse_the_claim():
    assert find_unsupported("Figure: {{diff.battery_pass}}\n\nThis outperforms the baseline.")


@pytest.mark.parametrize("text", [
    "The best passage must clear the floor.",
    "Each tier's best score is compared.",
    "Take the best-scoring chunk.",
    "The best re-scored passage is used.",
])
def test_technical_uses_of_best_are_not_claims(text):
    assert not find_unsupported(text)


def test_the_build_check_reports_the_line_and_the_word(build):
    problems: list[str] = []
    build.check_superlatives("fine line\nthis outperforms everything", "page.large", problems)
    assert len(problems) == 1 and "page.large:2" in problems[0] and "outperforms" in problems[0]


def test_every_authored_reference_page_passes_the_lint(build):
    failures: list[str] = []
    for path in sorted((ROOT / "docs" / "reference").glob("*.md")):
        if path.name == "AUTHORING.md":
            continue
        build.check_superlatives(path.read_text(encoding="utf-8"), path.name, failures)
    assert not failures, "\n".join(failures)


def test_every_diff_placeholder_resolves_to_a_text_with_a_source_file():
    from src.evidence_data import WEB_KEYS
    from src.reference_data import resolve

    for key in WEB_KEYS:
        r = resolve(f"diff.{key}")
        assert r.text and r.source, key
        if r.source.startswith("evaluation/"):
            assert (ROOT / r.source).exists(), key


def test_the_web_evidence_file_equals_a_fresh_resolution():
    import json

    from src.evidence_data import web_facts

    built = json.loads((ROOT / "web" / "src" / "reference" / "evidence.json").read_text(encoding="utf-8"))
    assert built == web_facts(), "web/src/reference/evidence.json is stale: run scripts/build_evidence.py"


def test_the_evidence_page_has_a_shows_and_a_does_not_show_for_every_differentiator():
    text = (ROOT / "docs" / "reference" / "what-is-different.large.md").read_text(encoding="utf-8")
    sections = [s for s in text.split("\n## ")[1:] if s[0].isdigit()]
    assert len(sections) >= 8
    for section in sections:
        assert "**What it shows.**" in section and "**What it does not show.**" in section and "**Evidence.**" in section
        assert "{{diff." in section, section[:40]


def test_the_readme_evidence_blocks_are_current_and_carry_no_unsupported_claim():
    spec = importlib.util.spec_from_file_location("build_evidence_readme", ROOT / "scripts" / "build_evidence_readme.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    assert module.build() == (ROOT / "README.md").read_text(encoding="utf-8"), "run scripts/build_evidence_readme.py"
    text = (ROOT / "README.md").read_text(encoding="utf-8")
    block = text.split("<!-- diff-evidence:begin -->")[1].split("<!-- diff-evidence:end -->")[0]
    assert "outperform" not in block.lower().replace("outperforms nothing", "") or "no ranking" in block
    s12 = text.split("<!-- diff-s12:begin -->")[1].split("<!-- diff-s12:end -->")[0]
    for needed in ("does not claim to outperform published systems", "partly synthetic", "No independent expert"):
        assert needed in s12
