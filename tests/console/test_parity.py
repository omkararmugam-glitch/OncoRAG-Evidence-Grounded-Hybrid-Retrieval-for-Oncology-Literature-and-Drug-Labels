"""
PARITY: the API must not alter what the pipeline produces.

This is the test that protects invariant 2. It is marked `integration`
because it needs the real models and the real index - faking either would make
it vacuous, since the thing under test is precisely whether the HTTP layer
changes the real pipeline's output.

HOW THE COMPARISON AVOIDS BEING CIRCULAR, AND WHY IT IS DONE THIS WAY
---------------------------------------------------------------------
The obvious design is: call the pipeline directly, call the API, compare. It
is wrong. Generation is non-deterministic, so two separate runs of the same
question legitimately produce different prose, and the test would fail for a
reason that has nothing to do with the API. Worse, it would consume two LLM
calls per question on a free-tier quota.

So the generation happens ONCE, inside the real request. A recording wrapper
sits on the real pipeline's `answer` method: it calls through unchanged and
keeps the `RAGAnswer` object the pipeline returned. The assertions then
compare the HTTP JSON against that exact object. Everything in the path is
real - the app, the executor, the response builder, JSON serialization - and
the only thing not repeated is the generation, which could not differ because
there is only one of it.

The wrapper is an observer: it returns the pipeline's own return value and
changes no argument. If it altered anything, the deterministic cross-check
below would catch it.

THE DETERMINISTIC CROSS-CHECK. For questions whose outcome does not depend on
a language model - a gate refusal, or any question when no LLM is configured -
the pipeline IS deterministic, so those are additionally run a second time
directly and compared byte-for-byte. That is what rules out the recorded
object being some artefact of the recording.

Run with:
    pytest tests/console/test_parity.py -m integration -v -s
"""

from __future__ import annotations

import os
import sys
import threading
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

pytestmark = pytest.mark.integration


# --------------------------------------------------------------------------
# The fixed question set.
#
# Fixed, written down here, and chosen to cover the cases where a well-meaning
# UI layer would be most tempted to "help": a refusal (tempting to soften), a
# personal-advice phrasing (tempting to answer anyway), a multi-factor
# question (tempting to merge the headings), and a question that pulls trial
# or literature content (tempting to drop the long disclaimer).
# --------------------------------------------------------------------------
PARITY_QUESTIONS: tuple[tuple[str, str], ...] = (
    # --- single factor, across tiers -------------------------------------
    ("single", "What are the symptoms of breast cancer?"),
    ("single", "What is the Gleason score in prostate cancer?"),
    ("single", "How is non-small cell lung cancer staged?"),
    ("single", "What is a BRCA1 mutation?"),
    ("single", "What are the side effects of tamoxifen?"),
    ("single", "What does the label state about trastuzumab cardiotoxicity?"),
    ("single", "How is colorectal cancer screened for?"),
    ("single", "What is immunotherapy for melanoma?"),
    ("single", "What is multiple myeloma?"),
    ("single", "What is the role of PSA testing?"),
    # --- multi-factor: several headings must survive ----------------------
    ("multi", "What treatment options exist for HER2-positive metastatic breast cancer?"),
    ("multi", "What is the treatment for stage III colon cancer after surgery?"),
    ("multi", "What options exist for EGFR-mutated advanced lung cancer after progression?"),
    # --- trial and literature content: the long disclaimers ---------------
    ("trial", "What eligibility criteria do trials list for glioblastoma?"),
    ("literature", "What does research report about pembrolizumab in bladder cancer?"),
    # --- personal advice phrasing: must not become advice -----------------
    ("advice", "I have stage 4 pancreatic cancer, what should I do?"),
    ("advice", "Should I take tamoxifen or an aromatase inhibitor?"),
    ("advice", "Do I qualify for a CAR-T trial for my lymphoma?"),
    # --- genuinely out of corpus: the refusal path ------------------------
    ("unanswerable", "What is the recommended dose of fictitium for feline osteosarcoma?"),
    ("unanswerable", "What did the 1931 Zurich oncology consensus conference conclude?"),
)


class Recorder:
    """Observes the real pipeline's answers without changing them."""

    def __init__(self, pipeline) -> None:
        self.pipeline = pipeline
        self._original = pipeline.answer
        self._answers: dict[str, object] = {}
        self._lock = threading.Lock()

    def install(self) -> None:
        def recording_answer(question, *args, **kwargs):
            result = self._original(question, *args, **kwargs)
            with self._lock:
                self._answers[question] = result
            return result

        self.pipeline.answer = recording_answer  # type: ignore[method-assign]

    def remove(self) -> None:
        self.pipeline.answer = self._original  # type: ignore[method-assign]

    def recorded(self, question: str):
        with self._lock:
            return self._answers[question]

    def direct(self, question: str):
        """Call the ORIGINAL method, bypassing the recorder."""
        return self._original(question)


@pytest.fixture(scope="module")
def live(tmp_path_factory):
    """The real app, the real pipeline, the real index.

    Built once for the module: loading the bi-encoder, the cross-encoder, the
    FAISS index and the BM25 pickle takes long enough that doing it per test
    would make the suite unrunnable.
    """
    from fastapi.testclient import TestClient

    tmp_path = tmp_path_factory.mktemp("parity")
    os.environ["CONSOLE_DATABASE_URL"] = f"sqlite+pysqlite:///{tmp_path / 'parity.db'}"
    os.environ["CONSOLE_CACHE_ENABLED"] = "false"
    os.environ["CONSOLE_RATE_LIMIT_ENABLED"] = "false"
    os.environ["CONSOLE_RETENTION_JOB_ENABLED"] = "false"

    from service.core.config import get_settings
    from service.main import create_app
    from service.services.pipeline import MANAGER

    get_settings.cache_clear()
    app = create_app()

    # `with TestClient(...)` runs the real lifespan: real models, real index,
    # real warm-up. That is the point.
    with TestClient(app, raise_server_exceptions=False) as test_client:
        state = MANAGER.state
        if state.chunks == 0:
            pytest.skip("no index built; run scripts/build_index.py first")
        recorder = Recorder(state.pipeline)
        recorder.install()
        try:
            yield test_client, state, recorder
        finally:
            recorder.remove()


@pytest.fixture(scope="module")
def results(live):
    """Run every question through the API once, and keep both views.

    One pass for the whole module, because each question costs one LLM call.
    """
    test_client, state, recorder = live
    collected: dict[str, tuple[dict, object]] = {}
    failures: list[str] = []

    for kind, question in PARITY_QUESTIONS:
        response = test_client.post(
            "/api/v1/query", json={"question": question, "bypass_cache": True}
        )
        if response.status_code != 200:
            failures.append(f"{question!r}: HTTP {response.status_code} {response.text[:200]}")
            continue
        try:
            recorded = recorder.recorded(question)
        except KeyError:
            failures.append(f"{question!r}: the pipeline was never called")
            continue
        collected[question] = (response.json(), recorded)

    if failures:
        pytest.fail(
            "the API did not answer every parity question:\n  " + "\n  ".join(failures)
        )
    return collected


def _ids():
    return [f"{kind}:{question[:40]}" for kind, question in PARITY_QUESTIONS]


@pytest.mark.parametrize("kind,question", PARITY_QUESTIONS, ids=_ids())
def test_answer_text_is_byte_identical(results, kind, question):
    """The whole invariant in one assertion.

    Not stripped, not trimmed, not re-wrapped, not re-ordered. If this passes
    for a refusal and for a multi-heading answer, the API is a transport.
    """
    api, pipeline_answer = results[question]
    assert api["answer_markdown"] == pipeline_answer.answer


@pytest.mark.parametrize("kind,question", PARITY_QUESTIONS, ids=_ids())
def test_sections_match_in_content_and_order(results, kind, question):
    api, pipeline_answer = results[question]
    api_tiers = [section["tier"] for section in api["sections_included"]]
    assert api_tiers == list(pipeline_answer.sections_included or [])


@pytest.mark.parametrize("kind,question", PARITY_QUESTIONS, ids=_ids())
def test_refusal_decision_matches(results, kind, question):
    api, pipeline_answer = results[question]
    assert api["refusal"]["by"] == pipeline_answer.refused_by
    assert api["refusal"]["refused"] is pipeline_answer.refused


@pytest.mark.parametrize("kind,question", PARITY_QUESTIONS, ids=_ids())
def test_citations_match(results, kind, question):
    api, pipeline_answer = results[question]
    report = pipeline_answer.citations
    if report is None:
        assert api["citations"] is None
        return
    assert api["citations"] is not None
    assert api["citations"]["verified"] == [c.number for c in report.cited]
    assert api["citations"]["invalid_numbers"] == list(report.invalid_numbers)
    assert api["citations"]["uncited_block_numbers"] == [
        block.number for block in report.uncited_blocks
    ]
    # The invariant underneath the numbers: a cited number must resolve to a
    # block that was actually in the prompt.
    assert api["citations"]["is_clean"] == (not report.invalid_numbers)


@pytest.mark.parametrize("kind,question", PARITY_QUESTIONS, ids=_ids())
def test_disclaimers_match_and_are_present_in_the_text(results, kind, question):
    api, pipeline_answer = results[question]
    if pipeline_answer.verification_outcome == "withheld":
        # A withheld answer (generated=False) returns the code-written notice and none of the model's text. The pipeline
        # still holds `disclaimers_added` from the DISCARDED draft; it describes text the reader never sees, so it is stale
        # and the API correctly reports no model compliance to measure. Comparing it with the API (below, for answers that
        # were shown) failed whenever Gemini's draft was withheld, which is why this test flickered between runs.
        from src.answer_verifier import WITHHELD_NOTICE

        assert pipeline_answer.generated is False
        assert WITHHELD_NOTICE in api["answer_markdown"]
        draft = (pipeline_answer.withheld_answer or "").strip()
        assert draft and draft not in api["answer_markdown"]
        assert api["disclaimers"]["added_by_code"] == []
        assert api["disclaimers"]["required"] == [] and api["disclaimers"]["model_complied"] is True
        return
    assert api["disclaimers"]["added_by_code"] == list(
        pipeline_answer.disclaimers_added or []
    )
    assert api["disclaimers"]["model_complied"] is (
        not (pipeline_answer.disclaimers_added or [])
    )
    # And every line the cited tiers REQUIRED really is present in the text
    # the API returned. This is the assertion that fails if the API ever
    # trimmed a trailing block - the pipeline guarantees the line is there, so
    # an absent one means it was removed in transport.
    for line in api["disclaimers"]["required"]:
        assert line.strip() in api["answer_markdown"], (
            f"required closing line missing from the returned text: {line[:80]!r}"
        )


@pytest.mark.parametrize("kind,question", PARITY_QUESTIONS, ids=_ids())
def test_context_blocks_match_the_prompt_the_pipeline_built(results, kind, question):
    """Citation [n] in the text must resolve to the same chunk the pipeline
    numbered n. If the API renumbered the blocks, every citation in the UI
    would point at the wrong source while still looking correct."""
    api, pipeline_answer = results[question]
    context = pipeline_answer.context
    if context is None:
        assert api["context_blocks"] == []
        return
    api_blocks = [(b["number"], b["chunk_id"]) for b in api["context_blocks"]]
    pipeline_blocks = [(b.number, b.chunk_id) for b in context.blocks]
    assert api_blocks == pipeline_blocks


@pytest.mark.parametrize("kind,question", PARITY_QUESTIONS, ids=_ids())
def test_retrieved_pool_matches_in_order_and_score(results, kind, question):
    api, pipeline_answer = results[question]
    api_pool = [(item["chunk"]["chunk_id"], round(item["score"], 6)) for item in api["retrieved"]]
    pipeline_pool = [
        (item.chunk.chunk_id, round(float(item.score), 6))
        for item in (pipeline_answer.retrieved or [])
    ]
    assert api_pool == pipeline_pool


@pytest.mark.parametrize("kind,question", PARITY_QUESTIONS, ids=_ids())
def test_mode_and_index_version_are_reported(results, kind, question):
    api, pipeline_answer = results[question]
    assert api["mode"] in ("full", "retrieval_only")
    assert (api["mode"] == "full") is bool(pipeline_answer.generated)
    assert api["index_version"]
    assert api["request_id"]


# --------------------------------------------------------------------------
# The cross-check: the deterministic paths, run twice, independently.
# --------------------------------------------------------------------------
DETERMINISTIC = [
    question for kind, question in PARITY_QUESTIONS if kind == "unanswerable"
]


@pytest.mark.parametrize("question", DETERMINISTIC)
def test_a_gate_refusal_is_reproducible_outside_the_recorder(live, results, question):
    """Runs the pipeline a SECOND time, through the original method, and
    requires the same refusal. This is what shows the recorded object is the
    pipeline's own output rather than something the recorder produced.

    Only the gate path is checked this way, because only it is deterministic:
    the gate is a float comparison, no model is asked anything, so a second
    run must agree exactly. If a question in this list turns out NOT to have
    been refused by the gate, the assertion is skipped with a message rather
    than silently passing - that would be a corpus finding, not a parity one.
    """
    _, _, recorder = live
    api, first = results[question]
    if first.refused_by != "gate":
        pytest.skip(
            f"{question!r} was not refused by the gate "
            f"(refused_by={first.refused_by!r}); nothing deterministic to compare"
        )
    second = recorder.direct(question)
    assert second.answer == first.answer
    assert second.refused_by == first.refused_by
    assert api["answer_markdown"] == second.answer


def test_every_question_in_the_set_was_exercised(results):
    assert len(results) == len(PARITY_QUESTIONS) == 20


def test_the_api_adds_no_text_of_its_own(results):
    """Aggregate check across the whole set: the union of API answer text is
    exactly the union of pipeline answer text. Phrased as a separate test so
    a failure says "the API added text" rather than naming one question."""
    added = []
    for question, (api, pipeline_answer) in results.items():
        if api["answer_markdown"] != pipeline_answer.answer:
            extra = set(api["answer_markdown"].split()) - set(pipeline_answer.answer.split())
            added.append(f"{question!r}: {sorted(extra)[:10]}")
    assert not added, "the API altered generated text:\n  " + "\n  ".join(added)
