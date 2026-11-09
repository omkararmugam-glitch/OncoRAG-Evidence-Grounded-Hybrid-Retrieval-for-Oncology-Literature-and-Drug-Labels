"""
Tests that the README's numbers match the code and the saved result files.

WHY THESE EXIST
---------------
The carry-over list from the previous review was almost entirely documentation
drift, and every item on it was the same kind of bug: a number written into
prose once, then changed in the code, with nothing to notice. Specifically:

  * the architecture diagram quoted one gate variable while the configuration
    table quoted a different one, so the two disagreed about which threshold
    the system actually uses;
  * chunk counts in the design-decision sections were from a corpus two
    generations old;
  * refusal rates appeared as 7/7, 4/7 and 3/7 in different sections with no
    statement of which was gate-only and which was end-to-end.

A reader cannot tell a stale number from a current one. A test can, as long as
the number has a single source of truth - config.py for settings, the JSON
result files for measurements. These tests fail when prose and code disagree,
which turns documentation drift from something found in review into something
found by `pytest`.

They deliberately do NOT check prose, structure or wording. Only numbers and
variable names that have a machine-readable counterpart.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.config import CONFIG

README = CONFIG.project_root / "README.md"
RESULTS = CONFIG.project_root / "evaluation" / "results"


@pytest.fixture(scope="module")
def readme() -> str:
    return README.read_text(encoding="utf-8")


# --------------------------------------------------------------------------
# The configuration table and the diagram must agree with config.py
# --------------------------------------------------------------------------
# Every gate value the README states anywhere, with the config field that owns
# it. A value written in the README that is not in this map is not checked -
# the map is the list of claims under test, and adding a claim to the README
# means adding it here.
DOCUMENTED_SETTINGS: dict[str, tuple[str, str]] = {
    "POOL_FLOOR": ("pool_floor", "-3.0"),
    "RELATIVE_MARGIN": ("relative_margin", "9.0"),
    "ABSOLUTE_FLOOR": ("absolute_floor", "-8.0"),
    "RELEVANCE_THRESHOLD": ("relevance_threshold", "-6.0"),
    "TIER_RELEVANCE_THRESHOLD": ("tier_relevance_threshold", "-3.0"),
    "VECTOR_TOP_K": ("vector_top_k", "20"),
    "BM25_TOP_K": ("bm25_top_k", "20"),
    "RERANK_CANDIDATES": ("rerank_candidates", "18"),
    "FINAL_TOP_K": ("final_top_k", "5"),
    "RRF_K": ("rrf_k", "60"),
    "CHUNK_SIZE_TOKENS": ("chunk_size_tokens", "220"),
    "CHUNK_OVERLAP_TOKENS": ("chunk_overlap_tokens", "40"),
    "MAX_CONTEXT_BLOCKS": ("max_context_blocks", "8"),
    "TIER_TOP_K": ("tier_top_k", "3"),
}


@pytest.mark.parametrize("env_name", sorted(DOCUMENTED_SETTINGS))
def test_documented_value_matches_config(env_name):
    """The value the README writes for a setting is the value config.py holds.

    Checked against the LIVE config object rather than against a parse of
    config.py, so an environment override that changes the running system also
    fails this test - which is correct: the README describes the defaults, and
    a run with different values is not the system the README documents.
    """
    field, documented = DOCUMENTED_SETTINGS[env_name]
    actual = getattr(CONFIG, field)
    assert str(float(documented)) == str(float(actual)) if isinstance(
        actual, float
    ) else int(documented) == int(actual), (
        f"README documents {env_name} = {documented} but config.{field} = {actual}"
    )


def test_diagram_and_config_table_name_the_same_gate_variables(readme):
    """The diagram and the configuration table must not describe different gates.

    This is the specific defect from the carry-over list: the diagram quoted
    POOL_FLOOR while the table's headline row quoted RELEVANCE_THRESHOLD, so
    the two halves of the README disagreed about which threshold decides
    whether an answer is produced.
    """
    diagram = re.search(r"GATES \+ TIER SELECTION.*?<= 8 chunks", readme, re.DOTALL)
    assert diagram, "architecture diagram's gate block not found"
    block = diagram.group(0)
    # The diagram must name the two gates that are actually live.
    assert "POOL_FLOOR" in block
    assert "RELATIVE_MARGIN" in block
    assert "ABSOLUTE_FLOOR" in block
    # And must NOT present the legacy absolute threshold as the live gate.
    assert "RELEVANCE_THRESHOLD" not in block, (
        "the diagram names the legacy RELEVANCE_THRESHOLD as if it were live; "
        "it is only read when USE_RELATIVE_GATE=false"
    )


def test_legacy_thresholds_are_labelled_as_legacy(readme):
    """RELEVANCE_THRESHOLD and TIER_RELEVANCE_THRESHOLD are inactive by default.

    `use_relative_gate` is True, so both are read only when it is turned off.
    Stating their values without that condition reads as though they were the
    operating thresholds.
    """
    assert CONFIG.use_relative_gate, (
        "this test encodes the default; if USE_RELATIVE_GATE is now false the "
        "README's labelling needs to change with it"
    )
    for name in ("RELEVANCE_THRESHOLD", "TIER_RELEVANCE_THRESHOLD"):
        rows = [line for line in readme.splitlines()
                if line.strip().startswith(f"| `{name}`")]
        assert rows, f"no configuration-table row for {name}"
        for row in rows:
            assert "Legacy" in row or "legacy" in row, (
                f"configuration row for {name} does not say it is legacy: {row}"
            )


# --------------------------------------------------------------------------
# Corpus and test-count claims
# --------------------------------------------------------------------------
def test_scale_line_matches_the_corpus_report(readme):
    """The headline scale line must match the generated composition report."""
    composition = RESULTS / "corpus_composition.json"
    if not composition.exists():
        pytest.skip("run scripts/corpus_report.py first")
    report = json.loads(composition.read_text(encoding="utf-8"))

    match = re.search(
        r"\*\*Scale[^*]*\*\*[^\n]*?([\d,]+)\s+documents[^\n]*?([\d,]+)\s+chunks",
        readme, re.IGNORECASE,
    )
    assert match, "no '<n> documents ... <n> chunks' scale line found in the README"
    documents = int(match.group(1).replace(",", ""))
    chunks = int(match.group(2).replace(",", ""))
    assert documents == report["documents"], (
        f"README says {documents} documents, report says {report['documents']}"
    )
    assert chunks == report["chunks"], (
        f"README says {chunks} chunks, report says {report['chunks']}"
    )


def test_tier_table_matches_the_corpus_report(readme):
    """The per-tier table in the knowledge-base section must match the report.

    This is the table most likely to drift, because it is the one a reader
    looks at first and the one that changes every time the corpus is topped
    up. Parsed from the README and compared row by row.
    """
    composition = RESULTS / "corpus_composition.json"
    if not composition.exists():
        pytest.skip("run scripts/corpus_report.py first")
    report = json.loads(composition.read_text(encoding="utf-8"))

    rows = re.findall(
        r"^\|\s*`([a-z_]+)`\s*\|\s*([\d,]+)\s*\|[^|]*\|\s*([\d,]+)\s*\|",
        readme, re.MULTILINE,
    )
    if not rows:
        pytest.skip("no `tier` | documents | ... | chunks table found")

    mismatches = []
    for tier, documents, chunks in rows:
        expected_documents = report["documents_by_tier"].get(tier)
        expected_chunks = report["chunks_by_tier"].get(tier)
        if expected_documents is None:
            mismatches.append(f"{tier}: in the README but not in the corpus")
            continue
        if int(documents.replace(",", "")) != expected_documents:
            mismatches.append(
                f"{tier}: README {documents} documents, actual {expected_documents}"
            )
        if int(chunks.replace(",", "")) != expected_chunks:
            mismatches.append(
                f"{tier}: README {chunks} chunks, actual {expected_chunks}"
            )
    assert not mismatches, mismatches


def test_every_live_tier_appears_in_the_readme(readme):
    composition = RESULTS / "corpus_composition.json"
    if not composition.exists():
        pytest.skip("run scripts/corpus_report.py first")
    report = json.loads(composition.read_text(encoding="utf-8"))
    missing = [tier for tier in report["documents_by_tier"]
               if f"`{tier}`" not in readme]
    assert not missing, f"tiers in the corpus but not documented: {missing}"


def test_test_count_claim_is_not_wildly_stale(readme):
    """The README states a unit-test count; it must be in the right ballpark.

    An exact match would make this test fail every time a test is added, which
    would make it noise. A 15% band catches "424 tests" surviving into a suite
    of 700 while tolerating ordinary growth.
    """
    match = re.search(r"([\d,]+)\s+unit tests", readme)
    if not match:
        pytest.skip("no unit-test count claimed in the README")
    claimed = int(match.group(1).replace(",", ""))

    import subprocess

    result = subprocess.run(
        [sys.executable, "-m", "pytest", "--collect-only", "-q"],
        cwd=CONFIG.project_root, capture_output=True, text=True, timeout=600,
    )
    # pytest prints "980/1154 tests collected (174 deselected)". Take the
    # SELECTED count, not the total: the total includes the integration
    # tests pytest.ini deselects, while the README's figure is a count of
    # unit tests. Comparing the one with the other made this test fail for
    # a README that was nearly right, and would have passed a README
    # overstating the unit count by 15%.
    selected = re.search(r"(\d+)/(\d+)\s+tests? collected", result.stdout)
    if selected:
        actual = int(selected.group(1))
    else:
        plain = re.search(r"(\d+)\s+tests? collected", result.stdout)
        if not plain:
            pytest.skip(
                f"could not read a collected count from pytest: {result.stdout[-300:]}"
            )
        actual = int(plain.group(1))
    ratio = claimed / actual if actual else 0
    assert 0.85 <= ratio <= 1.15, (
        f"README claims {claimed} unit tests, pytest collects {actual}"
    )


# --------------------------------------------------------------------------
# Refusal figures must be labelled gate-only or end-to-end
# --------------------------------------------------------------------------
_REFUSAL_RE = re.compile(r"refusals?\s+(\d+)\s*/\s*(\d+)", re.IGNORECASE)


def test_every_refusal_figure_says_which_kind_it_is(readme):
    """A bare "refusals 4/7" is ambiguous and was the carry-over defect.

    Gate-only refusals (the code refuses before any model call) and end-to-end
    refusals (the answer contains the insufficient-context message, from the
    gate OR the prompt) are different measurements of different layers. Every
    occurrence must say which one it is, within the same sentence.
    """
    unlabelled: list[str] = []
    for match in _REFUSAL_RE.finditer(readme):
        start = max(0, match.start() - 180)
        window = readme[start:match.end() + 60].lower()
        if not any(marker in window for marker in
                   ("gate-only", "gate only", "end-to-end", "end to end",
                    "total end", "gate-and-prompt")):
            unlabelled.append(readme[max(0, match.start() - 90):match.end() + 30]
                              .replace("\n", " "))
    assert not unlabelled, (
        f"{len(unlabelled)} refusal figure(s) with no gate-only/end-to-end "
        f"label: {unlabelled[:4]}"
    )


# --------------------------------------------------------------------------
# Section numbering
# --------------------------------------------------------------------------
def test_section_numbers_are_monotonic(readme):
    """Headings must not go backwards.

    The carry-over list reported "6.5a before 6.5". The check is on the
    numeric part so that a lettered sub-section (6.5a) sorts after its parent
    (6.5) rather than before it.
    """
    headings: list[tuple[str, tuple]] = []
    for line in readme.splitlines():
        match = re.match(r"^#{2,4}\s+(\d+)([a-z]?)\.(\d+)?([a-z]?)", line)
        if not match:
            continue
        major, major_letter, minor, minor_letter = match.groups()
        key = (
            int(major),
            major_letter or "",
            int(minor) if minor else -1,
            minor_letter or "",
        )
        headings.append((line.strip(), key))

    out_of_order = [
        (previous[0], current[0])
        for previous, current in zip(headings, headings[1:])
        if current[1] < previous[1]
    ]
    assert not out_of_order, f"headings out of order: {out_of_order[:4]}"


def test_no_duplicate_section_numbers(readme):
    numbers = re.findall(r"^#{2,4}\s+(\d+[a-z]?(?:\.\d+[a-z]?)?)\.?\s", readme,
                         re.MULTILINE)
    duplicates = {n for n in numbers if numbers.count(n) > 1}
    assert not duplicates, f"duplicate section numbers: {sorted(duplicates)}"


# --------------------------------------------------------------------------
# Claimed results must match the saved JSON
# --------------------------------------------------------------------------
def test_claimed_result_files_exist(readme):
    """Every evaluation/results/<file> the README CITES must be present.

    A path that appears as the OUTPUT of a command the reader is told to run
    (`python scripts/evaluate.py --save evaluation/results/run.json`) is not a
    citation - the file is supposed not to exist until they run it. Only paths
    cited as evidence are checked.
    """
    cited: set[str] = set()
    for line in readme.splitlines():
        if re.search(r"(?:^\s*(?:\$|>)?\s*python\b|--save|--json\b|--markdown\b|"
                     r"--report\b|-o\s)", line):
            continue
        cited.update(re.findall(r"evaluation/results/([A-Za-z0-9_.-]+\.[a-z]+)", line))
    missing = sorted(name for name in cited if not (RESULTS / name).exists())
    assert not missing, f"README cites missing result files: {missing}"
