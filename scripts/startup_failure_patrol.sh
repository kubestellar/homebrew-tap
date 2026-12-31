#!/usr/bin/env bash
# startup_failure_patrol.sh - the scheduled Actions-API patrol the
# Scheduled Workflow Failure Runbook's response step 4 proposes for the
# correlated `pull_request_target` `startup_failure` burst class
# (runbooks/scheduled-workflow-failure/incident_class_correlated.md).
#
# Why this exists: a `workflow_run`-triggered arm can never observe a
# source run that concluded `startup_failure` - GitHub does not start
# the downstream run for such a source (the constraint proven in
# kubestellar/console-kb#3980) - so
# .github/workflows/scheduled-workflow-failure-issue.yml cannot be
# extended to cover the burst class. The only viable detector is a
# scheduled workflow querying the Actions API over a lookback window,
# which is what .github/workflows/startup-failure-patrol.yml runs; this
# script is its tested half (the query, the lookback filter and the
# body rendering live here, not inline in the workflow, matching how
# workflow_failure_notify.sh serves the alert workflow and
# alert-canary.yml).
#
# Modes:
#   startup_failure_patrol.sh <mode>
#     One mode per file under scripts/patrol-modes/ (the #1077
#     notify-modes shape ported to the patrol dispatch): each mode's
#     contract docs and body live in scripts/patrol-modes/<mode>.sh,
#     moved verbatim from this file's former case arms. The shared
#     environment (set flags, the mode argument, NOW and
#     LOOKBACK_HOURS defaults, the vocabularies, watch tables and
#     helpers the bodies reference) lives in
#     scripts/patrol-modes/patrol_lib.sh, sourced before the
#     dispatch. This dispatcher keeps the public contract
#     (`startup_failure_patrol.sh <mode>`) and delegates by name: one
#     arm per mode, one delegation line, no inline bodies. The
#     mode-arm lockstep gate (scripts/check_mode_arm_lockstep.py,
#     #1044/#1068) derives the arm set below and pins the
#     unknown-mode error string and the per-mode suite coverage to it
#     in both directions, so a new mode still costs exactly one arm
#     here, one name in the error string below, one mode file and one
#     suite invocation - and a forgotten site fails its own PR.
#
# Stdout-only structured output: no exporter, metrics backend, or
# off-box data flow is added.

# shellcheck disable=SC1091  # the per-mode delegation targets live in the
# directory the dispatcher resolves at run time (MODES_DIR); shellcheck
# cannot follow a ${VAR} source path, and every mode file is shellcheck'd
# directly by the actionlint shellcheck step's third invocation (the
# patrol-modes glob, landed with this split's workflow half per issue
# #1132's spec on the actionlint.yml step).
MODES_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/patrol-modes"

# shellcheck source=scripts/patrol-modes/patrol_lib.sh
. "${MODES_DIR}/patrol_lib.sh"

case "$mode" in
  list-runs)
    . "${MODES_DIR}/list-runs.sh"
    ;;
  patrol-body)
    . "${MODES_DIR}/patrol-body.sh"
    ;;
  clean-window-body)
    . "${MODES_DIR}/clean-window-body.sh"
    ;;
  patrol-summary)
    . "${MODES_DIR}/patrol-summary.sh"
    ;;
  stuck-queued-count)
    . "${MODES_DIR}/stuck-queued-count.sh"
    ;;
  stuck-inprogress-count)
    . "${MODES_DIR}/stuck-inprogress-count.sh"
    ;;
  event-caller-failure-count)
    . "${MODES_DIR}/event-caller-failure-count.sh"
    ;;
  stranded-check-count)
    . "${MODES_DIR}/stranded-check-count.sh"
    ;;
  cancelled-failure-count)
    . "${MODES_DIR}/cancelled-failure-count.sh"
    ;;
  push-dispatch-failure-count)
    . "${MODES_DIR}/push-dispatch-failure-count.sh"
    ;;
  *)
    echo "startup_failure_patrol.sh: unknown mode '$mode' (expected list-runs|patrol-body|clean-window-body|patrol-summary|stuck-queued-count|stuck-inprogress-count|event-caller-failure-count|stranded-check-count|cancelled-failure-count|push-dispatch-failure-count)" >&2
    exit 1
    ;;
esac
