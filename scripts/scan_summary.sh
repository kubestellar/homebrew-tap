#!/usr/bin/env bash
# scan_summary.sh — emit a single-line, machine-readable summary of a
# security-scan / stale-triage job run, mirroring the
# ACTIONLINT_SUMMARY: pattern in actionlint_summary.sh (one script, one
# JOB_NAME arm per job) and the FUZZ_SUMMARY:/BREW_CI_SUMMARY: pattern
# in fuzz_summary.sh/brew_ci_summary.sh.
#
# codeql.yml ("CodeQL Analysis"), scorecard.yml ("OpenSSF Scorecard")
# and stale.yml ("Stale Issues") are the last workflows serving a
# docs/slo.md SLI row whose runs leave no structured per-run outcome
# record (folded finding, dedupe checklist issue 1049): every sibling
# workflow that serves an SLI row (brew-ci.yml, validate-formulae.yml,
# fuzz.yml, actionlint.yml, startup-failure-patrol.yml,
# alert-canary.yml) already emits one through
# scripts/lib_emit_summary.sh, the bash owner of the shared
# '<PREFIX>: {json}' contract. Verified live 2026-12-15: the newest run
# of each of the three workflows contains zero *_SUMMARY: lines while
# the same grep on the newest patrol/canary runs returns five.
#
# The gap is sharpest on the stale side: stale.yml delegates to
# kubestellar/infra's reusable-stale.yml, whose actions/stale step is
# continue-on-error: true, so a failed stale sweep concludes with a
# GREEN run - the alert workflow's workflow_run arm fires only on
# conclusion == 'failure', and the SLI row's source ("stale.yml run
# history") shows an unbroken green wall. A per-run record whose
# status leg carries the job outcome is that failure's only grep-able
# observable.
#
# This script is invoked once per job from an "Emit CI-observability
# summary" step of the workflow it records (JOB_NAME=codeql from
# codeql.yml's analyze job, JOB_NAME=scorecard and JOB_NAME=stale from
# the post-uses summary jobs the workflow half specs), analogous to
# actionlint_summary.sh's usage in actionlint.yml. The wiring is
# landed (PR #1060, issue #1059): each of the three workflows carries
# the summary step on an executed line, and
# scripts/test_scan_summary_wiring_doc_drift.py holds the wired state
# in both directions (a dropped step must re-open the pending
# wording in docs/slo.md, not pass silently).
#
# The summary line (and its $GITHUB_STEP_SUMMARY table) is emitted via
# the shared scripts/lib_emit_summary.sh, which owns the JSON
# shape/escaping contract for every *_SUMMARY: marker in this repo.
#
# Stdout-only structured output: no exporter, metrics backend, or
# off-box data flow is added, and labels are bounded
# (status/job/language_count only; language_count is derived from the
# workflow file's own matrix, never pasted - the #810 file_count:0
# lesson).
#
# Usage: JOB_STATUS=success JOB_NAME=codeql scripts/scan_summary.sh
#   Required inputs (fall back to "unknown" if unset, mirroring
#   fuzz_summary.sh's outcome defaults):
#     JOB_STATUS   - e.g. ${{ job.status }} or ${{ needs.<job>.result }}
#     JOB_NAME     - "codeql", "scorecard" or "stale"
#   Optional:
#     WORKFLOWS_DIR - override the .github/workflows/ directory (used by
#                     tests), read when JOB_NAME=codeql to derive
#                     language_count from codeql.yml's matrix.
#
# Exit status: 0 if JOB_STATUS is "success", "cancelled" or "skipped"
# (by-design non-failures: a cancelled run is the concurrency gate
# superseding the head, a skipped run a filter/gate excluding the job);
# 1 otherwise (failure, timed_out, unknown - never a clean read).

set -uo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
WORKFLOWS_DIR="${WORKFLOWS_DIR:-$REPO_ROOT/.github/workflows}"

# shellcheck source=scripts/lib_emit_summary.sh
. "$REPO_ROOT/scripts/lib_emit_summary.sh"

JOB_STATUS="${JOB_STATUS:-unknown}"
JOB_NAME="${JOB_NAME:-unknown}"

# language_count: the codeql arm's bounded count leg, derived at run
# time from codeql.yml's own matrix language list so a workflow edit
# that adds or drops a matrix language flows into the record with no
# paired script edit (the #810 lesson: a pasted constant reports a
# stale 0 forever). The scorecard and stale arms have no count leg:
# their jobs call one reusable workflow whose internals are not
# readable from the caller, and a constant that cannot be derived is
# the defect, not the record. An unreadable workflow file maps to 0
# with the status leg carrying the outcome, never a clean-looking
# 0-and-pass pair.
language_count=0
if [ "$JOB_NAME" = "codeql" ] && [ -f "$WORKFLOWS_DIR/codeql.yml" ]; then
  # codeql.yml's matrix line is "        language: [ruby, python, actions]".
  # The sed below extracts the bracketed list and counts its
  # comma-separated entries; an unmatched shape leaves language_count
  # at 0 (the honest-unreadable fallback).
  matrix_line="$(sed -n 's/^[[:space:]]*language:[[:space:]]*\[\(.*\)\][[:space:]]*$/\1/p' "$WORKFLOWS_DIR/codeql.yml" | head -1)"
  if [ -n "$matrix_line" ]; then
    # Count entries as commas-plus-one over the comma/space-separated
    # list: "ruby, python, actions" -> 3. A single entry with no comma
    # counts 1; an empty bracket pair (already excluded by the -n
    # guard above failing to match) would count 0.
    language_count="$(( $(printf '%s' "$matrix_line" | tr -cd ',' | wc -c) + 1 ))"
  fi
fi

emit_ci_summary SCAN_SUMMARY \
  status="$JOB_STATUS" job:str="$JOB_NAME" language_count="$language_count"

# A cancelled run is the concurrency gate working as designed (the
# push-burst group this repository mandates, #869/#870): the run was
# superseded by a newer head, not broken, so it must not red the
# summary job the record lives in - the status leg above is the
# observable, and it still carries "cancelled" verbatim. A skipped
# run is the same by-design class for these workflows (a path filter
# or an if: gate correctly excluding the run). Only a failure reds
# the step. Any other value (unknown included) also fails: an
# unmeasured status must never read as a clean one - the same
# vocabulary case scripts/alert_issue_summary.sh established (#1113).
case "$JOB_STATUS" in
  success|cancelled|skipped) exit 0 ;;
  *) exit 1 ;;
esac
