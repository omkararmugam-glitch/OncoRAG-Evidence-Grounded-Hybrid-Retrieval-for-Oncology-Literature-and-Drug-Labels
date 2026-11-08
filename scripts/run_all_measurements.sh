#!/usr/bin/env bash
# Run every scale-up measurement, in dependency order, against the index as it
# currently stands.
#
#   bash scripts/run_all_measurements.sh
#
# This is the script to run after any change that invalidates the index - which
# is what happened here: a cache-key collision in the PDQ catalogue fetcher had
# put health-professional text into 115 of 197 patient-tier documents (see
# SCALE_REPORT.md section 8a), so the corpus was re-fetched, the index rebuilt,
# and every measurement taken again. None of the numbers in the report come
# from the contaminated corpus.
#
# ORDER IS A DEPENDENCY ORDER, not a preference:
#   corpus_report        needs the index, to count chunks
#   scale_latency        needs the index
#   scale_regression     needs the index and the pre-scale baseline files
#   build_scale_evalset  needs the index, to sample chunks   (LLM: ~40 calls)
#   gate_recalibration   needs the evaluation set
#   scale_metrics        needs the evaluation set
#   scale_safety_review  needs the evaluation set             (LLM: ~65 calls)
#   chunk_size_audit     needs the index
#   build_audit_sample   needs the evaluation set AND scale_metrics, because it
#                        picks the questions retrieval MISSED
#   baseline_build_cost  independent; builds the 24 pre-scale documents into a
#                        throwaway index to recover the before/after build cost
#   scale_report         needs all of the above
#
# The two LLM steps are paced for a free tier and are the slow ones. Each step
# writes its own log, so a single failure can be re-run on its own.

set -u
cd "$(dirname "$0")/.." || exit 1
PY=./.venv/Scripts/python.exe
mkdir -p logs

started=$(date +%s)

run () {
  local name="$1"
  shift
  echo ""
  echo "=== ${name} ==="
  local step_started
  step_started=$(date +%s)
  if "$PY" "$@" > "logs/${name}.log" 2>&1; then
    echo "  OK in $(( $(date +%s) - step_started ))s -> logs/${name}.log"
  else
    echo "  FAILED (exit $?) after $(( $(date +%s) - step_started ))s -> logs/${name}.log"
    tail -n 20 "logs/${name}.log" | sed 's/^/      /'
  fi
}

run corpus_report        scripts/corpus_report.py
run scale_latency        scripts/scale_latency.py --queries 120 --force-bm25s
run scale_regression     scripts/scale_regression.py
run build_scale_evalset  scripts/build_scale_evalset.py --sample 200
run gate_recalibration   scripts/gate_recalibration.py
run scale_metrics        scripts/scale_metrics.py
run scale_safety_review  scripts/scale_safety_review.py --limit 40
run chunk_size_audit     scripts/chunk_size_audit.py
run build_audit_sample   scripts/build_audit_sample.py

echo ""
echo "=== baseline_build_cost ==="
if bash scripts/baseline_build_cost.sh > logs/baseline_build_cost.log 2>&1; then
  echo "  OK -> logs/baseline_build_cost.log"
else
  echo "  FAILED -> logs/baseline_build_cost.log"
  tail -n 20 logs/baseline_build_cost.log | sed 's/^/      /'
fi

run scale_report         scripts/scale_report.py

echo ""
echo "=== complete in $(( ($(date +%s) - started) / 60 )) minutes ==="
ls -la evaluation/results/*.json evaluation/results/SCALE*.md 2>/dev/null
