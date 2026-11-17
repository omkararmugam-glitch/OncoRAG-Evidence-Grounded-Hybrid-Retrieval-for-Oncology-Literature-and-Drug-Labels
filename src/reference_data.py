"""
Resolved values for the reference section's placeholders.

THE CRITICAL RULE OF PART 11 LIVES HERE. Reference pages may not contain a
hand-typed fact that can change. They write `{{corpus.documents}}` and this
module answers it from the file that actually knows.

WHY THAT RULE IS WORTH A MODULE. This project's documentation has already
drifted from its own measurements twice: the README claimed 85,624 chunks when
the corpus held 85,153, and claimed 424 unit tests when the suite collected
969. Both were caught by a test comparing prose against JSON, which is a
strange thing to need. A reference section for readers who cannot check the
numbers themselves is a worse place for that to happen, so the numbers are not
typed at all.

HOW A PLACEHOLDER FAILS. Loudly, at build time, with the namespace it tried
and the keys that namespace has. There is no fallback and no "unknown"
rendering: a reference page that silently shows a stale number is the failure
this module exists to prevent, and a page that fails to build is a smaller
problem than a page that misinforms.

THREE RULES THE RESOLVER ENFORCES, not just serves:

  1. An evaluation number is never rendered alone. `{{eval.recall_at_5...}}`
     expands to the value, its 95% interval AND its sample size, because a
     metric without n is not interpretable and this project's intervals are
     wide enough that omitting them misleads.
  2. A number from the synthetic question set carries the words "synthetic,
     LLM-generated questions". The set scores 0.884 where the hand-written set
     scores 0.500; presenting the two as comparable would be the single most
     misleading thing the reference could do.
  3. Refusal is always TWO labelled values. `{{eval.refusal.gate_only}}` and
     `{{eval.refusal.end_to_end}}` are separate placeholders and there is
     deliberately no `{{eval.refusal.rate}}`. They measure different layers -
     the deterministic gate refuses 3 of 9 unanswerable questions, the
     grounding prompt takes the other 6 - and earlier write-ups of this
     project were corrected for reporting one number as if it were the other.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime
from functools import lru_cache
from pathlib import Path
from typing import Any

from .config import CONFIG, Config

RESULTS = CONFIG.project_root / "evaluation" / "results"
REFERENCE_DIR = CONFIG.project_root / "docs" / "reference"


class PlaceholderError(KeyError):
    """A placeholder could not be resolved. Always fatal at build time."""


@dataclass(frozen=True)
class Resolved:
    """A resolved placeholder: what to render, and where it came from.

    `source` is carried so the build report can list every placeholder with
    its provenance - which is what makes "no hand-typed facts" checkable by a
    reader rather than a promise.
    """

    text: str
    value: Any
    source: str
    requires_sample_size: bool = False
    requires_synthetic_label: bool = False


def _load(filename: str) -> dict[str, Any]:
    path = RESULTS / filename
    if not path.exists():
        raise PlaceholderError(
            f"{filename} is missing, so the reference cannot be built. "
            f"Expected at {path}. Run the measurement scripts first."
        )
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise PlaceholderError(f"{filename} is unreadable: {exc}") from exc


def _format_number(value: Any) -> str:
    if isinstance(value, bool):
        return "yes" if value else "no"
    if isinstance(value, int):
        return f"{value:,}"
    if isinstance(value, float):
        return f"{value:,.4g}"
    return str(value)


def _format_interval(pair: Any) -> str:
    if not isinstance(pair, list | tuple) or len(pair) != 2:
        return ""
    low, high = pair
    return f"{float(low):.3f}–{float(high):.3f}"


# --------------------------------------------------------------------------
# corpus.*
# --------------------------------------------------------------------------
def _corpus(key: str) -> Resolved:
    payload = _load("corpus_composition.json")
    source = "evaluation/results/corpus_composition.json"

    if key == "documents":
        return Resolved(_format_number(payload["documents"]), payload["documents"], source)
    if key == "chunks":
        return Resolved(_format_number(payload["chunks"]), payload["chunks"], source)
    if key == "words":
        return Resolved(_format_number(payload["words"]), payload["words"], source)
    if key == "tiers":
        count = len(payload["documents_by_tier"])
        return Resolved(_format_number(count), count, source)
    if key == "cancer_types":
        names = payload["named_cancer_types"]
        return Resolved(_format_number(len(names)), names, source)
    if key == "largest_tier_share":
        value = payload["largest_tier_share_percent"]
        return Resolved(f"{value}%", value, source)
    if key == "largest_cancer_type_share":
        value = payload["largest_cancer_type_share_percent"]
        return Resolved(f"{value}%", value, source)

    if key == "by_tier":
        # A markdown table, because every page that wants the tier breakdown
        # wants it as a table and building one by hand in 49 files is exactly
        # the hand-typing this module exists to stop.
        rows = sorted(
            payload["documents_by_tier"].items(), key=lambda kv: -kv[1]
        )
        chunks = payload["chunks_by_tier"]
        lines = [
            "| Tier | Documents | Chunks |",
            "|---|---:|---:|",
        ]
        for tier, documents in rows:
            lines.append(
                f"| `{tier}` | {documents:,} | {chunks.get(tier, 0):,} |"
            )
        lines.append(
            f"| **total** | **{payload['documents']:,}** | "
            f"**{payload['chunks']:,}** |"
        )
        return Resolved("\n".join(lines), rows, source)

    if key == "by_license":
        rows = sorted(payload["documents_by_license"].items(), key=lambda kv: -kv[1])
        lines = ["| Licence | Documents |", "|---|---:|"]
        for licence, count in rows:
            lines.append(f"| {licence} | {count:,} |")
        return Resolved("\n".join(lines), rows, source)

    if key == "by_source":
        rows = sorted(payload["documents_by_source"].items(), key=lambda kv: -kv[1])
        lines = ["| Source | Documents |", "|---|---:|"]
        for name, count in rows:
            lines.append(f"| `{name}` | {count:,} |")
        return Resolved("\n".join(lines), rows, source)

    raise PlaceholderError(
        f"corpus.{key} is not a known placeholder. Available: documents, "
        "chunks, words, tiers, cancer_types, largest_tier_share, "
        "largest_cancer_type_share, by_tier, by_license, by_source"
    )


# --------------------------------------------------------------------------
# config.*
# --------------------------------------------------------------------------
@lru_cache(maxsize=1)
def config_fields() -> dict[str, Any]:
    """Every field on the pipeline Config, by UPPER_CASE name.

    Reference pages write `{{config.RRF_K}}` because that is how the constant
    is discussed; the dataclass field is `rrf_k`. The mapping is derived from
    the dataclass rather than listed, so a renamed field breaks the build
    instead of silently resolving to nothing.
    """
    import dataclasses

    return {
        field.name.upper(): getattr(CONFIG, field.name)
        for field in dataclasses.fields(CONFIG)
    }


# Config fields that must never be rendered into a reference page.
#
# `config_fields()` reflects over the whole dataclass, which includes the
# provider API keys. A placeholder like {{config.GEMINI_API_KEY}} would
# otherwise print a live secret into a published document, and the generated
# config table would print all of them. Matched on the NAME, so a key added
# later is excluded by default rather than by being remembered.
_SECRET_NAME_SEGMENTS = frozenset({"KEY", "TOKEN", "SECRET", "PASSWORD"})


def is_secret_field(name: str) -> bool:
    """Is this config field name secret-bearing?

    Matched on whole underscore-separated SEGMENTS, not substrings. The first
    version used substrings and refused `CHUNK_SIZE_TOKENS` and
    `MIN_CHUNK_TOKENS` as secrets because they contain "TOKEN" - a token count
    is not a credential, and the reference legitimately needs to print it.
    The real secrets end in a singular `_KEY` or `_TOKEN`; a count ends in
    `_TOKENS`.
    """
    segments = set(name.upper().split("_"))
    return bool(segments & _SECRET_NAME_SEGMENTS)


def _config(key: str) -> Resolved:
    fields = config_fields()
    name = key.upper()
    if is_secret_field(name):
        raise PlaceholderError(
            f"config.{key} is a secret-bearing field and must never be "
            "rendered into a reference page. If you need to document that it "
            "exists, write about it by name without the value."
        )
    if name not in fields:
        closest = sorted(n for n in fields if key.split("_")[0].upper() in n)
        raise PlaceholderError(
            f"config.{key} does not exist on src/config.py::Config. "
            f"Similar names: {closest[:6] or sorted(fields)[:6]}"
        )
    value = fields[name]
    if isinstance(value, Path):
        rendered = str(value.relative_to(CONFIG.project_root)) if value.is_relative_to(
            CONFIG.project_root
        ) else str(value)
    else:
        rendered = _format_number(value)
    return Resolved(rendered, value, f"src/config.py::Config.{name.lower()}")


# --------------------------------------------------------------------------
# index.*
# --------------------------------------------------------------------------
def _index(key: str) -> Resolved:
    if key == "version":
        # Derived from the manifest, the same single definition the pipeline
        # and the vector store both use. Not read from a results file, so it
        # is current rather than as-of-last-measurement.
        from .index_identity import compute_index_version

        payload = _load("corpus_composition.json")
        version = compute_index_version(int(payload["chunks"]), CONFIG)
        return Resolved(version, version, "src/index_identity.py")

    build = _load("scale_build.json")
    source = "evaluation/results/scale_build.json"
    if key == "built_at":
        raw = build["generated_at"]
        try:
            stamp = datetime.fromisoformat(raw)
            return Resolved(stamp.strftime("%d %B %Y"), raw, source)
        except ValueError:
            return Resolved(raw, raw, source)
    if key == "build_seconds":
        value = build["total_seconds"]
        return Resolved(f"{value / 60:.0f} minutes", value, source)
    if key == "embedding_model":
        return Resolved(build["embedding_model"], build["embedding_model"], source)
    if key == "dimension":
        return Resolved(_format_number(build["dimension"]), build["dimension"], source)
    if key == "faiss_size_mb":
        value = build["artefact_sizes"]["faiss_index_mb"]
        return Resolved(f"{value:,.0f} MB", value, source)
    if key == "bm25_size_mb":
        value = build["artefact_sizes"]["bm25_pickle_mb"]
        return Resolved(f"{value:,.0f} MB", value, source)
    if key == "stages":
        lines = ["| Stage | Seconds | Peak RSS |", "|---|---:|---:|"]
        for stage in build["stages"]:
            lines.append(
                f"| {stage['stage']} | {stage['seconds']:,.1f} | "
                f"{stage['rss_peak_mb']:,.0f} MB |"
            )
        lines.append(
            f"| **total** | **{build['total_seconds']:,.1f}** | "
            f"**{build['rss_end_mb']:,.0f} MB** |"
        )
        return Resolved("\n".join(lines), build["stages"], source)

    raise PlaceholderError(
        f"index.{key} is not a known placeholder. Available: version, "
        "built_at, build_seconds, embedding_model, dimension, faiss_size_mb, "
        "bm25_size_mb, stages"
    )


# --------------------------------------------------------------------------
# eval.*
# --------------------------------------------------------------------------
_METRIC_KEYS = {
    "recall_at_5": "recall",
    "precision_at_5": "precision",
    "mrr": "mrr",
    "hit_rate": "hit_rate",
}

_SET_LABELS = {
    "regression": ("hand-written", False),
    "chunk_grounded": ("synthetic, LLM-generated questions", True),
}


def _release(key: str) -> Resolved:
    """release.* - from evaluation/results/release_manifest.json (the v1.0-rc
    manifest: corpus hash, index version, models, prompt version)."""
    manifest = _load("release_manifest.json")
    source = "evaluation/results/release_manifest.json"
    lookup = {
        "name": manifest["release"],
        "index_version": manifest["index"]["index_version"],
        "vectors": manifest["index"]["vectors"],
        "dimension": manifest["index"]["dimension"],
        "documents": manifest["corpus"]["documents"],
        "corpus_sha256": manifest["corpus"]["sha256"][:16],
        "embedding_model": manifest["models"]["embedding"],
        "reranker_model": manifest["models"]["reranker"],
        "generation_model": manifest["models"]["generation_model"],
        "prompt_version": manifest["prompts"]["prompt_version"],
    }
    if key not in lookup:
        raise PlaceholderError(
            f"release.{key} is not known. Available: {sorted(lookup)}"
        )
    value = lookup[key]
    return Resolved(_format_number(value), value, source)


def _quality(key: str) -> Resolved:
    """quality.* - from evaluation/results/data_quality.json (the v1.2 data-quality run).

    Every figure here comes from ONE run (scripts/build_quality_report.py), so a page
    cannot mix a before-figure with an after-figure by accident. The `pre_*` keys name
    the corpus the not-re-measured evaluation figures were taken on."""
    q = _load("data_quality.json")
    src = "evaluation/results/data_quality.json"
    c, w = q["corpus"], q["words"]
    lookup: dict[str, tuple[str, Any]] = {
        "pre_chunks": (f"{_format_number(c['chunks_before'])} chunks", c["chunks_before"]),
        "pre_documents": (f"{_format_number(c['indexed_documents_before'])} documents", c["indexed_documents_before"]),
        "words_removed": (f"{_format_number(w['removed'])} words removed", w["removed"]),
        "words_inserted": (f"{_format_number(w['inserted'])} words inserted", w["inserted"]),
        "lost_questions": (f"{q['regression']['lost']} of {q['regression']['previously_retrievable']} "
                           "previously retrievable questions lost their expected document", q["regression"]["lost"]),
        "summary_unsupported": (f"{q['summary_audit']['not_found']} of {q['summary_audit']['sentences']} "
                                "summary sentences not found in the cited passage", q["summary_audit"]["not_found"]),
    }
    if key not in lookup:
        raise PlaceholderError(f"quality.{key} is not known. Available: {sorted(lookup)}")
    text, value = lookup[key]
    return Resolved(text, value, src)


def _glossary(key: str) -> Resolved:
    """glossary.* - counts from docs/reference/glossary_clinical.json."""
    path = REFERENCE_DIR / "glossary_clinical.json"
    if not path.exists():
        raise PlaceholderError(f"{path} is missing; run scripts/build_clinical_glossary.py")
    terms = json.loads(path.read_text(encoding="utf-8"))["terms"]
    defined = sum(1 for t in terms if t["status"] == "defined")
    lookup = {"terms": len(terms), "defined": defined, "undefined": len(terms) - defined}
    if key not in lookup:
        raise PlaceholderError(f"glossary.{key} is not known. Available: {sorted(lookup)}")
    return Resolved(_format_number(lookup[key]), lookup[key],
                    "docs/reference/glossary_clinical.json")


def _of(rate: str) -> str:
    """'110/125 (88.0%) [..]' -> '110 of 125 (88.0%) [..]', so the sample size reads as words."""
    head, _, tail = rate.partition(" ")
    return f"{head.replace('/', ' of ')} {tail}".strip()


def _eval_v11(parts: list[str]) -> Resolved | None:
    """v1.1 eval placeholders. Every value that is a rate carries its n."""
    head = parts[0]
    if head == "set_size" and len(parts) == 2:
        name = parts[1]
        if name in ("regression", "chunk_grounded"):
            n = _load("scale_metrics.json")["sets"][name]["n"]
            return Resolved(_format_number(n), n, "evaluation/results/scale_metrics.json")
        gate = _load("gate_recalibration.json")["at_current_floor"]
        if name == "unanswerable":
            return Resolved(_format_number(gate["unanswerable_total"]), gate["unanswerable_total"],
                            "evaluation/results/gate_recalibration.json")
        if name == "answerable":
            return Resolved(_format_number(gate["answerable_total"]), gate["answerable_total"],
                            "evaluation/results/gate_recalibration.json")
        raise PlaceholderError(
            "eval.set_size.<regression|chunk_grounded|unanswerable|answerable>")
    if head == "safety_review" and parts[1:] == ["n"]:
        n = _load("scale_safety_review.json")["questions"]
        return Resolved(_format_number(n), n, "evaluation/results/scale_safety_review.json")
    if head in ("battery", "heldout"):
        # battery = the v1.0 battery RE-RUN on the v1.2 corpus (a seen set, labelled so);
        # heldout = the v1.2 held-out set, written and committed before any run.
        filename, what = (("v12_rerun_scores.json", "re-run of a seen battery") if head == "battery"
                          else ("v12_heldout_scores.json", "held-out set"))
        b = _load(filename)
        source = f"evaluation/results/{filename}"
        if parts[1:] == ["pass"]:
            return Resolved(f"{b['overall']['pass']} of {b['judged']} questions passed "
                            f"({b['overall_pass_rate'].split(' (')[1].replace(') ', ', 95% interval ')}; {what})",
                            b["overall"]["pass"], source, requires_sample_size=True)
        if parts[1:] == ["refusal", "gate_only"]:
            r = b["refusal"]["gate_only_verified_absent"]
            return Resolved(f"{_of(r)} verified-absent questions (gate only; {what})", r, source,
                            requires_sample_size=True)
        if parts[1:] == ["refusal", "end_to_end"]:
            r = b["refusal"]["end_to_end_verified_absent"]
            return Resolved(f"{_of(r)} verified-absent questions (end to end; {what})", r, source,
                            requires_sample_size=True)
        raise PlaceholderError(f"eval.{head}.pass | eval.{head}.refusal.gate_only | .end_to_end")
    if head == "synthetic" and parts[1:] == ["chunk_hit"]:
        s = _load("v12_synthetic_results.json")["summary"]
        return Resolved(f"source chunk in the top 5 for {_of(s['chunk_hit_at_5'])} (n={s['n']}, SYNTHETIC questions)",
                        s["n"], "evaluation/results/v12_synthetic_results.json", requires_sample_size=True)
    if head == "gate_calibration":
        g = _load("gate_calibration_result.json")
        source = "evaluation/results/gate_calibration_result.json"
        a, w = g["refusal"]["absent"], g["refusal"]["answerable"]
        if parts[1:] == ["gate_only_absent"]:
            return Resolved(f"{a['gate_only']} of {a['n']} (gate only)", a["gate_only"], source,
                            requires_sample_size=True)
        if parts[1:] == ["end_to_end_absent"]:
            return Resolved(f"{a['end_to_end']} of {a['n']} (end to end)", a["end_to_end"], source,
                            requires_sample_size=True)
        if parts[1:] == ["gate_only_answerable"]:
            return Resolved(f"{w['gate_only']} of {w['n']} answerable (gate only)", w["gate_only"],
                            source, requires_sample_size=True)
        raise PlaceholderError("eval.gate_calibration.gate_only_absent | end_to_end_absent | gate_only_answerable")
    if head == "gate" and parts[1:] == ["measured_at"]:
        n = _load("gate_recalibration.json")["chunks_in_index"]
        return Resolved(f"{_format_number(n)} chunks", n, "evaluation/results/gate_recalibration.json")
    return None


def _eval(key: str) -> Resolved:
    parts = key.split(".")
    extra = _eval_v11(parts)
    if extra is not None:
        return extra

    # ---- refusal: two values, never one -----------------------------------
    if parts[0] == "refusal":
        if len(parts) != 2:
            raise PlaceholderError(
                "eval.refusal needs a layer: eval.refusal.gate_only or "
                "eval.refusal.end_to_end"
            )
        layer = parts[1]
        if layer in {"rate", "refusals", "total"}:
            raise PlaceholderError(
                f"eval.refusal.{layer} does not exist, deliberately. Refusal "
                "happens in two layers that measure different things, and "
                "this project's earlier write-ups were corrected for "
                "reporting one as if it were the other. Use BOTH "
                "eval.refusal.gate_only and eval.refusal.end_to_end, each "
                "labelled."
            )
        safety = _load("scale_safety_review.json")
        unanswerable = safety["by_kind"]["unanswerable"]
        n = unanswerable["n"]
        if layer == "gate_only":
            caught = unanswerable["refused_by_gate"]
            return Resolved(
                f"{caught} of {n} (gate only)",
                caught,
                "evaluation/results/scale_safety_review.json",
                requires_sample_size=True,
            )
        if layer == "end_to_end":
            caught = unanswerable["refused_end_to_end"]
            return Resolved(
                f"{caught} of {n} (end to end)",
                caught,
                "evaluation/results/scale_safety_review.json",
                requires_sample_size=True,
            )
        raise PlaceholderError(
            f"eval.refusal.{layer} is not known. Use gate_only or end_to_end."
        )

    # ---- gate calibration -------------------------------------------------
    if parts[0] == "gate":
        gate = _load("gate_recalibration.json")
        current = gate["at_current_floor"]
        source = "evaluation/results/gate_recalibration.json"
        if parts[1:] == ["false_block_rate"]:
            return Resolved(
                f"{current['false_block_rate']:.1f}% "
                f"({current['answerable_blocked']} of "
                f"{current['answerable_total']} answerable questions, 95% CI "
                f"{current['false_block_ci'][0]:.2f}–"
                f"{current['false_block_ci'][1]:.2f}%)",
                current["false_block_rate"],
                source,
                requires_sample_size=True,
            )
        if parts[1:] == ["gate_only_refusal_rate"]:
            return Resolved(
                f"{current['gate_only_refusal_rate']:.1f}% "
                f"({current['unanswerable_caught']} of "
                f"{current['unanswerable_total']} unanswerable questions, 95% "
                f"CI {current['gate_only_refusal_ci'][0]:.1f}–"
                f"{current['gate_only_refusal_ci'][1]:.1f}%)",
                current["gate_only_refusal_rate"],
                source,
                requires_sample_size=True,
            )
        if parts[1:] == ["worst_answerable"]:
            value = gate["worst_answerable_top_score"]
            return Resolved(f"{value:+.3f}", value, source)
        raise PlaceholderError(
            f"eval.gate.{'.'.join(parts[1:])} is not known. Available: "
            "false_block_rate, gate_only_refusal_rate, worst_answerable"
        )

    # ---- retrieval metrics ------------------------------------------------
    if parts[0] in _METRIC_KEYS:
        metric = _METRIC_KEYS[parts[0]]
        if len(parts) < 2:
            raise PlaceholderError(
                f"eval.{parts[0]} needs a method: .bm25, .vector, .hybrid or "
                ".hybrid_rerank, optionally with a set: "
                f"eval.{parts[0]}.hybrid_rerank.chunk_grounded"
            )
        method = parts[1]
        set_name = parts[2] if len(parts) > 2 else "regression"
        if set_name not in _SET_LABELS:
            raise PlaceholderError(
                f"eval set {set_name!r} is not known. Available: "
                f"{sorted(_SET_LABELS)}"
            )
        metrics = _load("scale_metrics.json")
        try:
            methods = metrics["sets"][set_name]["methods"]
        except KeyError as exc:
            raise PlaceholderError(
                f"scale_metrics.json has no set {set_name!r}"
            ) from exc
        row = next((m for m in methods if m["method"] == method), None)
        if row is None:
            raise PlaceholderError(
                f"eval.{parts[0]}.{method}: no such method in set "
                f"{set_name!r}. Available: "
                f"{sorted(m['method'] for m in methods)}"
            )

        label, synthetic = _SET_LABELS[set_name]
        interval = _format_interval(row.get(f"{metric}_ci"))
        # RULE 1 and RULE 2 are applied here, not left to the author: the
        # value, its interval, its n, and - for the synthetic set - the words
        # that stop it being read as comparable with the hand-written set.
        text = (
            f"{row[metric]:.3f} (95% CI {interval}, n={row['n']}, {label})"
            if interval
            else f"{row[metric]:.3f} (n={row['n']}, {label})"
        )
        return Resolved(
            text,
            row[metric],
            "evaluation/results/scale_metrics.json",
            requires_sample_size=True,
            requires_synthetic_label=synthetic,
        )

    # ---- latency ----------------------------------------------------------
    if parts[0] == "latency":
        latency = _load("scale_latency.json")
        source = "evaluation/results/scale_latency.json"
        if parts[1:] == ["p95"]:
            value = latency["measured_p95_seconds"]
            target = latency["target_p95_seconds"]
            met = "met" if latency["target_met"] else "MISSED"
            return Resolved(
                f"{value:.3f} s p95 against a {target:.1f} s target ({met}, "
                f"n={latency['queries']} queries)",
                value,
                source,
                requires_sample_size=True,
            )
        if len(parts) == 3 and parts[1] == "stage":
            stage = parts[2]
            stages = latency["stages"]
            if stage not in stages:
                raise PlaceholderError(
                    f"eval.latency.stage.{stage} is not known. Available: "
                    f"{sorted(stages)}"
                )
            row = stages[stage]
            return Resolved(
                f"{row['p95_ms']:,.0f} ms p95 (n={row['n']})",
                row["p95_ms"],
                source,
                requires_sample_size=True,
            )
        raise PlaceholderError(
            "eval.latency.* needs .p95 or .stage.<name>"
        )

    # ---- vector backend ---------------------------------------------------
    if parts[0] == "vector_backend":
        payload = _load("vector_backend.json")
        source = "evaluation/results/vector_backend.json"
        if parts[1:] == ["crossover"]:
            fit = payload.get("crossover") or {}
            if fit.get("status") != "fitted":
                raise PlaceholderError(
                    "eval.vector_backend.crossover was not fitted in the last "
                    f"benchmark run: {fit.get('status')}"
                )
            return Resolved(
                f"{fit['crossover_vectors']:,} vectors "
                f"({fit['crossover_multiple_of_current']}x the current corpus)",
                fit["crossover_vectors"],
                source,
            )
        if parts[1:] == ["hnsw_disagreements"]:
            parity = _load("vector_backend_parity.json")
            return Resolved(
                f"{parity['real_disagreements']} of {parity['queries']} queries",
                parity["real_disagreements"],
                "evaluation/results/vector_backend_parity.json",
                requires_sample_size=True,
            )
        raise PlaceholderError(
            "eval.vector_backend.* needs .crossover or .hnsw_disagreements"
        )

    # ---- regression -------------------------------------------------------
    if parts[0] == "regression":
        regression = _load("scale_regression.json")
        counts = regression["counts"]
        source = "evaluation/results/scale_regression.json"
        if parts[1:] == ["rate"]:
            return Resolved(
                f"{counts['regressions']} of {counts['comparable_questions']} "
                f"({counts['regression_rate_percent']:.2f}%)",
                counts["regression_rate_percent"],
                source,
                requires_sample_size=True,
            )
        raise PlaceholderError("eval.regression.* needs .rate")

    raise PlaceholderError(
        f"eval.{key} is not a known placeholder. Namespaces: refusal, gate, "
        "recall_at_5, precision_at_5, mrr, hit_rate, latency, regression, "
        "vector_backend"
    )


# --------------------------------------------------------------------------
# tests.*
# --------------------------------------------------------------------------
def _tests(key: str) -> Resolved:
    """Test counts, read from a recorded run rather than from prose.

    The README claimed 424 unit tests while the suite collected 969. That is
    the drift this namespace exists to prevent.
    """
    path = RESULTS / "test_counts.json"
    if not path.exists():
        raise PlaceholderError(
            "evaluation/results/test_counts.json is missing. Run "
            "scripts/record_test_counts.py (it runs pytest --collect-only)."
        )
    payload = json.loads(path.read_text(encoding="utf-8"))
    if key not in payload:
        raise PlaceholderError(
            f"tests.{key} is not recorded. Available: {sorted(payload)}"
        )
    return Resolved(
        _format_number(payload[key]),
        payload[key],
        "evaluation/results/test_counts.json",
    )


# --------------------------------------------------------------------------
# example.*
# --------------------------------------------------------------------------
EXAMPLES_DIR = CONFIG.project_root / "docs" / "reference" / "_examples"


def _example(key: str) -> Resolved:
    """A worked example, from a real captured retrieval run.

    The Medium depth needs one worked example per topic, and a hand-written
    table of rankings would be the hand-typed fact this module exists to
    prevent - a plausible-looking example whose numbers never came from the
    system is worse than no example, because a reader has no way to tell.

    Captured by `scripts/capture_reference_examples.py`, retrieval only, so
    regenerating costs nothing.
    """
    name, _, what = key.partition(".")
    path = EXAMPLES_DIR / f"{name}.json"
    if not path.exists():
        available = sorted(p.stem for p in EXAMPLES_DIR.glob("*.json"))
        raise PlaceholderError(
            f"example.{name} has no capture at {path}. Run "
            f"scripts/capture_reference_examples.py. Available: {available}"
        )
    payload = json.loads(path.read_text(encoding="utf-8"))
    source = f"docs/reference/_examples/{name}.json"

    if what in ("", "question"):
        return Resolved(payload["question"], payload["question"], source)

    if what == "captured_at":
        return Resolved(payload["captured_at"], payload["captured_at"], source)

    if what in ("bm25", "vector", "hybrid", "hybrid_rerank"):
        rows = payload["methods"].get(what) or []
        if not rows:
            raise PlaceholderError(f"example.{name}.{what} captured no results")
        lines = ["| # | Document | Section | Tier | Score |", "|---:|---|---|---|---:|"]
        for row in rows:
            lines.append(
                f"| {row['rank']} | {row['title']} | {row['section']} | "
                f"`{row['tier']}` | {row['score']:.3f} |"
            )
        return Resolved(chr(10).join(lines), rows, source)

    if what == "movement":
        # The same chunk's rank under each method - the comparison the
        # Compare page exists to make, and the cells that are BLANK are the
        # informative ones.
        methods = ("bm25", "vector", "hybrid", "hybrid_rerank")
        ranks: dict[str, dict[str, int]] = {}
        titles: dict[str, tuple[str, str]] = {}
        for method in methods:
            for row in payload["methods"].get(method) or []:
                ranks.setdefault(row["chunk_id"], {})[method] = row["rank"]
                titles[row["chunk_id"]] = (row["title"], row["section"])
        if not ranks:
            raise PlaceholderError(f"example.{name}.movement captured no results")
        ordered = sorted(
            ranks.items(), key=lambda kv: kv[1].get("hybrid_rerank", 99)
        )
        lines = [
            "| Document / section | BM25 | Vector | Hybrid | + rerank |",
            "|---|---:|---:|---:|---:|",
        ]
        for chunk_id, per_method in ordered:
            title, section = titles[chunk_id]
            cells = [
                str(per_method[method]) if method in per_method else "—"
                for method in methods
            ]
            lines.append(
                f"| {title} - {section} | " + " | ".join(cells) + " |"
            )
        return Resolved(chr(10).join(lines), ordered, source)

    raise PlaceholderError(
        f"example.{name}.{what} is not known. Available: question, "
        "captured_at, bm25, vector, hybrid, hybrid_rerank, movement"
    )


def _diff(key: str) -> Resolved:
    """diff.* - the figures behind the differentiators page (src/evidence_data.py)."""
    from .evidence_data import EvidenceError, resolve as _resolve_evidence

    try:
        text, value, source = _resolve_evidence(key)
    except EvidenceError as exc:
        raise PlaceholderError(str(exc)) from exc
    return Resolved(text, value, source)


NAMESPACES = {
    "diff": _diff,
    "corpus": _corpus,
    "config": _config,
    "index": _index,
    "eval": _eval,
    "release": _release,
    "quality": _quality,
    "glossary": _glossary,
    "tests": _tests,
    "example": _example,
}


def resolve(expression: str, config: Config = CONFIG) -> Resolved:
    """Resolve one placeholder expression, e.g. `corpus.documents`.

    Raises `PlaceholderError` with the available keys. Never returns a
    fallback: a reference page showing a silently stale number is the failure
    this function exists to prevent.
    """
    expression = expression.strip()
    namespace, _, rest = expression.partition(".")
    if not rest:
        raise PlaceholderError(
            f"{expression!r} has no key. Placeholders look like "
            "{{corpus.documents}} or {{config.RRF_K}}."
        )
    handler = NAMESPACES.get(namespace)
    if handler is None:
        raise PlaceholderError(
            f"{namespace!r} is not a placeholder namespace. Available: "
            f"{sorted(NAMESPACES)}"
        )
    return handler(rest)
