"""
Generate the Playwright e2e fixtures from the REAL API.

    python scripts/dump_e2e_fixtures.py

WHY THIS SCRIPT EXISTS. The first version of the e2e fixtures was written by
hand from the OpenAPI schema, and it was wrong three times in a row: it
omitted a required field (`ReadinessResponse.components`), it wrapped a bare
array in a pagination envelope (`GET /eval/runs`), and it invented key names
for the corpus stats (`documents_by_tier` where the API returns `tiers`). Each
mistake produced a blank page in the browser and a wall of failing specs that
said nothing about the UI.

Hand-written fixtures cannot be type-checked against the schema, because a
literal object is not validated by anything. So they are generated instead:
this script builds the real FastAPI application, swaps in the same fakes the
Python API tests use, and records what the real handlers actually return. The
shapes are then correct by construction, and a schema change shows up as a
diff in a committed file rather than as a mystery in a browser.

The fake pipeline comes from `tests/console/conftest.py` so there is one
definition of the fakes, not two.
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests" / "console"))

OUT_DIR = ROOT / "web" / "e2e" / "fixtures"

os.environ["CONSOLE_ENVIRONMENT"] = "development"
os.environ["CONSOLE_CACHE_ENABLED"] = "false"
os.environ["CONSOLE_RATE_LIMIT_ENABLED"] = "false"
os.environ["CONSOLE_RETENTION_JOB_ENABLED"] = "false"
os.environ["CONSOLE_LOG_LEVEL"] = "ERROR"


def main() -> int:
    import tempfile

    from fastapi.testclient import TestClient

    import service.state as state_module
    from conftest import (  # type: ignore[import-not-found]
        FakeChunk,
        FakePipeline,
        FakeRetriever,
        make_fake_answer,
    )
    from service.core.cache import AnswerCache
    from service.core.config import Settings
    from service.core.config import get_settings as real_get_settings
    from service.core.executor import BoundedExecutor
    from service.core.security import Principal, Role, require_admin
    from service.db import session as db_session
    from service.main import create_app
    from service.repositories.corpus import CorpusRepository
    from service.services.pipeline import MANAGER, PipelineState

    tmp = Path(tempfile.mkdtemp(prefix="e2e-fixtures-"))

    settings = Settings(
        _env_file=None,
        database_url=f"sqlite+pysqlite:///{(tmp / 'fixtures.db').as_posix()}",
        cache_enabled=False,
        rate_limit_enabled=False,
        retention_job_enabled=False,
    )
    db_session.init_engine(settings)

    # Two documents, two tiers, so the Compare page's rank-movement table has
    # a row where one method did not return the chunk - the most informative
    # cell on that page and the one most likely to be rendered wrongly.
    chunks = [
        FakeChunk(
            chunk_id="clinical_reference/breast_cancer::12",
            document_id="clinical_reference/breast_cancer",
            source_tier="clinical_reference",
            title="Breast Cancer Treatment (PDQ) - Health Professional Version",
            section="Systemic Therapy for Stages I, II, and III Breast Cancer",
            text=(
                "The first decision regarding systemic therapy is whether it "
                "should be given before or after surgery."
            ),
            source_url="https://www.cancer.gov/types/breast/hp/breast-treatment-pdq",
            section_role="medical:treatment",
        ),
        FakeChunk(
            chunk_id="patient_facing/pdq_breast_treatment::4",
            document_id="patient_facing/pdq_breast_treatment",
            source_tier="patient_facing",
            title="Breast Cancer Treatment (PDQ) - Patient Version",
            section="Treatment Option Overview",
            text="Different types of treatment are available for people with breast cancer, including surgery, radiation therapy and medicines.",
            source_url="https://www.cancer.gov/types/breast/patient/breast-treatment-pdq",
            section_role="medical:treatment",
        ),
        FakeChunk(
            chunk_id="clinical_trials/breast_a_study_nct01234567::0",
            document_id="clinical_trials/breast_a_study_nct01234567",
            source_tier="clinical_trials",
            title="A Study of X in Early Breast Cancer",
            section="Eligibility Criteria",
            text="Inclusion: histologically confirmed invasive breast carcinoma, adequate organ function, and no prior systemic therapy for metastatic disease.",
            source_url="https://clinicaltrials.gov/study/NCT01234567",
            section_role="trial_record:eligibility",
        ),
    ]

    # The pipeline's own near-duplicate filter compares `indexed_text`; the fakes share one default,
    # so without this every fake chunk looks identical to the first and all but one are merged away.
    for _chunk in chunks:
        _chunk.indexed_text = f"{_chunk.title}. {_chunk.section}. {_chunk.text}"

    class MethodVaryingRetriever(FakeRetriever):
        """A retriever whose results differ between methods.

        The default fake returns the same list for every method, which makes
        the Compare page's most informative cell - a blank where a method did
        not return the chunk at all - impossible to render, and therefore
        impossible to test. BM25 here drops the last chunk and vector drops
        the first, which is the realistic case: the two retrievers disagree,
        and that disagreement is what RRF exists to combine.
        """

        def retrieve(self, query: str, method: str = "hybrid_rerank", top_k: int | None = None):
            items = super().retrieve(query, method, top_k)
            if method == "bm25":
                return items[:-1]
            if method == "vector":
                return items[1:]
            return items

    pipeline = FakePipeline()
    monkeyed_state = PipelineState(
        pipeline=pipeline,
        retriever=MethodVaryingRetriever(chunks),
        index_version="5ebca85c362e1f9a",
        documents=3,
        chunks=len(chunks),
        config_hash="cfg0000000000000",
        prompt_hash="prm0000000000000",
        provider_name="gemini",
        model_name="gemini-flash-lite-latest",
        llm_available=True,
        loaded_at=0.0,
        index_dir=str(tmp / "indexes"),
    )
    MANAGER._state = monkeyed_state  # noqa: SLF001
    MANAGER._models_warm = True  # noqa: SLF001

    state_module._executor = BoundedExecutor(settings)  # noqa: SLF001
    state_module._cache = AnswerCache(settings)  # noqa: SLF001
    manifest_dir = tmp / "manifests"
    manifest_dir.mkdir(parents=True, exist_ok=True)
    (manifest_dir / "fixtures__demo.json").write_text(
        json.dumps(
            {
                "source": "demo",
                "tier": "mixed",
                "documents": [
                    {
                        "document_id": "clinical_reference/breast_cancer",
                        "source": "pdq_catalog",
                        "url": "https://www.cancer.gov/types/breast/hp/breast-treatment-pdq",
                        "license": "public domain (U.S. Government work)",
                        "cancer_type": "breast",
                        "words": 24180,
                        "fetched_at": "2026-11-07T14:44:33+00:00",
                    },
                    {
                        "document_id": "patient_facing/pdq_breast_treatment",
                        "source": "pdq_catalog",
                        "url": "https://www.cancer.gov/types/breast/patient/breast-treatment-pdq",
                        "license": "public domain (U.S. Government work)",
                        "cancer_type": "breast",
                        "words": 4120,
                        "fetched_at": "2026-11-07T14:45:02+00:00",
                    },
                    {
                        "document_id": "clinical_trials/breast_a_study_nct01234567",
                        "source": "clinicaltrials",
                        "url": "https://clinicaltrials.gov/study/NCT01234567",
                        "license": "public domain (U.S. Government work)",
                        "cancer_type": "breast",
                        "words": 1420,
                        "fetched_at": "2026-11-07T16:31:10+00:00",
                    },
                ],
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    state_module._corpus = CorpusRepository(  # noqa: SLF001
        chunks=chunks,
        manifest_dir=manifest_dir,
        index_dir=tmp / "indexes",
    )
    state_module._started_at = 1.0  # noqa: SLF001

    app = create_app()
    app.dependency_overrides[real_get_settings] = lambda: settings
    # The Operations page is admin-only; the fixture records what an
    # authorised operator sees, and the spec separately checks the 403 path.
    app.dependency_overrides[require_admin] = lambda: Principal(role=Role.ADMIN)
    client = TestClient(app, raise_server_exceptions=False)

    OUT_DIR.mkdir(parents=True, exist_ok=True)

    # ---------------------------------------------------------------- answers
    ANSWER_TEXT = """## What the Clinical Reference States

The documentation states that the first decision regarding systemic therapy is
whether it should be given before or after surgery [1].

## What Patient-Facing Material Says

Plain-language material describes the available types of treatment [2].

This describes documented treatment approaches, not a recommendation. Cancer
treatment decisions require an oncologist's evaluation of the complete
clinical picture, which this system does not have access to.
"""

    REFUSAL_TEXT = """The available documentation does not contain enough information to answer this question.

The retrieval stage ran normally, but the best passage it found scored -4.21,
below the configured relevance threshold of -3.00. Rather than ask the model to
answer from weak context, the pipeline declined here.

Nearest material in the knowledge base: Breast Cancer Treatment (PDQ) - Health Professional Version (clinical_reference).
Try rephrasing using the vocabulary the documents use, or ask about a topic that is in scope.
"""

    written: list[tuple[str, int]] = []

    def dump(name: str, payload: object) -> None:
        path = OUT_DIR / f"{name}.json"
        text = json.dumps(payload, indent=2) + "\n"
        path.write_text(text, encoding="utf-8")
        written.append((name, len(text)))

    def get(path: str, name: str) -> None:
        response = client.get(path)
        if response.status_code != 200:
            raise SystemExit(f"GET {path} -> {response.status_code}: {response.text[:300]}")
        dump(name, response.json())

    def post_query(name: str, **answer_overrides: object) -> None:
        pipeline.next_answer = make_fake_answer(**answer_overrides)
        response = client.post(
            "/api/v1/query",
            json={"question": "What treatment options exist for stage II breast cancer?"},
        )
        if response.status_code != 200:
            raise SystemExit(f"POST /query -> {response.status_code}: {response.text[:300]}")
        dump(name, response.json())

    post_query(
        "query_answer",
        answer=ANSWER_TEXT,
        sections_included=["clinical_reference", "patient_facing"],
    )
    post_query(
        "query_refusal",
        answer=REFUSAL_TEXT,
        generated=False,
        error="relevance_gate",
        sections_included=[],
        citations=None,
    )
    post_query(
        "query_retrieval_only",
        answer="",
        generated=False,
        error="429 rate limited: quota exhausted",
        sections_included=[],
        citations=None,
    )

    response = client.post(
        "/api/v1/retrieve",
        json={
            "question": "What treatment options exist for stage II breast cancer?",
            "method": "all",
            "top_k": 10,
        },
    )
    if response.status_code != 200:
        raise SystemExit(f"POST /retrieve -> {response.status_code}: {response.text[:300]}")
    dump("retrieve_all", response.json())

    get("/api/v1/documents?page=1&page_size=25", "documents")
    get("/api/v1/documents/clinical_reference/breast_cancer", "document_detail")
    get("/api/v1/corpus/stats", "corpus_stats")
    get("/api/v1/corpus/facets", "corpus_facets")
    get("/api/v1/eval/runs", "eval_runs")

    # The run DETAIL, not just the list: the "synthetic questions" badge -
    # the single most important label in the evaluation UI - is rendered from
    # the detail payload's per-set `synthetic` flag.
    runs = client.get("/api/v1/eval/runs").json()
    def has_synthetic_set(run_id: str) -> bool:
        detail = client.get(f"/api/v1/eval/runs/{run_id}").json()
        return any(s.get("synthetic") for s in detail.get("sets", []))

    # The badge test needs a run with a synthetic set; the newest metrics run may have none.
    metrics_run = next(
        (row["run_id"] for row in runs if row.get("kind") == "metrics" and has_synthetic_set(row["run_id"])),
        next((row["run_id"] for row in runs if row.get("kind") == "metrics"), runs[0]["run_id"] if runs else None),
    )
    if metrics_run is None:
        raise SystemExit("no evaluation runs found; run the measurement scripts first")
    get(f"/api/v1/eval/runs/{metrics_run}", "eval_run_detail")
    dump("eval_run_id", {"run_id": metrics_run})
    get("/readyz", "readyz")
    get("/api/v1/admin/runtime", "admin_runtime")
    get("/api/v1/admin/queries", "admin_queries")

    # --- depth control: the real /explain and /glossary handlers -------------
    from src.llm_provider import LLMResponse

    class _SummaryProvider:
        def generate(self, system_prompt: str, user_prompt: str) -> LLMResponse:
            return LLMResponse(
                text="Different types of treatment are available for people with breast cancer [1].",
                provider="fake", model="fake", ok=True,
            )

    pipeline.provider = _SummaryProvider()
    section = "## Patient Information\nTreatment options for breast cancer are described [1]."
    explain_body = {"section_id": "Patient Information", "section_text": section,
                    "question": "What treatment options exist for stage II breast cancer?"}
    for name, extra in (
        ("explain_medium", {"depth": "medium"}),
        ("explain_large", {"depth": "large"}),
        ("explain_medium_summary", {"depth": "medium", "summary": True}),
    ):
        response = client.post("/api/v1/explain", json={**explain_body, **extra})
        if response.status_code != 200:
            raise SystemExit(f"POST /explain -> {response.status_code}: {response.text[:300]}")
        dump(name, response.json())
    response = client.post("/api/v1/explain", json={"term": "PD-1", "depth": "medium"})
    dump("explain_term_medium", response.json())
    get("/api/v1/glossary", "glossary")
    get("/api/v1/glossary/PD-1", "glossary_term_defined")
    get("/api/v1/glossary/ECOG%20performance%20status", "glossary_term_undefined")

    response = client.post(
        "/api/v1/feedback",
        json={"request_id": "e2e0000000000001", "rating": 4, "category": "helpful"},
    )
    dump("feedback", response.json())

    state_module.shutdown_state()
    db_session.dispose()

    print(f"wrote {len(written)} fixtures to {OUT_DIR}")
    for name, size in written:
        print(f"  {name:24s} {size:>8,d} bytes")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
