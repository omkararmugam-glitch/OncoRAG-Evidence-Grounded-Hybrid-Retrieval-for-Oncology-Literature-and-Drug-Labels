"""The provider layer: allowlist, no silent fallback, the gateway, and default behaviour unchanged."""

from __future__ import annotations

from dataclasses import replace

import pytest

from src import llm_gateway
from src.config import CONFIG
from src.llm_provider import (
    LLMProvider,
    LLMResponse,
    NullProvider,
    OllamaProvider,
    get_llm_provider,
    provider_by_name,
)


class Fake(LLMProvider):
    name = "fake"
    model = "fake-1"

    def __init__(self, *replies):
        self.replies, self.seen = list(replies), []

    def is_available(self):
        return True

    def generate(self, system_prompt, user_prompt):
        self.seen.append((system_prompt, user_prompt))
        reply = self.replies.pop(0) if len(self.replies) > 1 else self.replies[0]
        ok = not reply.startswith("error:")
        return LLMResponse(text=reply if ok else "", provider=self.name, model=self.model, ok=ok,
                           error=None if ok else reply, input_tokens=10, output_tokens=2)


@pytest.fixture
def gate(tmp_path, monkeypatch):
    monkeypatch.setenv("LLM_CACHE", "1")
    monkeypatch.setenv("LLM_CACHE_DIR", str(tmp_path))
    for name in ("LLM_MAX_CALLS", "LLM_MAX_RETRIES", "LLM_MIN_INTERVAL", "LLM_PRICE_TABLE"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setattr(llm_gateway, "real_calls", 0)
    slept: list[float] = []
    monkeypatch.setattr(llm_gateway, "_sleep", slept.append)
    return lambda provider, **params: llm_gateway.gated(provider, CONFIG, params), slept


def test_a_rerun_costs_nothing_and_params_are_part_of_the_key(gate):
    wrap, _ = gate
    first = Fake("answer")
    with llm_gateway.collect() as records:
        assert wrap(first, temperature=0.1).generate("s", "u").text == "answer"
        assert first.generate("s", "u").text == "answer"
        wrap(Fake("other"), temperature=0.9).generate("s", "u")
    assert len(first.seen) == 1
    assert [r["cache"] for r in records] == ["miss", "hit", "miss"]
    assert records[0]["input_tokens"] == 10 and records[0]["cost_usd"] == 0.0


def test_503_is_retried_then_reported_as_provider_failed_and_never_cached(gate, monkeypatch):
    wrap, slept = gate
    monkeypatch.setenv("LLM_MAX_RETRIES", "2")
    provider = wrap(Fake("error: HTTP 503 unavailable"))
    with llm_gateway.collect() as records:
        response = provider.generate("s", "u")
    assert not response.ok and llm_gateway.provider_failed(response.error)
    assert records[0]["retries"] == 2 and records[0]["provider_failed"] and len(slept) == 2
    assert slept[1] > slept[0] * 0.6      # exponential, with jitter
    assert not provider.generate("s", "u").ok      # asked again, not served from cache


def test_a_bad_key_is_not_retried_and_is_not_a_provider_outage(gate, monkeypatch):
    wrap, slept = gate
    monkeypatch.setenv("LLM_MAX_RETRIES", "3")
    response = wrap(Fake("error: API key not valid")).generate("s", "u")
    assert not slept and not llm_gateway.provider_failed(response.error)


def test_call_budget_stops_real_calls_but_not_cache_hits(gate, monkeypatch):
    wrap, _ = gate
    monkeypatch.setenv("LLM_MAX_CALLS", "1")
    inner = Fake("answer")
    provider = wrap(inner)
    assert provider.generate("s", "1").ok
    assert "budget" in provider.generate("s", "2").error
    assert provider.generate("s", "1").ok and len(inner.seen) == 1


def test_price_table(tmp_path, monkeypatch):
    table = tmp_path / "prices.json"
    table.write_text('{"fake/fake-1": [1.0, 2.0]}', encoding="utf-8")
    monkeypatch.setenv("LLM_PRICE_TABLE", str(table))
    assert llm_gateway.cost_usd("fake", "fake-1", 1_000_000, 500_000) == 2.0
    assert llm_gateway.cost_usd("fake", "other", 1_000_000, 0) == 0.0


def test_only_allowlisted_providers_can_be_asked_for_by_name():
    with pytest.raises(ValueError):
        provider_by_name("openai")
    with pytest.raises(ValueError):
        provider_by_name("http://evil.example")


def test_an_unreachable_local_model_never_falls_back_to_another(monkeypatch):
    config = replace(CONFIG, llm_provider="ollama", ollama_base_url="http://127.0.0.1:1",
                     gemini_api_key="a-key-that-would-work")
    provider = get_llm_provider(config)
    assert isinstance(provider, NullProvider) and "ollama" in provider.reason


def test_ollama_reply_tokens_truncation_and_outage(monkeypatch):
    provider = OllamaProvider(replace(CONFIG, ollama_num_ctx=100))
    sent = {}

    def reply(path, payload, timeout):
        sent.update(payload)
        return {"message": {"content": " hi "}, "prompt_eval_count": 40, "eval_count": 3}

    monkeypatch.setattr(provider, "_call", reply)
    response = provider.generate("sys", "user")
    assert (response.text, response.input_tokens, response.output_tokens) == ("hi", 40, 3)
    assert sent["options"]["num_ctx"] == 100 and sent["messages"][0] == {"role": "system", "content": "sys"}

    monkeypatch.setattr(provider, "_call", lambda *a: {"message": {"content": "hi"}, "prompt_eval_count": 100})
    assert "truncated" in provider.generate("s", "u").error

    def down(*a):
        raise OSError("refused")

    monkeypatch.setattr(provider, "_call", down)
    assert llm_gateway.provider_failed(provider.generate("s", "u").error)


def test_the_gateway_does_not_change_what_the_model_is_sent_or_returns(gate):
    """Default behaviour: same prompts in, same response out, with the gateway or without it."""
    wrap, _ = gate
    plain, through = Fake("## Direct Answer\nx [1]"), Fake("## Direct Answer\nx [1]")
    a = plain.generate("system prompt", "user prompt")
    b = wrap(through, temperature=0.1).generate("system prompt", "user prompt")
    assert vars(a) == vars(b) and plain.seen == through.seen


def test_the_local_model_needs_an_explicit_flag(monkeypatch):
    monkeypatch.delenv("ALLOW_EXPERIMENTAL", raising=False)
    off = provider_by_name("ollama")
    assert isinstance(off, NullProvider) and "experimental" in off.reason
    monkeypatch.setenv("ALLOW_EXPERIMENTAL", "1")
    on = provider_by_name("ollama", replace(CONFIG, ollama_base_url="http://127.0.0.1:1"))
    assert isinstance(on, NullProvider) and "experimental" not in on.reason      # allowed; only unreachable here


def test_the_cli_offers_only_gemini_unless_asked(monkeypatch, capsys):
    import sys
    sys.path.insert(0, "scripts")
    import query
    monkeypatch.delenv("ALLOW_EXPERIMENTAL", raising=False)
    for argv, shown in ((["query.py", "--help"], False), (["query.py", "--allow-experimental", "--help"], True)):
        monkeypatch.setattr(sys, "argv", argv)
        with pytest.raises(SystemExit):
            query.main()
        assert ("ollama" in capsys.readouterr().out.split("--provider")[1].split("--mode")[0]) is shown
    monkeypatch.setattr(sys, "argv", ["query.py", "--provider", "ollama", "x"])
    with pytest.raises(SystemExit) as refused:
        query.main()
    assert refused.value.code == 2


def test_unverified_text_is_labelled_in_the_cli(capsys):
    import sys
    sys.path.insert(0, "scripts")
    import query
    from types import SimpleNamespace as NS
    base = dict(generated=True, answer="A claim [1].", verification={"blocking": 0}, verification_outcome="passed",
                context=NS(blocks=[NS(number=1)]))
    for changes, flagged in (({}, False), ({"verification_outcome": "skipped_no_quota"}, True),
                             ({"verification": {"blocking": 2}}, True), ({"answer": "A claim [9]."}, True)):
        assert bool(query.draft_reason(NS(**{**base, **changes}))) is flagged


def test_the_cli_prints_the_unverified_header_and_leaves_the_text_alone(capsys):
    import sys
    sys.path.insert(0, "scripts")
    import query
    from types import SimpleNamespace as NS
    answer = NS(question="q", generated=True, answer="A claim [9].", verification={"blocking": 0}, verification_outcome="passed",
                context=NS(blocks=[NS(number=1)]), was_decomposed=False, sections_included=[], citations=None, error=None,
                gate_score=None, rejected_tiers=[], tier_scores={})
    query.print_answer(answer, show_trace=False)
    out = capsys.readouterr().out
    assert "UNVERIFIED DRAFT" in out and "[9]" in out and out.index("UNVERIFIED DRAFT") < out.index("A claim [9].")
    query.print_answer(NS(**{**vars(answer), "answer": "A claim [1]."}), show_trace=False)
    assert "UNVERIFIED DRAFT" not in capsys.readouterr().out
