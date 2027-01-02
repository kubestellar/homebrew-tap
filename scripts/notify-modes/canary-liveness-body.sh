# shellcheck shell=bash
# shellcheck disable=SC2016  # literal backtick/markdown strings in single quotes, not variable expansion, not command substitution
# shellcheck disable=SC2154  # now, repo_root_notify and the mode's env contract vars are assigned by the dispatcher and notify_lib.sh before this file is sourced; shellcheck cannot see across the source boundary
# canary-liveness-body mode of workflow_failure_notify.sh, split one
# file per mode (issue #1077, the console-marketplace #1386 shape).
# SOURCED by the dispatcher in scripts/workflow_failure_notify.sh after
# scripts/notify-modes/notify_lib.sh: it must never be executed
# standalone. The body is the patrol-canary-body mirror with the
# watched file bound to the canary itself (issue #1136).
# canary-liveness-body uses (to be called from the same
# `Check alert canary ran in last 24h` step of
# .github/workflows/startup-failure-patrol.yml as
# canary-liveness-count, on the zero-count alarm branch):
#   REPOSITORY        - e.g. "kubestellar/homebrew-tap"
#   CANARY_FILE       - e.g. "alert-canary.yml"
#   GITHUB_SERVER_URL - e.g. "https://github.com" (the patrol run's
#                       own server URL)
#   GITHUB_RUN_ID     - the patrol run's own id (the observing run,
#                       named so an on-call reader lands on the
#                       evidence, not just the claim)
# canary-liveness-body is patrol-canary-body with the failure-mode
# wording the canary needs: "never runs" is the detected state, not
# "fails to start", and the body names the ten detector windows that
# die with the canary (the whole point of watching the watchdog -
# a dead canary is not one lost check, it is the repository's entire
# scheduled-alerting layer going quiet). The same single-line shape
# the patrol's `gh issue comment --body "$BODY"` / file-alarm BODY
# usage requires. The dedup half ahead of it reuses
# check-existing-issue verbatim with WORKFLOW_NAME="Alert Workflow
# Canary" - the same title the alert workflow's own #926 watch files
# for a RED canary run, so a dead-canary alarm dedups onto the same
# open issue rather than opening a second one (one tracker, two
# detection directions, both naming the same subject).

  require CANARY_FILE
  require REPOSITORY
  require GITHUB_SERVER_URL
  require GITHUB_RUN_ID
  printf 'No run of `%s` in the last 24h, so every window the canary checks is unwatched: alert-liveness, alert-failure, patrol-liveness, weekly-stale, stuck-queued, event-caller, stranded-check, stuck-inprogress, cancelled-failure and push-dispatch all go quiet together (the canary is the only detector for several of them, and a workflow that never runs files no issue and reddens nothing — the #926 watch covers only a run that completes red). It may be disabled (60 days of inactivity), have a broken schedule trigger, or never have been dispatched. Check https://github.com/%s/actions/workflows/%s and see runbooks/scheduled-workflow-failure.md. Patrol run: %s/%s/actions/runs/%s\n' \
    "$CANARY_FILE" "$REPOSITORY" "$CANARY_FILE" "$GITHUB_SERVER_URL" "$REPOSITORY" "$GITHUB_RUN_ID"
