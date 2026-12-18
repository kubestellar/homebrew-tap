#!/usr/bin/env bash
# actionlint_summary.sh — emit a single-line, machine-readable summary of
# an actionlint.yml job run, mirroring the FUZZ_SUMMARY:/BREW_CI_SUMMARY:
# pattern in fuzz_summary.sh/brew_ci_summary.sh.
#
# actionlint.yml's two jobs ("lint workflows" and "lint shell scripts")
# are the only scheduled, alert-covered workflow in this repo (see
# docs/slo.md and runbooks/scheduled-workflow-failure/ — both jobs.
# conclusions roll up into the "actionlint" workflow_run watched by
# scheduled-workflow-failure-issue.yml) with no structured per-run
# outcome record: a reader has to open the raw actionlint/shellcheck
# tool output to see whether/why a given run passed, unlike every
# sibling scheduled workflow (brew-ci.yml, fuzz.yml, validate-formulae.yml).
#
# This script is invoked once per job (JOB_NAME=actionlint for the "lint
# workflows" job, JOB_NAME=shellcheck for the "lint shell scripts" job,
# JOB_NAME=workflow-paths for the "path filters cover invoked files" job)
# from an "Emit CI-observability summary" step, analogous to
# fuzz_summary.sh's usage in fuzz.yml.
#
# The summary line (and its $GITHUB_STEP_SUMMARY table) is emitted via the
# shared scripts/lib_emit_summary.sh, which owns the JSON shape/escaping
# contract for every *_SUMMARY: marker in this repo.
#
# Stdout-only structured output: no exporter, metrics backend, or off-box
# data flow is added, and labels are bounded (status/job/counts only).
#
# Usage: JOB_STATUS=success JOB_NAME=actionlint scripts/actionlint_summary.sh
#   Required inputs (fall back to "unknown" if unset, mirroring
#   fuzz_summary.sh's outcome defaults):
#     JOB_STATUS   - e.g. ${{ job.status }}
#     JOB_NAME     - "actionlint", "shellcheck" or "workflow-paths"
#   Optional:
#     WORKFLOWS_DIR - override the .github/workflows/ directory (used by
#                     tests), counted when JOB_NAME=actionlint or
#                     workflow-paths.
#     SCRIPTS_DIR   - override the scripts/ directory (used by tests),
#                     counted when JOB_NAME=shellcheck.
#
# Exit status: 0 if JOB_STATUS is "success", "cancelled" or "skipped"
# (by-design non-failures: a cancelled run is the concurrency gate
# superseding the head, a skipped run a filter/gate excluding the job);
# 1 otherwise (failure, timed_out, unknown - never a clean read).

set -uo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
WORKFLOWS_DIR="${WORKFLOWS_DIR:-$REPO_ROOT/.github/workflows}"
SCRIPTS_DIR="${SCRIPTS_DIR:-$REPO_ROOT/scripts}"

# shellcheck source=scripts/lib_emit_summary.sh
. "$REPO_ROOT/scripts/lib_emit_summary.sh"

JOB_STATUS="${JOB_STATUS:-unknown}"
JOB_NAME="${JOB_NAME:-unknown}"

file_count=0
case "$JOB_NAME" in
  actionlint)
    if [ -d "$WORKFLOWS_DIR" ]; then
      for f in "$WORKFLOWS_DIR"/*.yml "$WORKFLOWS_DIR"/*.yaml; do
        [ -e "$f" ] || continue
        file_count=$((file_count + 1))
      done
    fi
    ;;
  shellcheck)
    if [ -d "$SCRIPTS_DIR" ]; then
      for f in "$SCRIPTS_DIR"/*.sh; do
        [ -e "$f" ] || continue
        file_count=$((file_count + 1))
      done
    fi
    ;;
  workflow-paths)
    # The path-filter job's gate (scripts/check_workflow_paths.py) walks
    # every *.yml/*.yaml under .github/workflows/ whether or not a
    # workflow declares a paths: filter, so the input universe this job
    # covers is the same file set the actionlint job lints (kubestellar/
    # homebrew-tap#810). JOB_NAME was added in #793 without a matching
    # arm here, so every run of the job reported file_count:0.
    if [ -d "$WORKFLOWS_DIR" ]; then
      for f in "$WORKFLOWS_DIR"/*.yml "$WORKFLOWS_DIR"/*.yaml; do
        [ -e "$f" ] || continue
        file_count=$((file_count + 1))
      done
    fi
    ;;
  *)
    ;;
esac

emit_ci_summary ACTIONLINT_SUMMARY \
  status="$JOB_STATUS" job:str="$JOB_NAME" file_count="$file_count"

# A cancelled run is the concurrency gate working as designed (the
# push-burst group this repository mandates, #869/#870): the run was
# superseded by a newer head, not broken, so it must not red the
# summary step the record lives in - the status leg above is the
# observable, and it still carries "cancelled" verbatim. A skipped
# run is the same by-design class for these jobs (a path filter
# correctly excluding the run). Only a failure reds the step. Any
# other value (unknown included) also fails: an unmeasured status
# must never read as a clean one - the same vocabulary case
# scripts/alert_issue_summary.sh established (#1113).
case "$JOB_STATUS" in
  success|cancelled|skipped) exit 0 ;;
  *) exit 1 ;;
esac
