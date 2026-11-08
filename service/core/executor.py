"""
The bounded executor that CPU-bound pipeline work runs in.

See docs/adr/0006-concurrency-model.md. The job of this module is to make one
behaviour impossible: unbounded queueing. Under load, an unbounded pool makes
every request slower until they all time out, which is the worst available
outcome - the client waits 40 seconds and then gets nothing, and the operator
sees latency rise with no obvious cause.

So the pool has a worker count AND a queue bound, and over budget it rejects
immediately with 503 + Retry-After. A dashboard that says "busy, try again" is
more useful than one that hangs.

WHY THREADS. The expensive stages release the GIL - FAISS is C++, and PyTorch
forward passes release it around the compute - so threads genuinely overlap.
Processes would not be able to share the ~2.4 GB of loaded models, which is
the entire reason one process serves many requests.

The thread-safety assumption is measured by `scripts/concurrency_probe.py`,
not assumed: it runs the same queries serially and then concurrently and
asserts bit-identical scores.
"""

from __future__ import annotations

import threading
import time
from collections.abc import Callable
from concurrent.futures import Future, ThreadPoolExecutor
from dataclasses import dataclass, field
from typing import Any, TypeVar

from .config import Settings
from .errors import OverloadedError
from .logging import get_logger, get_request_id, set_request_context

logger = get_logger(__name__)

T = TypeVar("T")


@dataclass
class ExecutorStats:
    """Live counters, exported as metrics and shown on the Operations page."""

    submitted: int = 0
    completed: int = 0
    rejected_queue_full: int = 0
    rejected_timeout: int = 0
    failed: int = 0
    in_flight: int = 0
    queued: int = 0
    max_observed_queue: int = 0
    total_wait_seconds: float = 0.0
    total_run_seconds: float = 0.0
    _lock: threading.Lock = field(default_factory=threading.Lock, repr=False)

    def snapshot(self) -> dict[str, float | int]:
        with self._lock:
            completed = max(self.completed, 1)
            return {
                "submitted": self.submitted,
                "completed": self.completed,
                "rejected_queue_full": self.rejected_queue_full,
                "rejected_timeout": self.rejected_timeout,
                "failed": self.failed,
                "in_flight": self.in_flight,
                "queued": self.queued,
                "max_observed_queue": self.max_observed_queue,
                "mean_wait_ms": round(1000 * self.total_wait_seconds / completed, 2),
                "mean_run_ms": round(1000 * self.total_run_seconds / completed, 2),
            }


class BoundedExecutor:
    """A thread pool with an admission limit.

    The admission control is a semaphore rather than the pool's own queue,
    because `ThreadPoolExecutor` has an UNBOUNDED queue and no way to cap it.
    Submitting to it always succeeds, so a limit has to be enforced before
    submission - otherwise "bounded" is a comment rather than a property.
    """

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.max_workers = settings.max_concurrency
        # Admission = workers + queue slots. A request is admitted when it can
        # either start now or hold a queue slot.
        self.capacity = settings.max_concurrency + settings.queue_max
        self._semaphore = threading.BoundedSemaphore(self.capacity)
        self._pool = ThreadPoolExecutor(
            max_workers=self.max_workers,
            thread_name_prefix="pipeline",
        )
        self.stats = ExecutorStats()
        self._state_lock = threading.Lock()

    # ------------------------------------------------------------------ run
    def submit(self, function: Callable[..., T], *args: Any, **kwargs: Any) -> Future[T]:
        """Admit and schedule, or raise OverloadedError.

        Two distinct rejections, counted separately because they mean
        different things to an operator:

          queue_full - every worker busy and every queue slot held. The
                       instance is at capacity; add capacity or shed load.
          timeout    - a slot existed but did not free within
                       queue_timeout_seconds. Work is taking longer than
                       expected; look at latency, not capacity.
        """
        waited_from = time.monotonic()
        timeout = self.settings.queue_timeout_seconds

        if not self._semaphore.acquire(blocking=True, timeout=timeout):
            waited = time.monotonic() - waited_from
            with self.stats._lock:
                # A full-capacity wait that expires is reported as a timeout;
                # an immediate refusal would require non-blocking acquire and
                # would make a 50 ms burst look like saturation.
                if waited >= timeout * 0.95:
                    self.stats.rejected_timeout += 1
                else:
                    self.stats.rejected_queue_full += 1
            logger.warning(
                "executor_rejected",
                extra={
                    "waited_ms": round(waited * 1000, 1),
                    "capacity": self.capacity,
                    "max_workers": self.max_workers,
                },
            )
            raise OverloadedError(
                retry_after_seconds=max(int(timeout), 1),
                log_detail=f"waited {waited:.2f}s for a slot",
            )

        with self.stats._lock:
            self.stats.submitted += 1
            self.stats.queued += 1
            self.stats.max_observed_queue = max(self.stats.max_observed_queue, self.stats.queued)

        request_id = get_request_id()

        def runner() -> T:
            # The worker thread has its own ContextVar scope, so the request id
            # is re-established inside it. Without this, every log line emitted
            # from the pipeline during a request is tagged "-" and cannot be
            # correlated with the request that caused it.
            set_request_context(request_id, route="executor")
            wait_seconds = time.monotonic() - waited_from
            with self.stats._lock:
                self.stats.queued -= 1
                self.stats.in_flight += 1
                self.stats.total_wait_seconds += wait_seconds
            started = time.monotonic()
            try:
                return function(*args, **kwargs)
            except Exception:
                with self.stats._lock:
                    self.stats.failed += 1
                raise
            finally:
                with self.stats._lock:
                    self.stats.in_flight -= 1
                    self.stats.completed += 1
                    self.stats.total_run_seconds += time.monotonic() - started
                self._semaphore.release()

        return self._pool.submit(runner)

    def run(self, function: Callable[..., T], *args: Any, **kwargs: Any) -> T:
        """Submit and wait. The normal entry point from a handler."""
        future = self.submit(function, *args, **kwargs)
        return future.result(timeout=self.settings.request_timeout_seconds)

    # ------------------------------------------------------------- lifecycle
    def shutdown(self, wait: bool = True) -> None:
        self._pool.shutdown(wait=wait, cancel_futures=not wait)

    @property
    def saturated(self) -> bool:
        snapshot = self.stats.snapshot()
        return int(snapshot["in_flight"]) >= self.max_workers
