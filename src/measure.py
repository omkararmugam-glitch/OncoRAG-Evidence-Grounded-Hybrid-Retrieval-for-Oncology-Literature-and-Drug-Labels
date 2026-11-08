"""
Timing and memory measurement for the scale-up reports.

Every number in evaluation/results/SCALE_REPORT.md that is not a count comes
from here, so that "index build time per stage" and "peak memory at query
time" mean the same thing in every script that reports them.

TWO MEMORY NUMBERS, BECAUSE THEY ANSWER DIFFERENT QUESTIONS
-----------------------------------------------------------
`rss_mb` is the operating system's view: the whole process, including the
PyTorch runtime, the loaded transformer weights and FAISS's own allocations.
It is the number that decides whether the build fits on a machine.

`python_peak_mb` is tracemalloc's view: Python-level allocations only. It
misses everything allocated inside native libraries, which for this pipeline
is most of it. It is the number that says whether OUR code is holding the
corpus in memory several times over.

Reporting only the first hides a Python-side leak behind torch's baseline;
reporting only the second understates the requirement by an order of
magnitude. Both are reported, labelled.
"""

from __future__ import annotations

import gc
import time
import tracemalloc
from contextlib import contextmanager
from dataclasses import dataclass, field
from typing import Any

try:  # psutil is optional; without it only the Python-side number is available
    import psutil

    _PROCESS = psutil.Process()
except Exception:  # pragma: no cover - environment dependent
    psutil = None
    _PROCESS = None


def rss_mb() -> float:
    """Resident set size of this process in MiB, or 0.0 without psutil."""
    if _PROCESS is None:
        return 0.0
    try:
        return _PROCESS.memory_info().rss / (1024 * 1024)
    except Exception:  # pragma: no cover
        return 0.0


@dataclass
class Stage:
    """One measured stage of a pipeline."""

    name: str
    seconds: float
    rss_before_mb: float
    rss_after_mb: float
    rss_peak_mb: float
    python_peak_mb: float
    detail: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "stage": self.name,
            "seconds": round(self.seconds, 3),
            "rss_before_mb": round(self.rss_before_mb, 1),
            "rss_after_mb": round(self.rss_after_mb, 1),
            "rss_peak_mb": round(self.rss_peak_mb, 1),
            "python_peak_mb": round(self.python_peak_mb, 1),
            **({"detail": self.detail} if self.detail else {}),
        }


class StageTimer:
    """Collects Stage records for a run.

    Used as:
        timer = StageTimer()
        with timer("chunking") as stage:
            chunks = chunk_documents(documents)
            stage.detail["chunks"] = len(chunks)
    """

    def __init__(self) -> None:
        self.stages: list[Stage] = []
        self._tracing = False

    @contextmanager
    def __call__(self, name: str):
        gc.collect()
        before = rss_mb()
        started_tracing = not tracemalloc.is_tracing()
        if started_tracing:
            tracemalloc.start()
        else:
            # A nested stage must not report the outer stage's peak.
            tracemalloc.reset_peak()
        start = time.perf_counter()
        detail: dict[str, Any] = {}
        holder = Stage(
            name=name, seconds=0.0, rss_before_mb=before, rss_after_mb=before,
            rss_peak_mb=before, python_peak_mb=0.0, detail=detail,
        )
        try:
            yield holder
        finally:
            holder.seconds = time.perf_counter() - start
            _current, peak = tracemalloc.get_traced_memory()
            if started_tracing:
                tracemalloc.stop()
            after = rss_mb()
            holder.rss_after_mb = after
            # RSS is sampled at the boundaries, so the peak reported here is a
            # lower bound: an allocation made and freed inside the stage is
            # invisible to it. Said plainly in the report rather than implied
            # to be a true maximum.
            holder.rss_peak_mb = max(before, after)
            holder.python_peak_mb = peak / (1024 * 1024)
            self.stages.append(holder)

    def total_seconds(self) -> float:
        return sum(s.seconds for s in self.stages)

    def to_list(self) -> list[dict[str, Any]]:
        return [s.to_dict() for s in self.stages]

    def table(self, width: int = 24) -> str:
        """Fixed-width table for a script banner."""
        lines = [
            f"  {'STAGE':<{width}} {'SECONDS':>9} {'RSS AFTER':>11} {'PY PEAK':>9}",
            f"  {'-' * width} {'-' * 9} {'-' * 11} {'-' * 9}",
        ]
        for stage in self.stages:
            lines.append(
                f"  {stage.name[:width]:<{width}} {stage.seconds:>9.2f} "
                f"{stage.rss_after_mb:>10.0f}M {stage.python_peak_mb:>8.0f}M"
            )
        lines.append(
            f"  {'TOTAL':<{width}} {self.total_seconds():>9.2f} "
            f"{rss_mb():>10.0f}M {'':>9}"
        )
        return "\n".join(lines)


def percentile(values: list[float], fraction: float) -> float:
    """Linear-interpolated percentile. `fraction` is 0..1.

    Written out rather than imported so a latency table does not depend on
    numpy being present in whatever script reports it, and so the definition
    used is visible: p95 of 100 samples here is interpolated between the 95th
    and 96th sorted values, not "the 95th value".
    """
    if not values:
        return 0.0
    ordered = sorted(values)
    if len(ordered) == 1:
        return ordered[0]
    position = fraction * (len(ordered) - 1)
    low = int(position)
    high = min(low + 1, len(ordered) - 1)
    weight = position - low
    return ordered[low] * (1 - weight) + ordered[high] * weight


def summarise_latencies(values: list[float]) -> dict[str, float]:
    """mean / p50 / p95 / p99 / max in milliseconds, from seconds in."""
    if not values:
        return {"n": 0, "mean_ms": 0.0, "p50_ms": 0.0, "p95_ms": 0.0,
                "p99_ms": 0.0, "max_ms": 0.0}
    return {
        "n": len(values),
        "mean_ms": round(1000 * sum(values) / len(values), 1),
        "p50_ms": round(1000 * percentile(values, 0.50), 1),
        "p95_ms": round(1000 * percentile(values, 0.95), 1),
        "p99_ms": round(1000 * percentile(values, 0.99), 1),
        "max_ms": round(1000 * max(values), 1),
    }
