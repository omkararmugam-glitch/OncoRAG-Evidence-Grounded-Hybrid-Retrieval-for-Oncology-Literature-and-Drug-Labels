"""Every model call of an advanced mode goes through here: cached on disk, and capped per question."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

from src.config import CONFIG
from src.llm_provider import LLMResponse

CACHE_DIR = Path(CONFIG.project_root) / "data" / "cache" / "llm_orchestrator"
CALL_CAP = 6      # answer + one regeneration + the loop's three, with one spare


class CachedProvider:
    def __init__(self, inner, cache_dir: Path | None = None, cap: int = CALL_CAP):
        self.inner, self.cap = inner, cap
        self.dir = Path(cache_dir or CACHE_DIR)
        self.calls = self.cache_hits = 0

    def __getattr__(self, name):
        return getattr(self.inner, name)

    def generate(self, system_prompt: str, user_prompt: str) -> LLMResponse:
        if self.calls >= self.cap:
            return LLMResponse(text="", provider=self.inner.name, model=self.inner.model, ok=False,
                               error=f"call cap of {self.cap} per question reached")
        self.calls += 1
        key = hashlib.sha256("\x1f".join((self.inner.model, system_prompt, user_prompt)).encode()).hexdigest()
        path = self.dir / f"{key}.json"
        if path.exists():
            self.cache_hits += 1
            return LLMResponse(**json.loads(path.read_text(encoding="utf-8")))
        response = self.inner.generate(system_prompt, user_prompt)
        if response.ok and response.text:          # a failure is never cached: it must be retried
            self.dir.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps(vars(response), ensure_ascii=False), encoding="utf-8")
        return response
