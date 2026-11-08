"""
Drive the six load-test runs the brief asks for and collect the numbers.

    python loadtest/run_load_test.py --duration 45

What it does, in order:

  1. starts `serve_mocked.py` on a spare port and waits for /readyz, so the
     first measured request does not include a 30-second model load;
  2. for each endpoint in (/retrieve, /query) and each user count in (1, 5,
     10), runs locust headless for `--duration` seconds;
  3. samples the server process's RSS throughout, so peak memory is measured
     rather than guessed;
  4. writes evaluation/results/load_test.json and prints the table.

WHY THE RUNS ARE SEQUENTIAL AND SEPARATE PER ENDPOINT. Running /retrieve and
/query together would produce one latency distribution for two different
amounts of work, and the p95 would belong to neither. The brief asks for a
figure per endpoint, so each run drives exactly one.

WHY RSS IS SAMPLED FROM OUTSIDE. Peak memory of a server is not a number the
server can report about itself reliably - the allocator returns pages lazily
and the peak often falls between two requests. A sampler in another process,
reading the OS's own accounting, is the honest version.
"""

from __future__ import annotations

import argparse
import json
import os
import socket
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

RESULTS = ROOT / "evaluation" / "results"
SCRATCH = ROOT / "logs" / "loadtest"


def free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def wait_for_ready(base_url: str, timeout_s: float = 600.0) -> float:
    """Block until /readyz says the index is loaded AND models are warm."""
    started = time.perf_counter()
    deadline = started + timeout_s
    last_error = ""
    while time.perf_counter() < deadline:
        try:
            with urllib.request.urlopen(f"{base_url}/readyz", timeout=5) as response:
                if response.status == 200:
                    return time.perf_counter() - started
                last_error = f"status {response.status}"
        except (urllib.error.URLError, OSError, TimeoutError) as exc:
            last_error = str(exc)
        time.sleep(2.0)
    raise RuntimeError(f"server never became ready: {last_error}")


class MemorySampler(threading.Thread):
    """Samples the server process tree's RSS every 250 ms."""

    def __init__(self, pid: int) -> None:
        super().__init__(daemon=True)
        self.pid = pid
        self.samples: list[float] = []
        # NOT `self._stop`. `threading.Thread` has its own private `_stop()`
        # METHOD, which `join()` calls internally; assigning an Event to that
        # name shadows it, and the failure surfaces as
        # "TypeError: 'Event' object is not callable" from inside join() -
        # nowhere near the line that caused it.
        self._stop_event = threading.Event()

    def run(self) -> None:
        import psutil

        try:
            process = psutil.Process(self.pid)
        except psutil.Error:
            return
        while not self._stop_event.is_set():
            try:
                total = process.memory_info().rss
                for child in process.children(recursive=True):
                    try:
                        total += child.memory_info().rss
                    except psutil.Error:
                        continue
                self.samples.append(total / (1024 * 1024))
            except psutil.Error:
                break
            self._stop_event.wait(0.25)

    def stop(self) -> dict[str, float]:
        self._stop_event.set()
        self.join(timeout=3)
        if not self.samples:
            return {}
        return {
            "samples": len(self.samples),
            "mean_rss_mb": round(sum(self.samples) / len(self.samples), 1),
            "peak_rss_mb": round(max(self.samples), 1),
        }


def run_locust(base_url: str, user_class: str, users: int, duration_s: int, tag: str) -> dict:
    """One headless locust run. Returns the parsed stats row."""
    SCRATCH.mkdir(parents=True, exist_ok=True)
    prefix = SCRATCH / tag
    command = [
        sys.executable,
        "-m",
        "locust",
        "-f",
        str(ROOT / "loadtest" / "locustfile.py"),
        "--host",
        base_url,
        "--headless",
        "-u",
        str(users),
        "-r",
        str(max(users, 1)),
        "-t",
        f"{duration_s}s",
        "--csv",
        str(prefix),
        "--only-summary",
        user_class,
    ]
    completed = subprocess.run(
        command, capture_output=True, text=True, cwd=str(ROOT), timeout=duration_s + 180
    )
    stats_path = Path(f"{prefix}_stats.csv")
    if not stats_path.exists():
        raise RuntimeError(
            f"locust produced no stats for {tag}:\n{completed.stdout[-2000:]}\n"
            f"{completed.stderr[-2000:]}"
        )

    import csv

    with stats_path.open(encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))

    aggregated = next((row for row in rows if row["Name"] == "Aggregated"), None)
    endpoint = next((row for row in rows if row["Name"].startswith("/api/")), None)
    row = endpoint or aggregated
    if row is None:
        raise RuntimeError(f"no usable row in {stats_path}")

    requests = int(float(row["Request Count"]))
    failures = int(float(row["Failure Count"]))

    # Locust counts a 503 as a failure. The service returns 503 deliberately
    # when the bounded executor is full, so the two are separated here: a shed
    # request is the design working, an error is not.
    shed = 0
    failures_path = Path(f"{prefix}_failures.csv")
    if failures_path.exists():
        with failures_path.open(encoding="utf-8") as handle:
            for failure in csv.DictReader(handle):
                occurrences = int(float(failure.get("Occurrences", 0) or 0))
                if "503" in (failure.get("Error") or ""):
                    shed += occurrences

    measured_window_s = requests / float(row["Requests/s"] or 1)
    short = measured_window_s < 0.6 * duration_s

    return {
        "endpoint": row["Name"],
        "measured_window_seconds": round(measured_window_s, 1),
        # True when locust's own window was far shorter than the one asked
        # for, which means `n` is too small to read a percentile off. Reported
        # rather than hidden: a p95 computed from 4 samples is not a p95.
        "window_short": short,
        "users": users,
        "requests": requests,
        "failures": failures,
        "shed_503": shed,
        "real_errors": max(failures - shed, 0),
        "error_rate_percent": round(100.0 * max(failures - shed, 0) / max(requests, 1), 2),
        "shed_rate_percent": round(100.0 * shed / max(requests, 1), 2),
        "rps": round(float(row["Requests/s"]), 2),
        "p50_ms": round(float(row["50%"]), 1),
        "p95_ms": round(float(row["95%"]), 1),
        "p99_ms": round(float(row["99%"]), 1),
        "mean_ms": round(float(row["Average Response Time"]), 1),
        "max_ms": round(float(row["Max Response Time"]), 1),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--duration", type=int, default=45)
    parser.add_argument("--users", type=int, nargs="*", default=[1, 5, 10])
    parser.add_argument("--llm-latency-ms", type=float, default=0.0)
    parser.add_argument(
        "--profiles",
        nargs="*",
        default=["retrieve", "query"],
        choices=["retrieve", "query"],
        help="Which endpoint profiles to drive. Useful for re-running one "
        "cell without repeating a 36-second model load for the others.",
    )
    parser.add_argument(
        "--queue-max",
        type=int,
        default=None,
        help="Override CONSOLE_QUEUE_MAX. Capacity is max_concurrency + "
        "queue_max; this is the knob that decides whether excess load is "
        "SHED with a 503 or ADMITTED into a queue whose service time "
        "inflates under contention.",
    )
    parser.add_argument(
        "--max-concurrency",
        type=int,
        default=None,
        help="Override CONSOLE_MAX_CONCURRENCY for the server under test, so "
        "the measurement can be taken at the concurrency the deployment "
        "actually documents rather than at the library default.",
    )
    args = parser.parse_args()

    port = free_port()
    base_url = f"http://127.0.0.1:{port}"
    SCRATCH.mkdir(parents=True, exist_ok=True)
    server_log = SCRATCH / "server.log"

    environment = dict(os.environ)
    environment["CONSOLE_CACHE_ENABLED"] = "false"
    environment["CONSOLE_RATE_LIMIT_ENABLED"] = "false"
    environment["CONSOLE_RETENTION_JOB_ENABLED"] = "false"
    environment["CONSOLE_DATABASE_URL"] = (
        f"sqlite+pysqlite:///{(SCRATCH / 'loadtest.db').as_posix()}"
    )
    if args.max_concurrency is not None:
        environment["CONSOLE_MAX_CONCURRENCY"] = str(args.max_concurrency)
        # queue_max must be at least max_concurrency or Settings refuses to
        # start. The default here is four times the worker count, which is
        # what the shipped compose file used before this harness measured it;
        # pass --queue-max to compare.
        environment["CONSOLE_QUEUE_MAX"] = str(max(args.max_concurrency * 4, 8))
    if args.queue_max is not None:
        environment["CONSOLE_QUEUE_MAX"] = str(args.queue_max)

    print(f"starting mocked server on {base_url} (log: {server_log})", flush=True)
    with server_log.open("w", encoding="utf-8") as log_handle:
        server = subprocess.Popen(
            [
                sys.executable,
                str(ROOT / "loadtest" / "serve_mocked.py"),
                "--port",
                str(port),
                "--llm-latency-ms",
                str(args.llm_latency_ms),
            ],
            cwd=str(ROOT),
            stdout=log_handle,
            stderr=subprocess.STDOUT,
            env=environment,
        )

        try:
            warmup_s = wait_for_ready(base_url)
            print(f"ready after {warmup_s:.1f}s", flush=True)

            runs: list[dict] = []
            selected = [
                (label, user_class)
                for label, user_class in (
                    ("retrieve", "RetrieveUser"),
                    ("query", "QueryUser"),
                )
                if label in args.profiles
            ]
            for label, user_class in selected:
                for users in args.users:
                    tag = f"{label}_{users}u"
                    print(f"  {tag}: {users} user(s), {args.duration}s", flush=True)
                    sampler = MemorySampler(server.pid)
                    sampler.start()
                    row = run_locust(base_url, user_class, users, args.duration, tag)
                    row["memory"] = sampler.stop()
                    row["profile"] = label
                    runs.append(row)
                    print(
                        f"    n={row['requests']} p50={row['p50_ms']}ms "
                        f"p95={row['p95_ms']}ms p99={row['p99_ms']}ms "
                        f"errors={row['error_rate_percent']}% "
                        f"shed={row['shed_rate_percent']}% "
                        f"peak_rss={row['memory'].get('peak_rss_mb')}MB",
                        flush=True,
                    )
        finally:
            server.terminate()
            try:
                server.wait(timeout=30)
            except subprocess.TimeoutExpired:
                server.kill()

    from service.core.config import Settings

    settings = Settings(_env_file=None)
    measured_concurrency = int(environment.get("CONSOLE_MAX_CONCURRENCY", settings.max_concurrency))
    measured_queue = int(environment.get("CONSOLE_QUEUE_MAX", settings.queue_max))
    payload = {
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "duration_seconds_per_run": args.duration,
        "llm": f"MOCKED (canned answer, {args.llm_latency_ms:.0f} ms sleep)",
        "warmup_seconds": round(warmup_s, 1),
        "executor": {
            "max_concurrency": measured_concurrency,
            "queue_max": measured_queue,
            "queue_timeout_seconds": settings.queue_timeout_seconds,
            "capacity": measured_concurrency + measured_queue,
        },
        "profiles": args.profiles,
        "runs": runs,
    }
    RESULTS.mkdir(parents=True, exist_ok=True)
    (RESULTS / "load_test.json").write_text(json.dumps(payload, indent=2), encoding="utf-8")

    print()
    print(
        f"{'endpoint':22s} {'users':>5s} {'n':>6s} {'p50':>8s} {'p95':>8s} "
        f"{'p99':>8s} {'err%':>6s} {'shed%':>6s} {'peakMB':>8s}"
    )
    for row in runs:
        print(
            f"{row['endpoint']:22s} {row['users']:5d} {row['requests']:6d} "
            f"{row['p50_ms']:8.1f} {row['p95_ms']:8.1f} {row['p99_ms']:8.1f} "
            f"{row['error_rate_percent']:6.2f} {row['shed_rate_percent']:6.2f} "
            f"{row['memory'].get('peak_rss_mb', 0):8.1f}"
        )
    print()
    print(f"wrote {RESULTS / 'load_test.json'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
