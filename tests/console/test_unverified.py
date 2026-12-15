"""`verified` / `unverified_reason` on the response, and the local model behind its flag."""

from __future__ import annotations

import copy

import pytest

from service.schemas.query import QueryResponse

QUESTION = {"question": "What are the symptoms of breast cancer?", "bypass_cache": True}


def test_every_response_says_whether_its_text_may_be_read_as_verified(client):
    body = client.post("/api/v1/query", json=QUESTION).json()
    # The fake pipeline runs no verifier, so its text is honestly unverified.
    assert body["verified"] is False and body["unverified_reason"] == "verification was off for this answer"
    shown = body["context_blocks"][0]["number"] if body["context_blocks"] else 1
    cases = [
        ({"verification": {"outcome": "passed", "blocking": 0}}, f"A claim [{shown}].", True),
        ({"verification": {"outcome": "skipped_no_quota"}}, f"A claim [{shown}].", False),
        ({"verification": {"outcome": "failed_not_withheld"}}, f"A claim [{shown}].", False),
        ({"verification": {"outcome": "corrected", "blocking": 2}}, f"A claim [{shown}].", False),
        ({"verification": {"outcome": "passed", "blocking": 0}}, "A claim [987].", False),
        ({"verification": {"outcome": "withheld"}}, "This answer could not be verified.", True),
        ({"verification": None}, f"A claim [{shown}].", False),
    ]
    for changes, text, expected in cases:
        made = QueryResponse.model_validate({**copy.deepcopy(body), "mode": "full", "answer_markdown": text,
                                             "verified": True, "unverified_reason": None, **changes})
        assert made.verified is expected, (changes, text)
        assert (made.unverified_reason is None) is expected
        assert made.answer_markdown == text            # never edited


def test_the_local_model_is_refused_unless_the_server_allows_it(client, monkeypatch):
    monkeypatch.delenv("ALLOW_EXPERIMENTAL", raising=False)
    assert client.get("/readyz").json()["experimental_providers"] == []
    refused = client.post("/api/v1/query", json={**QUESTION, "provider": "ollama"})
    assert refused.status_code == 403 and "experimental" in refused.text
    monkeypatch.setenv("ALLOW_EXPERIMENTAL", "1")
    assert client.get("/readyz").json()["experimental_providers"] == ["ollama"]
    from service.services.pipeline import MANAGER

    class Reached(Exception):
        pass

    def reach(name, config=None):
        raise Reached(name)

    monkeypatch.setattr(type(MANAGER.state.pipeline), "config", None, raising=False)    # the fake pipeline has none
    monkeypatch.setattr("service.api.v1.query.provider_by_name", reach)
    # Past the guard, at provider selection (the sentinel surfaces as the handler's 500): not a 403.
    assert client.post("/api/v1/query", json={**QUESTION, "provider": "ollama"}).status_code == 500
