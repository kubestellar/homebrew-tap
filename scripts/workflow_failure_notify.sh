#!/usr/bin/env bash
# shellcheck disable=SC1091  # the per-mode delegation targets live in the
# directory the dispatcher resolves at run time (MODES_DIR); shellcheck
# cannot follow a ${VAR} source path, and every mode file is shellcheck'd
# directly by the actionlint shellcheck step's second invocation.
# workflow_failure_notify.sh — render the markdown bodies used by
# .github/workflows/scheduled-workflow-failure-issue.yml's "Comment on
# existing issue" and "Open new issue" steps (applied in #441).
#
# Its inline printf/heredoc body-building logic had zero test coverage,
# unlike every other CI-log script in this repo (fuzz_summary.sh,
# brew_ci_summary.sh, verify_release_health.sh all have companion
# test_*.sh files). This script extracts that formatting so it can be
# regression-tested here and reused verbatim by the applied workflow.
#
# Stdout-only: no exporter, metrics backend, or off-box data flow.
#
# Usage:
#   workflow_failure_notify.sh comment-body
#   workflow_failure_notify.sh issue-body
#   workflow_failure_notify.sh failed-jobs
#   workflow_failure_notify.sh check-existing-issue
#   workflow_failure_notify.sh canary-run-count
#   workflow_failure_notify.sh canary-body
#   workflow_failure_notify.sh alert-failure-count
#   workflow_failure_notify.sh alert-failure-body
#   workflow_failure_notify.sh canary-summary
#   workflow_failure_notify.sh patrol-canary-run-count
#   workflow_failure_notify.sh patrol-canary-body
#   workflow_failure_notify.sh canary-liveness-count
#   workflow_failure_notify.sh canary-liveness-body
#   workflow_failure_notify.sh weekly-stale
#   workflow_failure_notify.sh weekly-stale-body
#   workflow_failure_notify.sh file-alarm
#
# The per-mode split (issue #1077, the console-marketplace #1386
# shape ported): the shared environment (set flags, repo root,
# lib_emit_summary sourcing, the mode argument, NOW, the per-leg
# action vocabularies and require()) lives in
# scripts/notify-modes/notify_lib.sh and every mode body lives in its
# own scripts/notify-modes/<mode>.sh, moved verbatim from this
# file's former case arms together with each mode's contract docs.
# This dispatcher keeps the public contract
# (`workflow_failure_notify.sh <mode>`) and delegates by name: one
# arm per mode, one delegation line, no inline bodies. The mode-arm
# lockstep gate (scripts/check_mode_arm_lockstep.py, #1044/#1068)
# derives the arm set below and pins the unknown-mode error string
# and the per-mode suite coverage to it in both directions, so a new
# mode still costs exactly one arm here, one name in the error string
# below, one mode file and one suite invocation - and a forgotten
# site fails its own PR.
MODES_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/notify-modes"

# shellcheck source=scripts/notify-modes/notify_lib.sh
. "${MODES_DIR}/notify_lib.sh"

case "$mode" in
  comment-body)
    . "${MODES_DIR}/comment-body.sh"
    ;;
  issue-body)
    . "${MODES_DIR}/issue-body.sh"
    ;;
  failed-jobs)
    . "${MODES_DIR}/failed-jobs.sh"
    ;;
  check-existing-issue)
    . "${MODES_DIR}/check-existing-issue.sh"
    ;;
  canary-run-count)
    . "${MODES_DIR}/canary-run-count.sh"
    ;;
  canary-body)
    . "${MODES_DIR}/canary-body.sh"
    ;;
  alert-failure-count)
    . "${MODES_DIR}/alert-failure-count.sh"
    ;;
  alert-failure-body)
    . "${MODES_DIR}/alert-failure-body.sh"
    ;;
  patrol-canary-run-count)
    . "${MODES_DIR}/patrol-canary-run-count.sh"
    ;;
  patrol-canary-body)
    . "${MODES_DIR}/patrol-canary-body.sh"
    ;;
  canary-liveness-count)
    . "${MODES_DIR}/canary-liveness-count.sh"
    ;;
  canary-liveness-body)
    . "${MODES_DIR}/canary-liveness-body.sh"
    ;;
  weekly-stale)
    . "${MODES_DIR}/weekly-stale.sh"
    ;;
  weekly-stale-body)
    . "${MODES_DIR}/weekly-stale-body.sh"
    ;;
  file-alarm)
    . "${MODES_DIR}/file-alarm.sh"
    ;;
  canary-summary)
    . "${MODES_DIR}/canary-summary.sh"
    ;;
  *)
    echo "workflow_failure_notify.sh: unknown mode '$mode' (expected comment-body|issue-body|failed-jobs|check-existing-issue|canary-run-count|canary-body|alert-failure-count|alert-failure-body|canary-summary|patrol-canary-run-count|patrol-canary-body|canary-liveness-count|canary-liveness-body|weekly-stale|weekly-stale-body|file-alarm)" >&2
    exit 1
    ;;
esac
