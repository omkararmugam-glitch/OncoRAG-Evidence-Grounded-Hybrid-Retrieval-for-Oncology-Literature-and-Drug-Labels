"""
Serve the console with the real index and a MOCKED language model.

WHY THE LLM IS MOCKED AND NOTHING ELSE IS. The load test's question is
"how does this service behave under concurrency on this machine" - which is a
question about FAISS, BM25, the cross-encoder, the bounded executor and the
GIL. A free-tier LLM answers in 2-20 seconds and rate limits at a few requests
per minute, so including it would make every measurement a measurement of
someone else's queue, and would exhaust the quota in the first ten seconds.

Everything else is real: the real 85,153-chunk index, the real models, the real
executor limits, the real database. The mock replaces exactly one call,
`provider.generate()`, with a canned answer of realistic length.

THE MOCK IS INSTALLED HERE, NOT IN `src/`. Nothing in the pipeline knows about
it: this script loads the app, waits for the lifespan to finish, and then
replaces the attribute on the already-constructed pipeline object. That keeps
invariant 1 - no pipeline code is modified, and a normal run has no mock in
it.

    python loadtest/serve_mocked.py --port 8001

The canned answer deliberately carries two tier headings, two citation
markers and the oncology closing line, so citation verification and the
disclaimer check do real work rather than short-circuiting on an empty string.
"""

from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

CANNED_ANSWER = """## What the Clinical Reference States

The retrieved documentation describes the standard evaluation and the
treatment options recorded for this disease, including the sequence in which
they are usually considered and the factors that change that sequence [1].
It also records the toxicities associated with each option and the monitoring
those toxicities require [2].

## What Patient-Facing Material Says

Plain-language material describes the same options in less technical terms,
and sets out what a person can expect at each stage of evaluation [3].

This describes documented treatment approaches, not a recommendation. Cancer
treatment decisions require an oncologist's evaluation of the complete
clinical picture, which this system does not have access to.
"""


class MockProvider:
    """Stands in for the configured provider. Fast, deterministic, offline.

    `generate` sleeps for a configurable duration so the load test can be run
    both with a free generation stage (0 ms, isolating retrieval and the
    executor) and with a realistic one (~800 ms, showing how the executor
    behaves when each task holds a worker for most of a second).
    """

    name = "mock"

    def __init__(self, real_provider, latency_ms: float) -> None:
        self._real = real_provider
        self._latency_s = latency_ms / 1000.0
        self.calls = 0

    @property
    def model(self) -> str:
        return "mock-model"

    def generate(self, system_prompt: str, user_prompt: str):
        from src.llm_provider import LLMResponse

        self.calls += 1
        if self._latency_s:
            time.sleep(self._latency_s)
        return LLMResponse(
            text=CANNED_ANSWER,
            provider=self.name,
            model=self.model,
            ok=True,
        )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8001)
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument(
        "--llm-latency-ms",
        type=float,
        default=0.0,
        help="Sleep inserted into the mocked generate() call.",
    )
    args = parser.parse_args()

    import uvicorn
    from fastapi import FastAPI

    from service.main import create_app
    from service.services.pipeline import MANAGER

    app: FastAPI = create_app()

    @app.on_event("startup")
    def install_mock() -> None:
        # Runs AFTER the lifespan handler has loaded the pipeline, so there is
        # a real provider object to replace.
        state = MANAGER.state
        pipeline = state.pipeline
        mock = MockProvider(pipeline.provider, args.llm_latency_ms)
        pipeline.provider = mock
        print(
            f"[loadtest] LLM mocked (latency {args.llm_latency_ms:.0f} ms). "
            f"index_version={state.index_version} chunks={state.chunks}",
            flush=True,
        )

    uvicorn.run(app, host=args.host, port=args.port, log_level="warning", workers=1)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
