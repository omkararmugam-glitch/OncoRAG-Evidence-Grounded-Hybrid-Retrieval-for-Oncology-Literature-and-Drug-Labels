"""
Privacy: what gets stored, what gets redacted, and what gets deleted.

There is a free-text box on a cancer-information site. People will type
personal health information into it - their own, or a relative's. These tests
are the enforcement of docs/adr/0004-log-privacy.md, and they are written as
assertions about the DEFAULT configuration, because the default is what runs.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest

from service.core.privacy import normalize_question, question_hash, redact, safe_for_log


# --------------------------------------------------------------------------
# Redaction
# --------------------------------------------------------------------------
@pytest.mark.parametrize(
    "text,kind",
    [
        ("contact me at jane.doe@example.com please", "email"),
        ("see https://mysite.example.org/record/4 for details", "url"),
        ("call me on +44 7700 900123", "phone"),
        ("ring (0117) 496 0000", "phone"),
        ("my number is 555-0199", "phone"),
        ("born 04/07/1968", "dob"),
        ("DOB 1968-07-04", "dob"),
        ("MRN 123456789", "id_number"),
        ("my name is Jane Smith", "name"),
        ("My name is Jane Smith", "name"),
        ("I am Robert Brown and I have a question", "name"),
        ("Dr Alice Fenwick said", "name"),
    ],
)
def test_identifying_patterns_are_redacted(text, kind):
    result = redact(text)
    assert kind in result.counts, result
    assert f"[REDACTED:{kind}]" in result.text


@pytest.mark.parametrize(
    "text",
    [
        # Eponyms. A capitalised-word name rule would destroy all of these,
        # which is why name detection only fires on announced names.
        "What is the Gleason score in prostate cancer?",
        "How is Hodgkin lymphoma staged?",
        "What is a Merkel cell carcinoma?",
        "Ewing sarcoma treatment options",
        "Wilms tumour in children",
        "What does the Karnofsky performance status measure?",
        # Clinical numbers that must survive: doses, stages, percentages.
        "What is the dose of 5-FU at 400 mg/m2?",
        "stage IIIA non-small cell lung cancer",
        "HER2-positive breast cancer with a 20% recurrence risk",
        "What is the 5-year survival rate?",
        # A first-person sentence that is not a name.
        "I am experiencing pain after chemotherapy",
        "I'm looking for information about radiotherapy",
    ],
)
def test_clinical_content_survives_redaction(text):
    result = redact(text)
    assert result.counts == {}, f"redacted {result.counts} from clinical text: {result.text}"
    assert result.text == " ".join(text.split())


def test_an_mrn_is_labelled_as_an_id_not_a_phone_number():
    """The kind matters: the counts are what an operator sees, and a
    mislabelled redaction makes those counts wrong."""
    result = redact("my MRN is 123456789")
    assert "id_number" in result.counts
    assert "phone" not in result.counts


def test_redaction_counts_are_reported_but_the_text_is_not_needed():
    result = redact("I am Jane Doe, email jane@example.com, phone +1 555 123 4567")
    assert result.counts["name"] == 1
    assert result.counts["email"] == 1
    assert result.counts["phone"] == 1
    assert "Jane Doe" not in result.text
    assert "jane@example.com" not in result.text


def test_empty_text_redacts_to_empty():
    result = redact("")
    assert result.text == ""
    assert result.counts == {}
    assert result.redacted_anything is False


def test_safe_for_log_strips_control_characters_and_truncates():
    fragment = safe_for_log("line one\nline\x00two " + "x" * 300, limit=50)
    assert "\n" not in fragment
    assert "\x00" not in fragment
    assert len(fragment) <= 50


# --------------------------------------------------------------------------
# Hashing
# --------------------------------------------------------------------------
def test_question_hash_is_stable_and_normalized():
    assert question_hash("What is BRCA1?") == question_hash("  what is brca1?  ")
    assert len(question_hash("x")) == 64


def test_question_hash_distinguishes_clinically_different_questions():
    assert question_hash("stage II breast cancer") != question_hash("stage 2 breast cancer")
    assert question_hash("HER2-positive") != question_hash("HER2-negative")


def test_normalization_collapses_whitespace_only():
    assert normalize_question("  a   b\tc\n") == "a b c"
    # Punctuation is NOT stripped: "can I?" and "can I" are kept distinct
    # rather than silently merged.
    assert normalize_question("can i?") != normalize_question("can i")


# --------------------------------------------------------------------------
# What reaches the database
# --------------------------------------------------------------------------
def _logged_rows(client):
    from sqlalchemy import select

    from service.db.models import QueryLog
    from service.db.session import session_scope

    with session_scope() as session:
        return session.execute(select(QueryLog).order_by(QueryLog.id)).scalars().all()


def test_question_text_is_not_stored_by_default(client):
    question = "I am Jane Smith and my MRN is 123456789, what is BRCA1 testing?"
    response = client.post("/api/v1/query", json={"question": question})
    assert response.status_code == 200

    rows = _logged_rows(client)
    assert len(rows) == 1
    row = rows[0]
    assert row.question_text is None, "text logging is off by default"
    assert row.question_hash == question_hash(question)
    assert row.question_length == len(question)


def test_stored_text_is_redacted_when_the_flag_is_on(client, monkeypatch):
    """With the flag on, text IS stored - but only after redaction, and the
    decision is made inside the repository so there is one place to check."""
    from service.repositories import logs as logs_module

    # `Settings` is a pydantic-settings model, not a dataclass, so the copy
    # goes through `model_copy`.
    enabled = client.settings.model_copy(update={"log_question_text": True})
    monkeypatch.setattr(logs_module, "get_settings", lambda: enabled)

    question = "My name is Jane Smith, email jane@example.com - what is BRCA1 testing?"
    assert client.post("/api/v1/query", json={"question": question}).status_code == 200

    rows = _logged_rows(client)
    assert len(rows) == 1
    stored = rows[0].question_text
    assert stored is not None
    assert "Jane Smith" not in stored
    assert "jane@example.com" not in stored
    assert "[REDACTED:name]" in stored
    assert "[REDACTED:email]" in stored
    # The clinical part of the question is preserved, or the log is useless.
    assert "BRCA1" in stored


def test_the_query_log_stores_metadata_not_content(client):
    """Positive statement of what the row IS for: operating the service."""
    assert client.post("/api/v1/query", json={"question": "A question?"}).status_code == 200
    row = _logged_rows(client)[0]
    assert row.mode in ("full", "retrieval_only")
    assert row.refused_by in ("none", "gate", "llm")
    assert row.index_version == "testindex000001"
    assert row.total_ms >= 0


def test_feedback_comments_are_always_redacted_even_with_the_flag_off(client):
    """A comment box invites "call me on ...", so the text-logging flag does
    not govern it: comments are redacted unconditionally."""
    from sqlalchemy import select

    from service.db.models import Feedback
    from service.db.session import session_scope

    query = client.post("/api/v1/query", json={"question": "A question?"})
    request_id = query.json()["request_id"]

    posted = client.post(
        "/api/v1/feedback",
        json={
            "request_id": request_id,
            "rating": 2,
            "category": "missing_citation",
            "comment": "Please call me on +44 7700 900123, I am Jane Smith",
        },
    )
    assert posted.status_code in (200, 201), posted.text

    with session_scope() as session:
        rows = session.execute(select(Feedback)).scalars().all()
    assert len(rows) == 1
    comment = rows[0].comment or ""
    assert "7700 900123" not in comment
    assert "Jane Smith" not in comment
    assert "[REDACTED:" in comment
    # The feedback is still attributable to the question, by hash.
    assert rows[0].question_hash == question_hash("A question?")


# --------------------------------------------------------------------------
# Retention
# --------------------------------------------------------------------------
def test_retention_deletes_rows_past_the_window_and_keeps_newer_ones(client):
    from sqlalchemy import select

    from service.db.models import QueryLog
    from service.db.session import session_scope
    from service.repositories.logs import purge_old_rows

    now = datetime.now(timezone.utc)
    with session_scope() as session:
        for days_old, request_id in ((0, "fresh"), (29, "just-inside"), (31, "stale"), (400, "ancient")):
            session.add(
                QueryLog(
                    request_id=request_id,
                    question_hash=question_hash(request_id),
                    question_length=10,
                    mode="full",
                    refused_by="none",
                    sections_included=[],
                    citation_count=1,
                    invalid_citation_count=0,
                    disclaimers_added_count=1,
                    cache_hit=False,
                    total_ms=1.0,
                    created_at=now - timedelta(days=days_old),
                    index_version="testindex000001",
                )
            )

    assert client.settings.log_retention_days == 30, "the documented default"
    deleted = purge_old_rows()
    assert deleted == 2

    with session_scope() as session:
        remaining = set(session.execute(select(QueryLog.request_id)).scalars().all())
    assert remaining == {"fresh", "just-inside"}


def test_retention_window_is_configurable(client, monkeypatch):
    from sqlalchemy import select

    from service.db.models import QueryLog
    from service.db.session import session_scope
    from service.repositories import logs as logs_module

    now = datetime.now(timezone.utc)
    with session_scope() as session:
        for days_old, request_id in ((0, "fresh"), (3, "three-days")):
            session.add(
                QueryLog(
                    request_id=request_id,
                    question_hash=question_hash(request_id),
                    question_length=10,
                    mode="full",
                    refused_by="none",
                    sections_included=[],
                    citation_count=0,
                    invalid_citation_count=0,
                    disclaimers_added_count=0,
                    cache_hit=False,
                    total_ms=1.0,
                    created_at=now - timedelta(days=days_old),
                    index_version="testindex000001",
                )
            )

    monkeypatch.setattr(
        logs_module,
        "get_settings",
        lambda: client.settings.model_copy(update={"log_retention_days": 1}),
    )
    assert logs_module.purge_old_rows() == 1
    with session_scope() as session:
        assert set(session.execute(select(QueryLog.request_id)).scalars().all()) == {"fresh"}


def test_feedback_is_not_purged(client):
    """Feedback carries no question text and is the only human judgement the
    project has, so retention does not touch it. Stated here so the asymmetry
    is deliberate rather than an oversight."""
    from sqlalchemy import select

    from service.db.models import Feedback
    from service.db.session import session_scope
    from service.repositories.logs import purge_old_rows

    with session_scope() as session:
        session.add(
            Feedback(
                request_id="old",
                rating=5,
                category="helpful",
                comment=None,
                index_version="testindex000001",
                created_at=datetime.now(timezone.utc) - timedelta(days=900),
            )
        )
    purge_old_rows()
    with session_scope() as session:
        assert len(session.execute(select(Feedback)).scalars().all()) == 1


# --------------------------------------------------------------------------
# Secrets
# --------------------------------------------------------------------------
def test_the_runtime_endpoint_does_not_expose_secrets(client):
    """The Operations page reads this, so it is the payload most likely to
    grow a field that should not be in it."""
    from service.core.security import Principal, Role, require_admin

    client.app.dependency_overrides[require_admin] = lambda: Principal(role=Role.ADMIN)
    try:
        response = client.get("/api/v1/admin/runtime")
    finally:
        client.app.dependency_overrides.pop(require_admin, None)

    assert response.status_code == 200, response.text
    body = response.text.lower()
    for forbidden in ("api_key", "apikey", "password", "token_hashes", "secret"):
        assert forbidden not in body, f"{forbidden} appears in the runtime payload"


def test_safe_dump_hides_token_hashes_and_url_credentials():
    """`Settings` holds no LLM key - that is read from the environment by the
    existing provider - so the secrets it CAN leak are the token hashes and
    the credentials inline in the database and Redis URLs."""
    import json

    from service.core.config import Settings
    from service.core.security import hash_token

    digest = hash_token("some-admin-token")
    settings = Settings(
        _env_file=None,
        admin_token_hashes=digest,
        database_url="postgresql+psycopg://console:sup3rsecret@db:5432/clinicalrag",
        redis_url="redis://:cachepassword@cache:6379/0",
    )
    safe = json.dumps(settings.safe_dump(), default=str)

    assert digest not in safe
    assert "sup3rsecret" not in safe
    assert "cachepassword" not in safe
    assert "<1 configured>" in safe
    # Still useful to an operator: the host survives redaction.
    assert "db:5432" in safe

    # The real values remain reachable for the code that needs them - the
    # protection is on the dump, not on access.
    assert digest in settings.admin_hashes
    assert "sup3rsecret" in settings.database_url


def test_a_malformed_url_is_still_redacted():
    from service.core.config import _strip_url_credentials

    assert _strip_url_credentials("postgres://u:p@h/d") == "postgres://***@h/d"
    # No credentials: unchanged.
    assert _strip_url_credentials("redis://cache:6379/0") == "redis://cache:6379/0"
    # No scheme separator: unchanged rather than silently emptied.
    assert _strip_url_credentials("not a url") == "not a url"


def test_the_first_use_notice_text_exists_in_the_frontend():
    """The notice is a Part 4 requirement, and it has to be in the UI rather
    than only in a document nobody reads."""
    from pathlib import Path

    root = Path(__file__).resolve().parent.parent.parent
    sources = list((root / "web" / "src").rglob("*.tsx"))
    assert sources, "no frontend sources found"
    joined = "\n".join(path.read_text(encoding="utf-8") for path in sources)
    assert "Do not enter personal health information" in joined
