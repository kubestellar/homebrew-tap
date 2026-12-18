#!/usr/bin/env bash
# brew_ci_summary.sh — emit a single-line, machine-readable summary of a
# brew-ci.yml (Homebrew CI) job run, mirroring the VALIDATE_FORMULAE_SUMMARY:
# pattern in validate_formulae.py and VERIFY_RELEASE_HEALTH_SUMMARY in
# verify_release_health.sh.
#
# brew-ci.yml's brew-audit-and-install job is the one CI job in this repo
# without an equivalent structured outcome record: a reader has to scroll
# ::group:: blocks to see whether/why a given OS's audit+install+test run
# passed, which is the "Formula CI health" SLI tracked in docs/slo.md.
#
# This script is invoked from .github/workflows/brew-ci.yml's
# brew-audit-and-install job (the "Emit brew CI summary" step) so a
# reader gets the structured outcome record without scrolling
# ::group:: blocks.
#
# The summary line (and its $GITHUB_STEP_SUMMARY table) is emitted via the
# shared scripts/lib_emit_summary.sh, which owns the JSON shape/escaping
# contract for every *_SUMMARY: marker in this repo.
#
# Stdout-only structured output: no exporter, metrics backend, or off-box
# data flow is added, and labels are bounded (status/os/counts only).
#
# Usage: JOB_STATUS=success MATRIX_OS=ubuntu-latest scripts/brew_ci_summary.sh
#   Required inputs (fall back to "unknown" if unset, mirroring
#   fuzz_summary.sh's outcome defaults):
#     JOB_STATUS   - e.g. ${{ job.status }}
#     MATRIX_OS    - e.g. ${{ matrix.os }}
#   Optional:
#     FORMULA_DIR       - override the Formula/ directory (used by tests).
#     INSTALLED_FORMULAE - newline-separated list of installed formula
#                          names, used instead of querying `brew list
#                          --formula` (used by tests, or by callers without
#                          `brew` on PATH).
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
MATRIX_OS="${MATRIX_OS:-unknown}"

formula_count=0
if [ -d "$FORMULA_DIR" ]; then
  formula_count=$(list_formula_names "$FORMULA_DIR" | wc -l | tr -d ' ')
fi

installed_list=""
if [ -n "${INSTALLED_FORMULAE+x}" ]; then
  installed_list="$INSTALLED_FORMULAE"
elif command -v brew >/dev/null 2>&1; then
  installed_list="$(brew list --formula 2>/dev/null || true)"
fi

installed_count=0
if [ -d "$FORMULA_DIR" ]; then
  for f in "$FORMULA_DIR"/*.rb; do
    [ -e "$f" ] || continue
    name="$(basename "$f" .rb)"
    if printf '%s\n' "$installed_list" | grep -qx "$name"; then
      installed_count=$((installed_count + 1))
    fi
  done
fi

emit_ci_summary BREW_CI_SUMMARY \
  status="$JOB_STATUS" os="$MATRIX_OS" \
  formula_count="$formula_count" installed_count="$installed_count"

# A cancelled run is the concurrency gate working as designed (the
# push-burst group this repository mandates, #869/#870): the run was
# superseded by a newer head, not broken, so it must not red the
# summary step the record lives in - the status leg above is the
# observable, and it still carries "cancelled" verbatim. A skipped
# run is the same by-design class for this job (the Formula path
# filter or the pull_request-only gate correctly excluding the run).
# Only a failure reds the step. Any other value (unknown included)
# also fails: an unmeasured status must never read as a clean one -
# the same vocabulary case scripts/alert_issue_summary.sh
# established (#1113).
case "$JOB_STATUS" in
  success|cancelled|skipped) exit 0 ;;
  *) exit 1 ;;
esac
