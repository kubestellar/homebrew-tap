#!/usr/bin/env bash
# fuzz_summary.sh — emit a single-line, machine-readable summary of a
# fuzz.yml (Fuzzing) job run, mirroring the VALIDATE_FORMULAE_SUMMARY:
# pattern in validate_formulae.py, VERIFY_RELEASE_HEALTH_SUMMARY in
# verify_release_health.sh, and BREW_CI_SUMMARY: in brew_ci_summary.sh.
#
# fuzz.yml's final "Fuzzing summary" step only echoes fixed, free-text
# lines ("Fuzzing completed successfully!" plus a checklist) — it carries
# no machine-readable outcome record, so a reader has to scroll the
# preceding syntax/structure/URL-checksum step logs to see whether/why a
# given run passed. This is the "Formula fuzz health" SLI tracked in
# docs/slo.md.
#
# This script is invoked from .github/workflows/fuzz.yml's final summary
# step so the run gets a machine-readable outcome record instead of only
# the free-text "Fuzzing completed successfully!" checklist.
#
# The summary line (and its $GITHUB_STEP_SUMMARY table) is emitted via the
# shared scripts/lib_emit_summary.sh, which owns the JSON shape/escaping
# contract for every *_SUMMARY: marker in this repo.
#
# Stdout-only structured output: no exporter, metrics backend, or off-box
# data flow is added, and labels are bounded (status/counts only).
#
# Usage: JOB_STATUS=success scripts/fuzz_summary.sh
#   Required input (falls back to "unknown" if unset):
#     JOB_STATUS   - e.g. ${{ job.status }}
#   Optional:
#     FORMULA_DIR  - override the Formula/ directory (used by tests).
#
# Exit status: 0 if JOB_STATUS is "success", "cancelled" or "skipped"
# (by-design non-failures: a cancelled run is the concurrency gate
# superseding the head, a skipped run a filter/gate excluding the job);
# 1 otherwise (failure, timed_out, unknown - never a clean read).

set -uo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
FORMULA_DIR="${FORMULA_DIR:-$REPO_ROOT/Formula}"

# shellcheck source=scripts/lib_emit_summary.sh
. "$REPO_ROOT/scripts/lib_emit_summary.sh"
# shellcheck source=scripts/lib_formula_iter.sh
. "$REPO_ROOT/scripts/lib_formula_iter.sh"

JOB_STATUS="${JOB_STATUS:-unknown}"

formula_count=0
if [ -d "$FORMULA_DIR" ]; then
  formula_count=$(list_formula_names "$FORMULA_DIR" | wc -l | tr -d ' ')
fi

emit_ci_summary FUZZ_SUMMARY status="$JOB_STATUS" formula_count="$formula_count"

# A cancelled run is the concurrency gate working as designed (the
# push-burst group this repository mandates, #869/#870): the run was
# superseded by a newer head, not broken, so it must not red the
# summary step the record lives in - the status leg above is the
# observable, and it still carries "cancelled" verbatim. A skipped
# run is the same by-design class for this job (the Formula path
# filter correctly excluding the run). Only a failure reds the step.
# Any other value (unknown included) also fails: an unmeasured status
# must never read as a clean one - the same vocabulary case
# scripts/alert_issue_summary.sh established (#1113).
case "$JOB_STATUS" in
  success|cancelled|skipped) exit 0 ;;
  *) exit 1 ;;
esac
