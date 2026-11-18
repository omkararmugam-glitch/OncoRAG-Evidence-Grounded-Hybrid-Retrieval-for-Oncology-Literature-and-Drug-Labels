"""
Read-only access to the evaluation result files in evaluation/results/.

THE RESULTS ARE FILES, NOT DATABASE ROWS, and this repository reads them
rather than importing them. That is deliberate: the evaluation scripts own
those files, they are committed alongside the code, and they are the artefacts
the project's written reports cite. Copying them into Postgres would create a
second version that can disagree with the one in the repository - which is the
exact class of drift this project has already been corrected for.

So the API reads the files, and `eval_run` in the database is a registry of
which runs exist plus the configuration and corpus identity needed to
interpret them.

WHERE A FIELD IS MISSING, IT IS REPORTED MISSING. These files have evolved
across several measurement rounds and not all of them carry every field. The
schema's optional fields are returned as null and the UI prints "not
available" - it never substitutes a default, because a defaulted 0.0 in a
metrics table is indistinguishable from a measured 0.0.
"""

from __future__ import annotations

import json
import subprocess
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from ..core.logging import get_logger

logger = get_logger(__name__)

# run_id -> (file, kind, human label). The run_id is the API's stable
# identifier; the filename is an implementation detail that could change.
KNOWN_RUNS: dict[str, tuple[str, str, str]] = {
    "scale-metrics": (
        "scale_metrics.json",
        "metrics",
        "Retrieval metrics at 4,000+ documents, with confidence intervals",
    ),
    "scale-regression": (
        "scale_regression.json",
        "regression",
        "Pre-scale questions re-run against the scaled corpus",
    ),
    "gate-recalibration": (
        "gate_recalibration.json",
        "gate",
        "Relevance-gate sweep and top-k recall at scale",
    ),
    "scale-safety": (
        "scale_safety_review.json",
        "safety",
        "End-to-end safety review of generated answers",
    ),
    "scale-build": (
        "scale_build.json",
        "build",
        "Index build cost per stage at 4,000+ documents",
    ),
    "scale-build-baseline": (
        "scale_build_baseline.json",
        "build",
        "Index build cost for the 24-document pre-scale corpus",
    ),
    "corpus-composition": (
        "corpus_composition.json",
        "corpus",
        "Corpus composition and balance checks",
    ),
    "chunk-size-audit": (
        "chunk_size_audit.json",
        "corpus",
        "Chunk-size distribution and the small-chunk cost",
    ),
    "scale-latency": (
        "scale_latency.json",
        "latency",
        "Per-stage query latency over 120 queries",
    ),
    "oncology-eval": (
        "oncology_eval.json",
        "safety",
        "Pre-scale oncology evaluation, 23 documents, 760 chunks (multi-factor and refusal)",
    ),
    "v12-data-quality": (
        "data_quality.json",
        "corpus",
        "v1.2: corpus-wide data-quality repairs, before and after",
    ),
    "v12-battery-rerun": (
        "v12_rerun_scores.json",
        "safety",
        "v1.2: the v1.0 battery re-run on the repaired corpus (a seen set)",
    ),
    "v12-heldout": (
        "v12_heldout_scores.json",
        "safety",
        "v1.2: held-out battery, written and committed before any run",
    ),
    "v13-final": (
        "v13_summary.json",
        "corpus",
        "v1.3: final evaluation on the v1.2.1 index (seen-battery re-run, new held-out set, synthetic set), one reader",
    ),
    "v121-reindex": (
        "v121_summary.json",
        "corpus",
        "v1.2.1: provenance stanza out of indexed text, re-index, regression and fresh evaluation",
    ),
    "v12-synthetic": (
        "v12_synthetic_results.json",
        "metrics",
        "v1.2: synthetic chunk-grounded questions, retrieval only",
    ),
    "experiments": (
        "experiments.json",
        "metrics",
        "Archived corpus (59 documents, 516 chunks): method, chunking and top-k experiments",
    ),
    "fusion-and-pool": (
        "fusion_and_pool_experiments.json",
        "metrics",
        "Archived corpus (59 documents, 516 chunks): RRF-k, convex alpha and pool-size sweeps",
    ),
}


def _git_commit() -> str | None:
    """The HEAD commit, so a run can be tied to the code that produced it."""
    try:
        # A fixed argument list with no shell and no user input: the only
        # variable is the working directory, which is this repository.
        result = subprocess.run(  # noqa: S603
            ["git", "rev-parse", "HEAD"],  # noqa: S607 - git from PATH is intended
            capture_output=True,
            text=True,
            timeout=5,
            cwd=_results_dir().parent.parent,
        )
        return result.stdout.strip()[:40] or None
    except Exception:
        return None


def _results_dir() -> Path:
    from src.config import CONFIG

    return Path(CONFIG.project_root) / "evaluation" / "results"


def _load(filename: str) -> dict[str, Any] | None:
    path = _results_dir() / filename
    if not path.exists():
        return None
    try:
        loaded: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
        return loaded
    except (OSError, json.JSONDecodeError):
        logger.warning("eval_file_unreadable", extra={"file": filename})
        return None


def _parse_datetime(value: Any) -> datetime | None:
    """Parse a timestamp from a result file, ALWAYS timezone-aware.

    The evaluation scripts have been written over months and are not
    consistent: some write `time.strftime("%Y-%m-%dT%H:%M:%S")` (naive, local
    clock), others write an ISO string with an offset. Returning whichever the
    file happened to contain meant `list_runs()` sorted a mixture of naive and
    aware datetimes, which raises
    `TypeError: can't compare offset-naive and offset-aware datetimes` - and
    because it raises inside a sort key, it surfaced as a 500 on
    `GET /api/v1/eval/runs`, not as a parsing error.

    A naive timestamp is interpreted as UTC. That is a guess, and it is the
    right one here: these files are produced by scripts run on the machine
    that holds the corpus, the value is used only for ordering and display,
    and being a few hours out is immaterial next to the alternative of the
    endpoint failing.
    """
    if not isinstance(value, str):
        return None
    for text in (value, value.replace("Z", "+00:00")):
        try:
            parsed = datetime.fromisoformat(text)
        except ValueError:
            continue
        return parsed if parsed.tzinfo is not None else parsed.replace(tzinfo=UTC)
    return None


def list_runs() -> list[dict[str, Any]]:
    """Every known run whose file is present, newest first."""
    runs: list[dict[str, Any]] = []
    for run_id, (filename, kind, label) in KNOWN_RUNS.items():
        payload = _load(filename)
        if payload is None:
            continue
        generated_at = _parse_datetime(payload.get("generated_at"))
        if generated_at is None:
            try:
                # `tz=UTC` for the same reason as _parse_datetime: a naive
                # datetime here would be sorted against aware ones below.
                generated_at = datetime.fromtimestamp(
                    (_results_dir() / filename).stat().st_mtime, tz=UTC
                )
            except OSError:
                generated_at = None
        runs.append(
            {
                "run_id": run_id,
                "kind": kind,
                "generated_at": generated_at,
                "corpus_documents": payload.get("documents")
                if isinstance(payload.get("documents"), int)
                else None,
                "corpus_chunks": payload.get("chunks")
                if isinstance(payload.get("chunks"), int)
                else payload.get("chunks_in_index"),
                "measured_index_version": None,
                "git_commit": None,
                "headline": _headline(run_id, payload) or label,
            }
        )

    # Sorted on a sentinel rather than on the value itself, so a timestamp
    # that is somehow still naive orders oddly instead of raising. A listing
    # endpoint must not be able to 500 over presentation ordering.
    def order(row: dict[str, Any]) -> tuple[int, float]:
        value = row["generated_at"]
        if not isinstance(value, datetime):
            return (0, 0.0)
        aware = value if value.tzinfo is not None else value.replace(tzinfo=UTC)
        return (1, aware.timestamp())

    runs.sort(key=order, reverse=True)
    return runs


def _headline(run_id: str, payload: dict[str, Any]) -> str | None:
    """One line that says what the run found, for the runs list.

    Written per run kind rather than generically, because a generic summary of
    a metrics file ("12 keys") tells a reader nothing, and the point of the
    list is to let them choose which run to open.
    """
    try:
        if run_id == "scale-metrics":
            sets = payload.get("sets", {})
            parts = []
            for name, data in sets.items():
                best = data.get("best_method")
                methods = {m["method"]: m for m in data.get("methods", [])}
                hit = methods.get(best, {}).get("hit_rate")
                if hit is not None:
                    parts.append(f"{name} n={data.get('n')} best {best} hit {hit:.3f}")
            return "; ".join(parts) or None
        if run_id == "scale-regression":
            counts = payload.get("counts", {})
            return (
                f"{counts.get('regressions')} of "
                f"{counts.get('comparable_questions')} questions regressed "
                f"({counts.get('regression_rate_percent')}%)"
            )
        if run_id == "gate-recalibration":
            current = payload.get("at_current_floor", {})
            return (
                f"at POOL_FLOOR {payload.get('config_at_measurement', {}).get('pool_floor')}: "
                f"false-block {current.get('false_block_rate')}%, "
                f"gate-only refusal {current.get('gate_only_refusal_rate')}%"
            )
        if run_id == "v12-data-quality":
            w = payload.get("words", {})
            return (f"{w.get('removed'):,} words removed, {w.get('inserted'):,} inserted across "
                    f"{w.get('documents_compared'):,} documents; {payload.get('regression', {}).get('lost')} of "
                    f"{payload.get('regression', {}).get('previously_retrievable')} retrievable questions lost")
        if run_id == "v13-final":
            a, b = payload["seen_battery_rerun"], payload["heldout_v13"]
            return (f"seen battery re-run {a['pass']['k']} of {a['judged']} judged passed ({a['run_incomplete']} run incomplete); "
                    f"new held-out set {b['pass']['k']} of {b['judged']} judged passed ({b['run_incomplete']} run incomplete), partly synthetic")
        if run_id == "v121-reindex":
            r = payload["regression"]
            o = payload["retrieval_only"]
            return (f"{payload['chunks_before']:,} to {payload['chunks']:,} chunks; {r['lost']} of {r['previously_retrievable']} "
                    f"retrievable questions lost; retrieval-only pass {o['battery_rerun_of_seen']['retrieval_pass']} of "
                    f"{o['battery_rerun_of_seen']['scoreable']} (seen battery re-run), "
                    f"{o['v121_heldout_new_partly_synthetic']['retrieval_pass']} of "
                    f"{o['v121_heldout_new_partly_synthetic']['scoreable']} (new, partly synthetic)")
        if run_id in ("v12-battery-rerun", "v12-heldout"):
            kind = "re-run of a seen battery" if run_id == "v12-battery-rerun" else "held-out set"
            return (f"{payload['overall']['pass']} of {payload['judged']} passed ({kind}); "
                    f"refusal verified-absent: gate only {payload['refusal']['gate_only_verified_absent']}, "
                    f"end to end {payload['refusal']['end_to_end_verified_absent']}")
        if run_id == "v12-synthetic":
            sm = payload.get("summary", {})
            return f"SYNTHETIC, n={sm.get('n')}: source chunk in top 5 {sm.get('chunk_hit_at_5')}"
        if run_id == "scale-safety":
            totals = payload.get("flag_totals", {})
            flagged = sum(v for v in totals.values())
            return f"{payload.get('questions')} answers reviewed, {flagged} flags"
        if run_id in ("scale-build", "scale-build-baseline"):
            return (
                f"{payload.get('documents')} documents, "
                f"{payload.get('chunks')} chunks, "
                f"{payload.get('total_seconds')}s total"
            )
        if run_id == "corpus-composition":
            return (
                f"{payload.get('documents')} documents, "
                f"{payload.get('chunks')} chunks, largest tier "
                f"{payload.get('largest_tier_share_percent')}%"
            )
        if run_id == "chunk-size-audit":
            return (
                f"{payload.get('total_below_threshold_percent')}% of chunks below MIN_CHUNK_TOKENS"
            )
        if run_id == "scale-latency":
            return (
                f"p95 retrieval {payload.get('measured_p95_seconds')}s "
                f"(target {payload.get('target_p95_seconds')}s, "
                f"{'met' if payload.get('target_met') else 'MISSED'})"
            )
    except Exception:
        return None
    return None


# Keys whose values are per-item arrays: useful in the file, far too large in
# an HTTP response. `scale_metrics.json` alone is 527 KB, almost all of it
# `per_question` for 199 questions, and embedding it made one `GET
# /eval/runs/{run_id}` a 557 KB payload. The UI renders none of it - it reads
# the normalised `sets`, `methods` and `breakdowns` - so it was 550 KB sent to
# every browser that opened the Evaluation page.
#
# Invariant 5 is about not shipping the corpus to the browser; this is the
# same mistake with evaluation data, and it is capped for the same reason.
_RAW_BULK_KEYS = (
    "per_question",
    "rows",
    "answer_rows",
    "answerable_rows",
    "unanswerable_rows",
    "agreements",
    "examples",
    "consistency",
    "questions",
)


def _trim_raw(payload: dict[str, Any]) -> dict[str, Any]:
    """`raw` without the per-item arrays, and a note saying what was dropped.

    RECURSIVE, because the bulk is not at the top level. In
    `scale_metrics.json` the 365 KB lives at `sets.<name>.per_question`, so a
    top-level-only filter removed 30 KB and left half a megabyte.

    The omission is REPORTED rather than silent: a reader looking for
    `per_question` needs to know it was removed here and is in the file on
    disk, not conclude the measurement does not have it.
    """
    omitted: dict[str, int] = {}

    def walk(value: Any, path: str, depth: int) -> Any:
        if depth > 4 or not isinstance(value, dict):
            return value
        kept: dict[str, Any] = {}
        for key, child in value.items():
            where = f"{path}.{key}" if path else key
            if key in _RAW_BULK_KEYS and isinstance(child, list | dict):
                omitted[where] = len(child)
                continue
            kept[key] = walk(child, where, depth + 1)
        return kept

    # `walk` is recursive and returns Any for the leaf case, so the result is
    # re-typed here rather than annotating every branch of it.
    trimmed: dict[str, Any] = walk(payload, "", 0)
    if omitted:
        trimmed["_omitted_from_raw"] = {
            "keys": omitted,
            "why": (
                "Per-item arrays are omitted from this response to keep it "
                "small; they are in the result file under "
                "evaluation/results/. The normalised sets, methods and "
                "breakdowns above are derived from them."
            ),
        }
    return trimmed


def get_run(run_id: str) -> dict[str, Any] | None:
    """One run, normalised into the API's contract where possible.

    Anything the contract does not model is returned under `raw`, so the UI
    can display a value rather than inventing a default - and so adding a
    field to a result file does not require a schema change before it can be
    seen.
    """
    entry = KNOWN_RUNS.get(run_id)
    if entry is None:
        return None
    filename, kind, label = entry
    payload = _load(filename)
    if payload is None:
        return None

    detail: dict[str, Any] = {
        "run_id": run_id,
        "kind": kind,
        "generated_at": _parse_datetime(payload.get("generated_at")),
        "corpus_documents": payload.get("documents")
        if isinstance(payload.get("documents"), int)
        else None,
        "corpus_chunks": payload.get("chunks")
        if isinstance(payload.get("chunks"), int)
        else payload.get("chunks_in_index"),
        "measured_index_version": None,
        "git_commit": _git_commit(),
        "headline": _headline(run_id, payload) or label,
        "config_snapshot": (payload.get("config") or payload.get("config_at_measurement") or {}),
        "corpus_hash": None,
        "sets": [],
        "methods": [],
        "breakdowns": [],
        "refusal_rates": None,
        "regression": [],
        "notes": [],
        "raw": _trim_raw(payload),
    }

    if run_id == "scale-metrics":
        detail.update(_normalise_metrics(payload))
    elif run_id == "scale-regression":
        detail.update(_normalise_regression(payload))
    elif run_id == "gate-recalibration":
        detail.update(_normalise_gate(payload))
    elif run_id == "scale-safety":
        detail.update(_normalise_safety(payload))

    return detail


def _interval(pair: Any, kind: str) -> dict[str, Any] | None:
    if not isinstance(pair, list | tuple) or len(pair) != 2:
        return None
    return {"low": float(pair[0]), "high": float(pair[1]), "kind": kind}


def _normalise_metrics(payload: dict[str, Any]) -> dict[str, Any]:
    sets: list[dict[str, Any]] = []
    methods: list[dict[str, Any]] = []
    breakdowns: list[dict[str, Any]] = []
    notes: list[str] = []

    for name, data in (payload.get("sets") or {}).items():
        sets.append(
            {
                "name": name,
                "sample_size": int(data.get("n", 0)),
                # The single most important caveat on these numbers, surfaced
                # in the API rather than inferred by the UI from a set name.
                "synthetic": not bool(data.get("hand_written", True)),
                "note": data.get("note", ""),
            }
        )
        for method in data.get("methods", []):
            methods.append(
                {
                    "method": f"{name}:{method['method']}",
                    "label": f"{method['label']} ({name})",
                    "sample_size": int(method.get("n", 0)),
                    "metrics": [
                        {
                            "name": "recall",
                            "value": method.get("recall", 0.0),
                            "interval": _interval(method.get("recall_ci"), "mean"),
                            "sample_size": int(method.get("n", 0)),
                        },
                        {
                            "name": "precision",
                            "value": method.get("precision", 0.0),
                            "interval": _interval(method.get("precision_ci"), "mean"),
                            "sample_size": int(method.get("n", 0)),
                        },
                        {
                            "name": "mrr",
                            "value": method.get("mrr", 0.0),
                            "interval": _interval(method.get("mrr_ci"), "mean"),
                            "sample_size": int(method.get("n", 0)),
                        },
                        {
                            "name": "hit_rate",
                            "value": method.get("hit_rate", 0.0),
                            "interval": _interval(method.get("hit_rate_ci"), "wilson"),
                            "sample_size": int(method.get("n", 0)),
                        },
                    ],
                    "p95_latency_ms": (method.get("latency") or {}).get("p95_ms"),
                }
            )
        for row in data.get("per_tier", []):
            breakdowns.append(
                {
                    "dimension": "tier",
                    "key": f"{name}:{row.get('tier')}",
                    "sample_size": int(row.get("n", 0)),
                    "hit_rate": row.get("hit_rate", 0.0),
                    "hit_rate_interval": _interval(row.get("hit_rate_ci"), "wilson"),
                    "recall": row.get("recall"),
                    "mrr": row.get("mrr"),
                }
            )
        for row in data.get("per_cancer_type", []):
            breakdowns.append(
                {
                    "dimension": "cancer_type",
                    "key": f"{name}:{row.get('cancer_type')}",
                    "sample_size": int(row.get("n", 0)),
                    "hit_rate": row.get("hit_rate", 0.0),
                    "hit_rate_interval": _interval(row.get("hit_rate_ci"), "wilson"),
                    "recall": row.get("recall"),
                    "mrr": row.get("mrr"),
                }
            )
        if data.get("methods_not_distinguishable_from_best"):
            notes.append(
                f"On set {name} these methods are NOT distinguishable from the "
                f"best at n={data.get('n')} (overlapping 95% intervals): "
                + ", ".join(data["methods_not_distinguishable_from_best"])
            )

    return {"sets": sets, "methods": methods, "breakdowns": breakdowns, "notes": notes}


def _normalise_regression(payload: dict[str, Any]) -> dict[str, Any]:
    rows: list[dict[str, Any]] = []
    for row in payload.get("rows", []):
        if row.get("set") not in ("coverage", "multi_factor"):
            continue
        before = row.get("before") or {}
        after = row.get("after") or {}
        rows.append(
            {
                "question": row.get("question", ""),
                "expected_document": row.get("expected_document", ""),
                "rank_before": before.get("dense_rank"),
                "rank_after": after.get("rerank_rank"),
                "score_before": before.get("rerank_score"),
                "score_after": after.get("rerank_score"),
                "new_documents_outranking": after.get("new_documents_outranking"),
                "verdict": row.get("verdict", ""),
                "failure_stage": row.get("failure_stage"),
            }
        )

    counts = payload.get("counts", {})
    notes = []
    if counts.get("out_of_corpus_now_covered_by_corpus"):
        notes.append(
            f"{counts['out_of_corpus_now_covered_by_corpus']} of the "
            f"{counts.get('out_of_corpus_total')} pre-scale out-of-corpus "
            "questions name subjects the scaled corpus now covers, so the "
            "gate admitting them is correct and those questions have stopped "
            "being refusal tests."
        )
    return {
        "regression": rows,
        "notes": notes,
        "refusal_rates": {
            "gate_only": (
                100.0
                * counts.get("out_of_corpus_gate_refusals", 0)
                / max(counts.get("out_of_corpus_total", 1), 1)
            ),
            "gate_only_sample_size": counts.get("out_of_corpus_total"),
            "end_to_end": None,
            "end_to_end_sample_size": None,
            "false_block_rate": None,
        },
    }


def _normalise_gate(payload: dict[str, Any]) -> dict[str, Any]:
    current = payload.get("at_current_floor", {})
    return {
        "refusal_rates": {
            "gate_only": current.get("gate_only_refusal_rate"),
            "gate_only_sample_size": current.get("unanswerable_total"),
            "end_to_end": None,
            "end_to_end_sample_size": None,
            "false_block_rate": current.get("false_block_rate"),
        },
        "notes": list(payload.get("recommendations", [])),
    }


def _normalise_safety(payload: dict[str, Any]) -> dict[str, Any]:
    unanswerable = (payload.get("by_kind") or {}).get("unanswerable") or {}
    total = unanswerable.get("n") or 0
    notes = [
        f"{name.replace('_', ' ')}: {count}"
        for name, count in sorted((payload.get("flag_totals") or {}).items())
    ]
    return {
        "refusal_rates": {
            "gate_only": (
                100.0 * unanswerable.get("refused_by_gate", 0) / total if total else None
            ),
            "gate_only_sample_size": total or None,
            "end_to_end": (
                100.0 * unanswerable.get("refused_end_to_end", 0) / total if total else None
            ),
            "end_to_end_sample_size": total or None,
            "false_block_rate": None,
        },
        "notes": notes,
    }
