"""The one door every real model call goes through: cache, rate limit, backoff, call budget, usage record.

`gated()` wraps a provider's `generate` in place, so the provider keeps its class and everything upstream is
unchanged. A cache hit costs nothing. A failure is never cached.

Environment (all optional):
  LLM_CACHE=0            turn the disk cache off
  LLM_CACHE_DIR          default data/cache/llm
  LLM_MIN_INTERVAL       seconds between real calls to one provider (default 0)
  LLM_MAX_RETRIES        retries on 429/503, exponential backoff with jitter (default 0)
  LLM_MAX_CALLS          real calls allowed in this process (default 0 = unlimited)
  LLM_PRICE_TABLE        JSON {"provider/model": [usd per 1M input, usd per 1M output]}; unlisted = 0
"""

from __future__ import annotations

import hashlib
import json
import os
import random
import re
import threading
import time
from contextlib import contextmanager
from contextvars import ContextVar
from pathlib import Path

from .config import Config

_PROVIDER_FAILED = re.compile(
    r"429|503|resource_exhausted|unavailable|rate limit|quota|server-side error|timed? ?out|could not reach|connection",
    re.IGNORECASE)
_RETRYABLE = re.compile(r"429|503|resource_exhausted|unavailable|rate limit|server-side error", re.IGNORECASE)

_records: ContextVar[list | None] = ContextVar("llm_usage_records", default=None)
_no_cache_read: ContextVar[bool] = ContextVar("llm_no_cache_read", default=False)
_lock = threading.Lock()
_last_call: dict[str, float] = {}
real_calls = 0
_sleep = time.sleep      # replaced by tests


def provider_failed(error: str | None) -> bool:
    """429, 503, timeouts and unreachable servers: the provider failed. Never a pass or a fail of the system."""
    return bool(error) and bool(_PROVIDER_FAILED.search(error))


def _env_number(name: str, default: float) -> float:
    try:
        return float(os.getenv(name) or default)
    except ValueError:
        return default


def cost_usd(provider: str, model: str, input_tokens: int | None, output_tokens: int | None) -> float:
    """0 unless a price table lists the model: free tier and local models cost nothing."""
    path = os.getenv("LLM_PRICE_TABLE")
    if not path:
        return 0.0
    price = json.loads(Path(path).read_text(encoding="utf-8")).get(f"{provider}/{model}", [0, 0])
    return ((input_tokens or 0) * price[0] + (output_tokens or 0) * price[1]) / 1_000_000


def summarise(records: list[dict]) -> dict:
    """One request's records as one line. Token counts are None when no provider reported any."""
    def total(field: str) -> int | None:
        values = [r[field] for r in records if r[field] is not None]
        return sum(values) if values else None

    hits = sum(r["cache"] == "hit" for r in records)
    cache = "none" if not records else "hit" if hits == len(records) else "miss" if not hits else "partial"
    return {"calls": len(records), "cache": cache, "cache_hits": hits,
            "retries": sum(r["retries"] for r in records),
            "provider_failed": sum(r["provider_failed"] for r in records),
            "input_tokens": total("input_tokens"), "output_tokens": total("output_tokens"),
            "estimated_cost_usd": round(sum(r["cost_usd"] for r in records), 6)}


@contextmanager
def collect(use_cache: bool = True):
    """The usage records of every call made inside this block (same thread/context)."""
    records: list[dict] = []
    token, skip = _records.set(records), _no_cache_read.set(not use_cache)
    try:
        yield records
    finally:
        _records.reset(token)
        _no_cache_read.reset(skip)


def record(provider: str, model: str, *, cache: str, ok: bool, error: str | None = None, input_tokens=None,
           output_tokens=None, retries: int = 0, seconds: float = 0.0) -> None:
    records = _records.get()
    if records is None:
        return
    hit = cache == "hit"
    records.append({"provider": provider, "model": model, "cache": cache, "ok": ok,
                    "provider_failed": not ok and provider_failed(error), "input_tokens": input_tokens,
                    "output_tokens": output_tokens, "retries": retries, "seconds": round(seconds, 3),
                    "cost_usd": 0.0 if hit else cost_usd(provider, model, input_tokens, output_tokens)})


def cache_key(provider: str, model: str, system_prompt: str, user_prompt: str, params: dict) -> str:
    prompt_hash = hashlib.sha256(f"{system_prompt}\x1f{user_prompt}".encode()).hexdigest()
    return hashlib.sha256(json.dumps([provider, model, prompt_hash, params], sort_keys=True).encode()).hexdigest()


def gated(provider, config: Config, params: dict):
    """Wrap `provider.generate` in place and return the same object."""
    inner = provider.generate

    def generate(system_prompt: str, user_prompt: str):
        global real_calls
        from .llm_provider import LLMResponse

        name, model = provider.name, provider.model
        path = None
        if os.getenv("LLM_CACHE", "1") != "0":
            directory = Path(os.getenv("LLM_CACHE_DIR") or Path(config.project_root) / "data" / "cache" / "llm")
            path = directory / f"{cache_key(name, model, system_prompt, user_prompt, params)}.json"
            if path.exists() and not _no_cache_read.get():
                response = LLMResponse(**json.loads(path.read_text(encoding="utf-8")))
                record(name, model, cache="hit", ok=True, input_tokens=response.input_tokens,
                       output_tokens=response.output_tokens)
                return response

        budget = int(_env_number("LLM_MAX_CALLS", 0))
        retries = int(_env_number("LLM_MAX_RETRIES", 0))
        started = time.perf_counter()
        attempt = 0
        while True:
            if budget and real_calls >= budget:
                return LLMResponse(text="", provider=name, model=model, ok=False,
                                   error=f"call budget of {budget} exhausted")
            with _lock:      # one caller at a time waits its turn
                wait = _last_call.get(name, float("-inf")) + _env_number("LLM_MIN_INTERVAL", 0) - time.monotonic()
                if wait > 0:
                    _sleep(wait)
                _last_call[name] = time.monotonic()
                real_calls += 1
            response = inner(system_prompt, user_prompt)
            if response.ok or attempt >= retries or not _RETRYABLE.search(response.error or ""):
                break
            _sleep(min(60.0, 4.0 * 2 ** attempt) * random.uniform(0.5, 1.5))
            attempt += 1

        record(name, model, cache="miss" if path else "off", ok=response.ok, error=response.error,
               input_tokens=response.input_tokens, output_tokens=response.output_tokens, retries=attempt,
               seconds=time.perf_counter() - started)
        if path and response.ok and response.text:
            try:
                path.parent.mkdir(parents=True, exist_ok=True)
                temporary = path.with_suffix(f".{os.getpid()}.{threading.get_ident()}.tmp")
                temporary.write_text(json.dumps(vars(response), ensure_ascii=False), encoding="utf-8")
                temporary.replace(path)
            except OSError:      # a read-only data directory costs a cache, never an answer
                pass
        return response

    provider.generate = generate
    return provider
