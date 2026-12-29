#!/usr/bin/env bash
# One unattended refresh: collect from organizer sites, then rebuild public/.
#
# The scheduled workflow knows only this script, a state directory and public/.
# Module names and setting prefixes that belong to this codebase stay here, so
# renaming or widening the project does not touch the workflow.
#
#   STATE_DIR              pipeline state (SQLite files and fetched page bodies)
#   REPORT_DIR             where the local health report (review.json) is written
#   ENRICH                 "true" to allow paid extraction calls (default: true)
#   REFETCH                "true" to refetch pages whose saved copy is still fresh
#   LLM_MAX_CALLS, LLM_BUDGET_USD, ENRICHMENT_MAX_EVENTS   per-run ceilings
#   GOATCOUNTER_SITE       visit counter site code; unset, the page counts nothing
set -euo pipefail

: "${STATE_DIR:?set STATE_DIR to the pipeline state directory}"
: "${REPORT_DIR:?set REPORT_DIR to a directory for the health report}"

cd "$(dirname "$0")/.."

export CA_HPDE_CACHE_DIR="$STATE_DIR"
if [ -n "${LLM_MAX_CALLS:-}" ]; then export CA_HPDE_LLM_MAX_CALLS="$LLM_MAX_CALLS"; fi
if [ -n "${LLM_BUDGET_USD:-}" ]; then export CA_HPDE_LLM_BUDGET_USD="$LLM_BUDGET_USD"; fi
if [ -n "${ENRICHMENT_MAX_EVENTS:-}" ]; then
  export CA_HPDE_ENRICHMENT_MAX_EVENTS="$ENRICHMENT_MAX_EVENTS"
fi
if [ -n "${GOATCOUNTER_SITE:-}" ]; then export CA_HPDE_GOATCOUNTER_SITE="$GOATCOUNTER_SITE"; fi
if [ "${ENRICH:-true}" != "true" ] || [ -z "${OPENAI_API_KEY:-}" ]; then
  unset OPENAI_API_KEY
  echo "Paid extraction is off for this run; cached records only."
fi

collect=(uv run --frozen python main.py --output-dir "$REPORT_DIR")
if [ "${REFETCH:-false}" = "true" ]; then collect+=(--refresh); fi

# Collection discovers events and spends the whole per-run extraction budget.
"${collect[@]}"

# Publishing then reads retained records only, so the budget is not spent twice.
env -u OPENAI_API_KEY uv run --frozen python -m ca_hpde_tracker.publish
