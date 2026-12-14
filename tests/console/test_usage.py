"""Per-request usage: in the response, in /usage and in Prometheus."""

from __future__ import annotations

from src import llm_gateway


def test_summary_of_no_calls_and_mixed_calls():
    assert llm_gateway.summarise([])["cache"] == "none"
    base = dict(retries=1, provider_failed=False, cost_usd=0.5, input_tokens=10, output_tokens=None)
    out = llm_gateway.summarise([{**base, "cache": "hit"}, {**base, "cache": "miss"}])
    assert (out["cache"], out["calls"], out["input_tokens"], out["output_tokens"]) == ("partial", 2, 20, None)


def test_a_query_reports_usage_and_usage_totals_it(client):
    body = client.post("/api/v1/query", json={"question": "What are the symptoms of breast cancer?",
                                              "bypass_cache": True}).json()
    assert body["usage"]["calls"] >= 0 and body["usage"]["estimated_cost_usd"] == 0.0
    usage = client.get("/api/v1/usage").json()
    assert usage["total"]["requests"] >= 1
    assert {g["name"] for g in usage["by_mode"]} >= {"classic"}
    assert "question" not in str(usage)
    assert client.get("/api/v1/usage", params={"window_hours": 0}).status_code == 422
    assert "console_llm_cache_total" in client.get("/metrics").text
