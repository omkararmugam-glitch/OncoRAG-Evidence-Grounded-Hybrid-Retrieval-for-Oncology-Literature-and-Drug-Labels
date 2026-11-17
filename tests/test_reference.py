"""
The reference section: build rules, placeholder resolution, links, drift.

WHAT THESE TESTS PROTECT. The reference exists for readers who cannot check
its numbers themselves, which makes a silently stale number worse here than
anywhere else in this codebase - and this codebase has shipped two
(85,624 chunks against a real 85,153; 424 tests against a collected 969).
So the rule is that a changeable fact is never typed, and these tests are the
enforcement of that rule rather than a description of it.

The DRIFT test is the one that matters most: it changes a config default in a
fixture and asserts the rendered reference changes with it. A placeholder
system that resolved from a snapshot rather than from the live source would
pass every other test here and fail that one.
"""

from __future__ import annotations

import importlib.util
import json
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.reference_data import (  # noqa: E402
    NAMESPACES,
    PlaceholderError,
    config_fields,
    is_secret_field,
    resolve,
)

REFERENCE_DIR = ROOT / "docs" / "reference"


def load_build_module():
    """Import the build script as a module, so its rules can be unit-tested."""
    if "build_reference" in sys.modules:
        return sys.modules["build_reference"]
    spec = importlib.util.spec_from_file_location(
        "build_reference", ROOT / "scripts" / "build_reference.py"
    )
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    # Registered BEFORE exec_module, because the module defines dataclasses and
    # `@dataclass` resolves annotations through `sys.modules[cls.__module__]`.
    # Without this the decorator raises
    # `AttributeError: 'NoneType' object has no attribute '__dict__'` from
    # inside dataclasses, which says nothing about the real cause.
    sys.modules["build_reference"] = module
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="module")
def build():
    return load_build_module()


@pytest.fixture(autouse=True)
def _clear_config_cache():
    """Clear the config-fields cache after every test.

    `config_fields` is `lru_cache`d, and the drift tests monkeypatch the
    CONFIG it reads. monkeypatch restores attributes at TEARDOWN, after the
    test body, so clearing the cache inside the test leaves it repopulated
    from the patched value - which leaked `rrf_k=97` into the next test and
    made a second drift test compare two identical renders.

    Clearing here runs after teardown, so every test starts from the real
    config.
    """
    yield
    from src.reference_data import config_fields as cached

    cached.cache_clear()


@pytest.fixture(scope="module")
def built(build):
    """The whole reference, built. Fails the fixture if the build refuses."""
    problems: list[str] = []
    glossary = build.load_glossary(problems)
    pages = build.build_pages(glossary, problems)
    build.check_links(pages, glossary, problems)
    if problems:
        pytest.fail(
            f"the reference build found {len(problems)} problem(s):\n  "
            + "\n  ".join(problems[:30])
        )
    return {"pages": pages, "glossary": glossary}


# ==========================================================================
# The build succeeds, and covers what it promises
# ==========================================================================
def test_the_reference_builds(built):
    assert built["pages"], "no pages were built"


def test_every_core_topic_exists_at_every_depth(build, built):
    have = {(page.topic, page.depth) for page in built["pages"]}
    missing = [
        (topic, depth)
        for topic in build.CORE_TOPICS
        for depth in build.DEPTHS
        if (topic, depth) not in have
    ]
    assert not missing, f"missing topic/depth pairs: {missing}"


def test_large_only_topics_exist_at_large(build, built):
    have = {(page.topic, page.depth) for page in built["pages"]}
    missing = [
        topic for topic in build.LARGE_ONLY_TOPICS if (topic, "large") not in have
    ]
    assert not missing, f"missing large-only topics: {missing}"


def test_large_only_topics_are_not_offered_at_small_or_medium(build, built):
    have = {(page.topic, page.depth) for page in built["pages"]}
    strays = [
        (topic, depth)
        for topic in build.LARGE_ONLY_TOPICS
        for depth in ("small", "medium")
        if (topic, depth) in have
    ]
    assert not strays, (
        f"{strays} exist at a depth the brief reserves for Large. A depth "
        "switcher that silently drops a topic is worse than one that does not "
        "offer it."
    )


def test_every_core_page_links_to_the_next_depth(build, built):
    for page in built["pages"]:
        if page.topic not in build.CORE_TOPICS:
            continue
        if page.depth == "large":
            assert page.next_depth is None
        else:
            assert page.next_depth is not None, (
                f"{page.topic}.{page.depth} has no next depth, so 'Read more' "
                "would lead nowhere"
            )


def test_every_page_has_frontmatter_metadata(built):
    for page in built["pages"]:
        where = f"{page.topic}.{page.depth}"
        assert page.title, f"{where}: no title"
        assert page.summary, f"{where}: no summary"
        assert page.audience, f"{where}: no audience"
        assert re.fullmatch(r"\d{4}-\d{2}-\d{2}", page.last_verified), (
            f"{where}: last_verified {page.last_verified!r} is not a date"
        )


def test_small_pages_are_one_screen(built):
    """SMALL means ~2 minutes. A 900-word Small page is a Medium page."""
    for page in built["pages"]:
        if page.depth != "small" or page.generated:
            continue
        assert page.words <= 220, (
            f"{page.topic}.small is {page.words} words; Small is meant to be "
            "3-5 sentences on one screen"
        )


def test_every_page_carries_the_educational_notice(built):
    """The brief: every page carries the educational/research-use notice."""
    for page in built["pages"]:
        lowered = page.body.lower()
        assert "not medical advice" in lowered, (
            f"{page.topic}.{page.depth} does not carry the notice"
        )


def test_the_small_what_this_is_page_has_the_what_this_is_not_box(built):
    page = next(
        p for p in built["pages"] if p.topic == "what-this-is" and p.depth == "small"
    )
    lowered = page.body.lower()
    assert "what this is not" in lowered
    for required in ("not medical advice", "diagnosis", "oncologist"):
        assert required in lowered, f"the 'not' box omits {required!r}"


# ==========================================================================
# Placeholders
# ==========================================================================
def test_every_placeholder_in_every_page_resolves(built):
    for page in built["pages"]:
        for expression in page.placeholders:
            resolved = resolve(expression)
            assert resolved.text, f"{expression} resolved to empty text"
            assert resolved.source, f"{expression} has no recorded source"


def test_no_unresolved_placeholder_survives_into_rendered_output(build, built):
    """Checked with the LOOSE pattern, which is the point of this test.

    The first version used `PLACEHOLDER_RE`, the same expression pattern the
    renderer uses - so when that pattern turned out to exclude hyphens, six
    pages carried literal `{{example.compare-methods.movement}}` text and both
    the build and this test reported success. A test that shares its subject's
    blind spot is not a test.
    """
    for page in built["pages"]:
        leftovers = build.ANY_PLACEHOLDER_RE.findall(page.body)
        assert not leftovers, (
            f"{page.topic}.{page.depth} still contains {leftovers} after "
            "rendering"
        )


def test_the_placeholder_pattern_accepts_the_names_actually_used(build):
    """Hyphens, dots and underscores all appear in real placeholder names."""
    for expression in (
        "corpus.documents",
        "config.POOL_FLOOR",
        "eval.recall_at_5.hybrid_rerank.chunk_grounded",
        "example.compare-methods.movement",
        "example.ask-better-questions.question",
    ):
        matched = build.PLACEHOLDER_RE.findall("{{" + expression + "}}")
        assert matched == [expression], (
            f"the placeholder pattern does not match {expression!r}, so it "
            "would be left as literal text rather than reported"
        )


def test_every_authored_page_source_uses_only_resolvable_placeholders(build):
    """Scan the SOURCE files, not the rendered output.

    Belt and braces for the same bug from the other side: every brace-wrapped
    expression in every authored page must be one the resolver knows.

    Scoped to files following the `<topic>.<depth>.md` convention, which is
    what the build loads. A plain `*.md` glob also picked up AUTHORING.md,
    whose job is to document the placeholder syntax and which therefore
    quotes `{{...}}` on purpose - a false positive that would push the next
    person to either delete the example or exempt the test.
    """
    pages = [
        path
        for depth in ("small", "medium", "large")
        for path in (ROOT / "docs" / "reference").glob(f"*.{depth}.md")
    ]
    assert pages, "no authored pages found"
    for path in sorted(pages):
        text = path.read_text(encoding="utf-8")
        for leftover in build.ANY_PLACEHOLDER_RE.findall(text):
            expression = leftover.strip("{} ").strip()
            assert build.PLACEHOLDER_RE.fullmatch("{{" + expression + "}}"), (
                f"{path.name}: {leftover} is not a recognisable placeholder"
            )
            resolve(expression)  # raises PlaceholderError if unknown


def test_an_unknown_placeholder_is_an_error_not_a_blank():
    with pytest.raises(PlaceholderError):
        resolve("corpus.does_not_exist")
    with pytest.raises(PlaceholderError):
        resolve("nosuchnamespace.thing")
    with pytest.raises(PlaceholderError):
        resolve("corpus")


def test_every_namespace_is_reachable():
    assert set(NAMESPACES) == {"corpus", "config", "index", "eval", "tests", "example", "release", "glossary", "quality", "diff"}


def test_placeholders_carry_their_source(built):
    """The build report lists every placeholder with where it came from.

    That list is what makes "no hand-typed facts" checkable by a reader rather
    than a promise.
    """
    sources = {
        expression: resolve(expression).source
        for page in built["pages"]
        for expression in page.placeholders
    }
    assert len(sources) > 40, f"only {len(sources)} placeholders in use"
    for expression, source in sources.items():
        assert source, f"{expression} has no source"
        # Every source is a real file in the repository or a module path.
        if source.startswith(("src/", "service/", "evaluation/", "docs/", "web/")):
            path_part = source.split("::")[0]
            assert (ROOT / path_part).exists(), (
                f"{expression} claims source {source!r} which does not exist"
            )


# ==========================================================================
# The number rules
# ==========================================================================
@pytest.mark.parametrize(
    "expression",
    [
        "eval.recall_at_5.hybrid_rerank",
        "eval.recall_at_5.bm25",
        "eval.precision_at_5.hybrid_rerank",
        "eval.mrr.hybrid_rerank",
        "eval.hit_rate.hybrid_rerank",
    ],
)
def test_no_metric_without_its_sample_size(expression):
    resolved = resolve(expression)
    assert "n=" in resolved.text, (
        f"{expression} rendered {resolved.text!r} with no sample size. A "
        "metric without n is not interpretable."
    )


@pytest.mark.parametrize(
    "expression",
    [
        "eval.recall_at_5.hybrid_rerank",
        "eval.mrr.hybrid",
        "eval.hit_rate.bm25",
    ],
)
def test_every_metric_carries_a_confidence_interval(expression):
    resolved = resolve(expression)
    assert "95% CI" in resolved.text, (
        f"{expression} rendered without an interval: {resolved.text!r}"
    )


@pytest.mark.parametrize(
    "expression",
    [
        "eval.recall_at_5.hybrid_rerank.chunk_grounded",
        "eval.recall_at_5.bm25.chunk_grounded",
        "eval.mrr.vector.chunk_grounded",
    ],
)
def test_synthetic_set_numbers_carry_the_synthetic_label(expression):
    resolved = resolve(expression)
    assert "synthetic" in resolved.text.lower(), (
        f"{expression} rendered {resolved.text!r} without the synthetic "
        "label. That set scores much higher than the hand-written one and "
        "presenting them as comparable is the most misleading thing this "
        "reference could do."
    )
    assert resolved.requires_synthetic_label is True


def test_the_hand_written_set_is_not_labelled_synthetic():
    resolved = resolve("eval.recall_at_5.hybrid_rerank")
    assert "synthetic" not in resolved.text.lower()
    assert "hand-written" in resolved.text.lower()


def test_a_single_refusal_rate_cannot_be_expressed():
    """Gate-only and end-to-end refusal are two values, always."""
    for bad in ("eval.refusal.rate", "eval.refusal.refusals", "eval.refusal.total"):
        with pytest.raises(PlaceholderError, match="deliberately"):
            resolve(bad)


def test_both_refusal_layers_resolve_and_are_labelled():
    gate_only = resolve("eval.refusal.gate_only")
    end_to_end = resolve("eval.refusal.end_to_end")
    assert "gate only" in gate_only.text
    assert "end to end" in end_to_end.text
    # Same denominator, different numerator - which is the whole point.
    assert gate_only.value <= end_to_end.value


def test_no_page_states_a_bare_refusal_rate(build, built):
    for page in built["pages"]:
        matches = build.BARE_REFUSAL_RE.findall(page.body)
        assert not matches, (
            f"{page.topic}.{page.depth} states a refusal rate with no layer "
            "named"
        )


def test_the_hand_typed_number_rule_catches_a_typed_metric(build):
    problems: list[str] = []
    build.check_hand_typed_numbers(
        "The measured recall was 0.917 on this set.", "fixture", problems
    )
    assert problems, "a typed metric next to 'recall' should be rejected"
    assert "0.917" in problems[0]


def test_the_hand_typed_number_rule_allows_ordinary_prose(build):
    problems: list[str] = []
    build.check_hand_typed_numbers(
        "There are five tiers, and section 6.5 explains why.\n"
        "Version 1.12.4 of the server is used.",
        "fixture",
        problems,
    )
    assert not problems, f"false positives on ordinary prose: {problems}"


# ==========================================================================
# Banned phrasing
# ==========================================================================
def test_no_reference_page_contains_advice_phrasing(build, built):
    for page in built["pages"]:
        problems: list[str] = []
        build.check_banned_phrasing(page.body, f"{page.topic}.{page.depth}", problems)
        assert not problems, "\n".join(problems)


def test_advice_phrasing_is_banned_even_when_negated(build):
    """An advice phrase is rejected even inside a denial.

    Note the test string: "we do not recommend" does not contain the substring
    "we recommend" - the negation sits between the words - so an earlier
    version of this test asserted nothing. The string here contains a banned
    phrase verbatim while denying it, which is the case that matters.
    """
    problems: list[str] = []
    build.check_banned_phrasing(
        "This is never the recommended treatment for anyone.", "x", problems
    )
    assert problems, (
        "a denied recommendation still puts the construction in front of "
        "someone skimming"
    )

    more: list[str] = []
    build.check_banned_phrasing("It will not tell you what you should do.", "x", more)
    assert more, "'you should' is banned regardless of the surrounding clause"


def test_a_claim_is_banned_unqualified_and_allowed_when_negated(build):
    unqualified: list[str] = []
    build.check_banned_phrasing("This system is accurate.", "x", unqualified)
    assert unqualified, "an unsupported accuracy claim must be rejected"

    negated: list[str] = []
    build.check_banned_phrasing("It is not clinically validated.", "x", negated)
    assert not negated, (
        "'not clinically validated' is the disclosure the project is required "
        "to make; banning it would force a weaker statement than the truth"
    )


def test_every_limitations_page_states_the_required_limitations(built):
    """The brief lists exactly what the limitations pages must say."""
    required = {
        "small": ["no", "licence"],
        "medium": ["clinician", "synthetic", "licence", "trial records"],
        "large": ["clinician", "synthetic", "licence", "trial records", "multi-factor"],
    }
    for page in built["pages"]:
        if page.topic != "limitations":
            continue
        lowered = page.body.lower()
        for phrase in required[page.depth]:
            assert phrase in lowered, (
                f"limitations.{page.depth} does not mention {phrase!r}"
            )


def test_no_internal_prompt_rule_names_appear(built):
    """The brief: do not describe internal prompt rule names in user-facing text."""
    forbidden = ("factor-value rule", "the factor-value check", "per the rule above")
    for page in built["pages"]:
        lowered = page.body.lower()
        for phrase in forbidden:
            assert phrase not in lowered, (
                f"{page.topic}.{page.depth} names an internal rule: {phrase!r}"
            )


# ==========================================================================
# Links and anchors
# ==========================================================================
def test_internal_links_and_anchors_resolve(build, built):
    problems: list[str] = []
    build.check_links(built["pages"], built["glossary"], problems)
    assert not problems, "\n".join(problems)


def test_depends_on_names_real_topics(build, built):
    for page in built["pages"]:
        for dependency in page.depends_on:
            assert dependency in build.ALL_TOPICS, (
                f"{page.topic}.{page.depth}: depends_on {dependency!r}"
            )


def test_every_page_produces_anchors_for_its_headings(built):
    for page in built["pages"]:
        headings = [
            line for line in page.body.splitlines() if line.startswith(("## ", "### "))
        ]
        assert len(page.anchors) == len(headings), (
            f"{page.topic}.{page.depth}: {len(headings)} headings but "
            f"{len(page.anchors)} anchors"
        )


# ==========================================================================
# Glossary
# ==========================================================================
def test_glossary_terms_have_what_each_depth_needs(built):
    for entry in built["glossary"]:
        assert entry["id"], "a term has no id"
        assert entry["term"], f"{entry['id']} has no display term"
        assert entry["short"], f"{entry['id']} has no short definition"


def test_glossary_related_terms_all_exist(built):
    ids = {entry["id"] for entry in built["glossary"]}
    for entry in built["glossary"]:
        for related in entry.get("related") or []:
            assert related in ids, f"{entry['id']} relates to unknown {related!r}"


def test_glossary_see_also_points_at_real_topics(build, built):
    for entry in built["glossary"]:
        for topic in entry.get("see_also") or []:
            assert topic in build.ALL_TOPICS, (
                f"{entry['id']} see_also {topic!r} is not a topic"
            )


def test_the_tooltip_and_the_reference_page_show_identical_definitions(build, built):
    """One file, so they cannot disagree - and this asserts the plumbing.

    The tooltip renders `glossary[i].short`; the Reference page's Small
    glossary renders the same field through `generate_glossary`. If those ever
    came from two sources, a reader checking both would find two answers and
    learn that neither can be trusted.
    """
    rendered = build.generate_glossary("small", built["glossary"])
    for entry in built["glossary"]:
        assert entry["short"].strip() in rendered, (
            f"{entry['id']}: the Small glossary page does not contain the "
            "exact text the tooltip shows"
        )


def test_the_glossary_covers_every_ui_annotation_point(built):
    """The brief lists the UI elements that need a "?" panel."""
    ids = {entry["id"] for entry in built["glossary"]}
    required = {
        "citation",          # citation chips
        "gate-only-refusal", # the refusal notice: gate vs model
        "end-to-end-refusal",
        "tier-heading",      # tier headings
        "dense-retrieval",   # trace column: dense rank
        "bm25",              # trace column: BM25 rank
        "rrf",               # trace column: RRF score
        "reranker",          # trace column: rerank score
        "confidence-interval",  # the CI displays
        "synthetic-questions",  # the "synthetic questions" label
    }
    missing = required - ids
    assert not missing, f"no glossary entry for UI annotation points: {missing}"


# ==========================================================================
# Generated topics
# ==========================================================================
def test_every_service_setting_is_documented():
    """The brief: a test fails if any config variable is undocumented."""
    from service.core.config import Settings

    undocumented = [
        name
        for name, info in Settings.model_fields.items()
        if not (info.description or "").strip()
    ]
    assert not undocumented, (
        f"settings with no description: {undocumented}. An undocumented "
        "variable in a reference section is worse than an absent one."
    )


def test_the_generated_config_reference_lists_every_setting(build):
    from service.core.config import Settings

    rendered = build.generate_configuration()
    for name in Settings.model_fields:
        assert f"CONSOLE_{name.upper()}" in rendered, (
            f"{name} is missing from the generated config reference"
        )


def test_the_generated_config_reference_names_no_setting_that_is_gone(build):
    """The other half of the brief's rule."""
    from service.core.config import Settings

    rendered = build.generate_configuration()
    known = {f"CONSOLE_{name.upper()}" for name in Settings.model_fields}
    cited = set(re.findall(r"`(CONSOLE_[A-Z0-9_]+)`", rendered))
    stale = cited - known
    assert not stale, f"the config reference documents settings that no longer exist: {stale}"


def test_the_generated_config_reference_prints_no_secret(build):
    rendered = build.generate_configuration()
    for name, value in config_fields().items():
        if not is_secret_field(name) or not value:
            continue
        assert str(value) not in rendered, (
            f"the generated config reference prints the value of {name}"
        )
        assert f"`{name}`" not in rendered, (
            f"the generated config reference lists the secret field {name}"
        )


def test_a_secret_config_field_cannot_be_rendered_by_a_placeholder():
    for name in ("GEMINI_API_KEY", "OPENAI_API_KEY", "ANTHROPIC_API_KEY"):
        with pytest.raises(PlaceholderError, match="secret"):
            resolve(f"config.{name}")


def test_token_count_settings_are_not_mistaken_for_secrets():
    """`CHUNK_SIZE_TOKENS` contains 'TOKEN' and is not a credential.

    The first version of the secret guard matched substrings and refused it,
    which would have made the chunking topic unable to state its own
    parameters.
    """
    for name in ("CHUNK_SIZE_TOKENS", "CHUNK_OVERLAP_TOKENS", "MIN_CHUNK_TOKENS"):
        assert not is_secret_field(name)
        assert resolve(f"config.{name}").text


def test_the_api_reference_is_generated_from_the_schema(build):
    rendered = build.generate_api()
    snapshot = json.loads(
        (ROOT / "web" / "src" / "api" / "openapi.json").read_text(encoding="utf-8")
    )
    for path, operations in snapshot["paths"].items():
        for method in operations:
            if method in ("get", "post", "put", "patch", "delete"):
                assert f"`{method.upper()} {path}`" in rendered, (
                    f"{method.upper()} {path} is missing from the API reference"
                )


def test_the_api_reference_is_not_hand_written():
    """There must be no authored API body to drift."""
    path = REFERENCE_DIR / "api.large.md"
    _, body = load_build_module().split_frontmatter(
        path.read_text(encoding="utf-8"), "api.large.md"
    )
    assert "GET /api/v1" not in body, (
        "api.large.md contains hand-written endpoint documentation. The API "
        "reference is generated from the OpenAPI schema."
    )


# ==========================================================================
# Drift - the test that matters most
# ==========================================================================
def test_changing_a_config_default_changes_the_rendered_reference(monkeypatch):
    """A placeholder must read the LIVE source, not a snapshot.

    This is the test a snapshot-based implementation would fail while passing
    every other test in this file. `config_fields` is cached, so the cache is
    cleared as part of the fixture - a cache that outlived a config change
    would be its own version of the same bug.
    """
    import dataclasses

    import src.config as src_config
    import src.reference_data as reference_data

    before = resolve("config.RRF_K")
    assert before.value == src_config.CONFIG.rrf_k

    changed = dataclasses.replace(src_config.CONFIG, rrf_k=97)
    monkeypatch.setattr(reference_data, "CONFIG", changed)
    reference_data.config_fields.cache_clear()
    try:
        after = reference_data.resolve("config.RRF_K")
        assert after.value == 97, (
            "the reference did not pick up a changed config default, so it is "
            "rendering from a snapshot rather than from src/config.py"
        )
        assert after.text == "97"
        assert after.text != before.text
    finally:
        reference_data.config_fields.cache_clear()

    # Restoration is NOT asserted here: monkeypatch undoes the patch at
    # teardown, after this body runs, so CONFIG is still the changed one at
    # this point. `test_the_config_cache_does_not_leak_between_tests` checks
    # it from a clean test instead.


def test_the_config_cache_does_not_leak_between_tests():
    """The real config, after the drift tests have monkeypatched it.

    This is the test that catches the leak the drift tests created: if the
    cached config survived a patched run, this sees the patched value.
    """
    import src.config as src_config

    assert resolve("config.RRF_K").value == src_config.CONFIG.rrf_k


def test_changing_a_config_default_changes_a_rendered_page(build, monkeypatch):
    """The same, through the whole render path rather than one call."""
    import dataclasses

    import src.config as src_config
    import src.reference_data as reference_data

    page_source = (REFERENCE_DIR / "fusion-rrf.large.md").read_text(encoding="utf-8")
    _, body = build.split_frontmatter(page_source, "fusion-rrf.large.md")
    assert "{{config.RRF_K}}" in body, (
        "this test needs a page that uses {{config.RRF_K}}"
    )

    problems: list[str] = []
    rendered_before, _, _ = build.render(body, "fixture", problems)
    assert not problems

    changed = dataclasses.replace(src_config.CONFIG, rrf_k=97)
    monkeypatch.setattr(reference_data, "CONFIG", changed)
    reference_data.config_fields.cache_clear()
    try:
        rendered_after, _, _ = build.render(body, "fixture", problems)
        assert "97" in rendered_after
        assert rendered_after != rendered_before
    finally:
        reference_data.config_fields.cache_clear()


def test_corpus_placeholders_track_the_measurement_file(tmp_path, monkeypatch):
    """A corpus figure must come from the results file, not from memory."""
    import src.reference_data as reference_data

    real = resolve("corpus.documents")
    assert real.source == "evaluation/results/corpus_composition.json"

    fake_results = tmp_path / "results"
    fake_results.mkdir()
    (fake_results / "corpus_composition.json").write_text(
        json.dumps(
            {
                "documents": 7,
                "chunks": 11,
                "words": 13,
                "documents_by_tier": {"t": 7},
                "chunks_by_tier": {"t": 11},
                "documents_by_license": {"l": 7},
                "documents_by_source": {"s": 7},
                "named_cancer_types": ["a"],
                "largest_tier_share_percent": 100.0,
                "largest_cancer_type_share_percent": 100.0,
            }
        ),
        encoding="utf-8",
    )
    monkeypatch.setattr(reference_data, "RESULTS", fake_results)
    assert reference_data.resolve("corpus.documents").value == 7
    assert reference_data.resolve("corpus.chunks").value == 11


def test_a_missing_results_file_fails_rather_than_renders_zero(tmp_path, monkeypatch):
    import src.reference_data as reference_data

    monkeypatch.setattr(reference_data, "RESULTS", tmp_path / "nothing")
    with pytest.raises(PlaceholderError, match="missing"):
        reference_data.resolve("corpus.documents")


# ==========================================================================
# Worked examples
# ==========================================================================
def test_worked_examples_are_real_captures():
    """The brief: Medium uses real captured outputs, retrieval-only."""
    examples = sorted((REFERENCE_DIR / "_examples").glob("*.json"))
    assert examples, "no captured examples; run scripts/capture_reference_examples.py"
    for path in examples:
        payload = json.loads(path.read_text(encoding="utf-8"))
        assert payload["question"], f"{path.name} has no question"
        assert payload["chunks_in_index"] > 0, f"{path.name} captured no index"
        assert payload["methods"], f"{path.name} captured no methods"
        for method, rows in payload["methods"].items():
            assert rows, f"{path.name}:{method} captured no results"
            for row in rows:
                assert row["chunk_id"], "a captured row has no chunk id"
                assert isinstance(row["score"], (int, float))


def test_examples_were_captured_from_the_current_index():
    """A stale example is a hand-typed fact with extra steps."""
    from src.reference_data import resolve as resolve_one

    current = resolve_one("index.version").value
    for path in sorted((REFERENCE_DIR / "_examples").glob("*.json")):
        payload = json.loads(path.read_text(encoding="utf-8"))
        assert payload.get("index_version") == current, (
            f"{path.name} was captured under index "
            f"{payload.get('index_version')} but the current index is "
            f"{current}. Re-run scripts/capture_reference_examples.py."
        )


def test_every_medium_page_has_a_worked_example(built):
    """The brief: one worked example per topic at Medium.

    Checked as "renders a captured example or an explicit worked section",
    because some topics' worked example is a table and others' is a narrative
    walkthrough.
    """
    exempt = {"glossary", "limitations", "faq"}
    for page in built["pages"]:
        if page.depth != "medium" or page.topic in exempt:
            continue
        has_capture = any(p.startswith("example.") for p in page.placeholders)
        has_section = "worked example" in page.body.lower()
        assert has_capture or has_section, (
            f"{page.topic}.medium has no worked example"
        )


def test_every_medium_page_lists_common_confusions(built):
    # The FAQ is a list of confusions by construction; a "common confusions"
    # heading inside it would be a section of the same thing.
    exempt = {"glossary", "limitations", "faq"}
    for page in built["pages"]:
        if page.depth != "medium" or page.topic in exempt:
            continue
        assert "common confusions" in page.body.lower(), (
            f"{page.topic}.medium has no 'common confusions' list"
        )


# ==========================================================================
# Reading level (reported, not enforced)
# ==========================================================================
def test_reading_grade_is_computed_for_every_page(built):
    for page in built["pages"]:
        assert page.reading_grade > 0, (
            f"{page.topic}.{page.depth} has no reading grade"
        )


def test_reading_grade_report(built, capsys):
    """Reports the grade per Small and Medium page. Does not fail the build.

    The brief asks for this as a report: the formula has no idea that
    "trastuzumab" is a word a reader of this corpus may well know, and it
    penalises every clinical term as jargon.
    """
    above: list[str] = []
    with capsys.disabled():
        print("\n  Reading grade (Small target <=8, Medium 10-12):")
        for page in sorted(built["pages"], key=lambda p: (p.depth, p.topic)):
            if page.depth not in ("small", "medium"):
                continue
            target = 8.0 if page.depth == "small" else 12.0
            flag = ""
            if page.reading_grade > target:
                flag = f"  ABOVE TARGET (<={target:.0f})"
                above.append(f"{page.topic}.{page.depth} g{page.reading_grade}")
            print(
                f"    {page.topic:24s} {page.depth:7s} grade "
                f"{page.reading_grade:5.1f}  {page.words:5,d}w{flag}"
            )
        if above:
            print(f"  {len(above)} page(s) above target, reported not failed: {above}")
    assert True  # report only


# ==========================================================================
# The frontend contract
# ==========================================================================
def test_the_built_content_json_is_what_the_ui_expects():
    path = ROOT / "web" / "src" / "reference" / "content.json"
    if not path.exists():
        pytest.skip("content.json not built yet; run scripts/build_reference.py")
    payload = json.loads(path.read_text(encoding="utf-8"))
    assert set(payload) >= {
        "depths", "core_topics", "large_only_topics", "pages", "glossary",
        "placeholder_sources",
    }
    assert payload["depths"] == ["small", "medium", "large"]
    for page in payload["pages"]:
        assert set(page) >= {
            "topic", "depth", "title", "summary", "body", "anchors",
            "next_depth", "words", "reading_grade",
        }


def test_the_search_index_covers_every_page_and_term():
    path = ROOT / "web" / "src" / "reference" / "search-index.json"
    if not path.exists():
        pytest.skip("search-index.json not built yet")
    records = json.loads(path.read_text(encoding="utf-8"))
    assert records, "the search index is empty"
    topics = {record["topic"] for record in records if record["kind"] == "page"}
    assert len(topics) >= 20, f"only {len(topics)} topics in the search index"
    assert any(record["kind"] == "glossary" for record in records), (
        "glossary terms are not searchable"
    )
    for record in records:
        assert record["text"], "a search record has no text"
        assert record["depth"] in ("small", "medium", "large")
