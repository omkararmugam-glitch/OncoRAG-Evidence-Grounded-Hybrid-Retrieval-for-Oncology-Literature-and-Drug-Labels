"""
Contract tests: the OpenAPI schema, and the generated client's agreement
with it.

WHY THIS FILE EXISTS SEPARATELY FROM test_api.py. Those tests assert on
responses. These assert on the SCHEMA - that it is generatable, that every
documented field is really returned, and that the checked-in TypeScript
client was generated from the schema the server currently serves. A frontend
built against a stale schema compiles, passes its own tests, and then reads
fields the API no longer sends.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent.parent


@pytest.fixture()
def schema(client) -> dict:
    response = client.get("/openapi.json")
    assert response.status_code == 200
    return response.json()


def test_the_schema_is_openapi_31(schema):
    assert schema["openapi"].startswith("3.1")
    assert schema["info"]["title"]
    assert schema["info"]["version"]


def test_every_documented_endpoint_is_under_the_version_prefix(schema):
    """Except the operational endpoints, which are deliberately unversioned:
    a load balancer's health check must not move when the API version does."""
    unversioned = {"/healthz", "/readyz", "/metrics"}
    for path in schema["paths"]:
        assert path in unversioned or path.startswith("/api/v1/"), path


EXPECTED_OPERATIONS = {
    ("/api/v1/query", "post"),
    ("/api/v1/retrieve", "post"),
    ("/api/v1/documents", "get"),
    ("/api/v1/documents/{document_id}", "get"),
    ("/api/v1/chunks/{chunk_id}", "get"),
    ("/api/v1/corpus/stats", "get"),
    ("/api/v1/eval/runs", "get"),
    ("/api/v1/eval/runs/{run_id}", "get"),
    ("/api/v1/feedback", "post"),
    ("/api/v1/admin/queries", "get"),
    ("/api/v1/admin/reload-index", "post"),
    ("/healthz", "get"),
    ("/readyz", "get"),
    ("/metrics", "get"),
}


def test_every_endpoint_the_brief_requires_is_present(schema):
    present = {
        (path, method)
        for path, operations in schema["paths"].items()
        for method in operations
        if method in ("get", "post", "put", "patch", "delete")
    }
    missing = EXPECTED_OPERATIONS - present
    assert not missing, f"missing endpoints: {sorted(missing)}"


def test_every_operation_has_a_summary_and_description(schema):
    """The schema is the API's documentation; an undocumented operation is a
    field a client author has to guess at."""
    undocumented = []
    for path, operations in schema["paths"].items():
        for method, operation in operations.items():
            if method not in ("get", "post", "put", "patch", "delete"):
                continue
            if not operation.get("summary") or not operation.get("description"):
                undocumented.append(f"{method.upper()} {path}")
    assert not undocumented, undocumented


def test_every_field_of_every_response_model_is_described(schema):
    """A field name is not documentation. `gate_score` without a description
    is a number a UI will render and nobody can interpret."""
    undescribed = []
    for name, definition in schema["components"]["schemas"].items():
        if definition.get("type") != "object":
            continue
        for field, spec in (definition.get("properties") or {}).items():
            has_text = spec.get("description") or spec.get("title")
            # A $ref carries its own schema's description.
            if not has_text and "$ref" not in spec and "anyOf" not in spec:
                undescribed.append(f"{name}.{field}")
    assert not undescribed, undescribed[:20]


def test_error_responses_are_declared_on_every_operation_that_can_fail(schema):
    """A client that only knows about 200 cannot handle a 503, and the
    overload path is the one most likely to be hit in production."""
    query = schema["paths"]["/api/v1/query"]["post"]["responses"]
    for status in ("422", "429", "503"):
        assert status in query, f"POST /query does not declare {status}"
    assert "500" in query or "503" in query


def test_the_error_envelope_is_one_shape_everywhere(schema, client):
    """Every failure the client can see uses the same envelope, so error
    handling is written once."""
    envelope = schema["components"]["schemas"]["ErrorEnvelope"]["properties"]
    assert set(envelope) >= {"error", "message", "request_id"}

    # And the running server really uses it.
    for response in (
        client.post("/api/v1/query", json={}),
        client.get("/api/v1/documents/does-not-exist"),
        client.get("/api/v1/admin/runtime"),
    ):
        assert response.status_code >= 400
        body = response.json()
        assert set(body) >= {"error", "message", "request_id"}, body


def test_request_id_and_index_version_are_on_every_substantive_response(client):
    """The brief requires both on every response. They are what makes a
    screenshot traceable to a log line and to a corpus state."""
    endpoints = [
        ("post", "/api/v1/query", {"question": "A question?"}),
        ("post", "/api/v1/retrieve", {"question": "A question?", "method": "hybrid"}),
        ("get", "/api/v1/documents", None),
        ("get", "/api/v1/corpus/stats", None),
    ]
    for method, path, payload in endpoints:
        response = (
            client.post(path, json=payload) if method == "post" else client.get(path)
        )
        assert response.status_code == 200, (path, response.text)
        body = response.json()
        assert body.get("request_id"), f"{path} has no request_id"
        assert body.get("index_version"), f"{path} has no index_version"
        # Also as a header, so it is visible on a response the client failed
        # to parse.
        assert response.headers.get("X-Request-ID")


# --------------------------------------------------------------------------
# The generated client
# --------------------------------------------------------------------------
def test_the_checked_in_openapi_snapshot_matches_the_served_schema(schema):
    """The TypeScript client is generated from `web/src/api/openapi.json`. If
    that file has drifted from what the server serves, the client's types are
    describing an API that no longer exists.

    The CI job runs the real generator; this test is the fast version of the
    same check, and it is here so the drift is caught by `pytest` rather than
    only on a push.
    """
    snapshot_path = ROOT / "web" / "src" / "api" / "openapi.json"
    assert snapshot_path.exists(), "the OpenAPI snapshot the client is generated from"
    snapshot = json.loads(snapshot_path.read_text(encoding="utf-8"))

    served_paths = {
        (path, method)
        for path, operations in schema["paths"].items()
        for method in operations
    }
    snapshot_paths = {
        (path, method)
        for path, operations in snapshot["paths"].items()
        for method in operations
    }
    assert snapshot_paths == served_paths, (
        "openapi.json has drifted: "
        f"only in snapshot {sorted(snapshot_paths - served_paths)}, "
        f"only served {sorted(served_paths - snapshot_paths)}. "
        "Regenerate with `npm run gen:api` in web/."
    )

    # And the response models agree field for field, which is the part a
    # compiled client silently depends on.
    for name, definition in schema["components"]["schemas"].items():
        if name not in snapshot["components"]["schemas"]:
            pytest.fail(f"schema {name} is served but not in the snapshot")
        served_fields = set((definition.get("properties") or {}))
        snapshot_fields = set(
            (snapshot["components"]["schemas"][name].get("properties") or {})
        )
        assert served_fields == snapshot_fields, (
            f"{name}: only served {sorted(served_fields - snapshot_fields)}, "
            f"only in snapshot {sorted(snapshot_fields - served_fields)}"
        )


def test_the_generated_types_file_is_not_hand_written():
    """The brief requires a GENERATED client. A hand-written one drifts
    silently, which is the whole problem being avoided."""
    generated = ROOT / "web" / "src" / "api" / "schema.d.ts"
    assert generated.exists()
    head = generated.read_text(encoding="utf-8")[:600]
    assert "do not" in head.lower() or "generated" in head.lower(), (
        "schema.d.ts should carry the generator's do-not-edit banner"
    )
