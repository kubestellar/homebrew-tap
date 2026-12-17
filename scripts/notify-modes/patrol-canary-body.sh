# shellcheck shell=bash
# shellcheck disable=SC2016  # literal backtick/markdown strings in single quotes, not variable expansion (the monolith's file-level disable, moved with the bodies)
# shellcheck disable=SC2154  # now, repo_root_notify and the mode's env contract vars are assigned by the dispatcher and notify_lib.sh before this file is sourced; shellcheck cannot see across the source boundary
# patrol-canary-body mode of workflow_failure_notify.sh, split one file per mode
# (issue #1077, the console-marketplace #1386 shape). SOURCED by the
# dispatcher in scripts/workflow_failure_notify.sh after
# scripts/notify-modes/notify_lib.sh: it must never be executed
# standalone. The body below moved verbatim from the monolith's
# `patrol-canary-body` case arm, and the contract docs moved with it.
# patrol-canary-run-count and patrol-canary-body modes use (to be called
# from a second liveness step of .github/workflows/alert-canary.yml once
# the workflow half of #837 lands — the same two-half shape
# canary-summary took: script + tests first, wiring after):
#   REPOSITORY        - e.g. "kubestellar/homebrew-tap"
#   PATROL_FILE       - e.g. "startup-failure-patrol.yml"
#   GITHUB_SERVER_URL - patrol-canary-body only
#   GITHUB_RUN_ID     - patrol-canary-body only (the canary's own run)
#   GH                - override the gh binary (used by tests)
#   WINDOW_HOURS      - patrol-canary-run-count only, lookback window in
#                       hours (default 24; used by tests)
# patrol-canary-run-count is canary-run-count with the watched file
# bound to the patrol: the startup-failure patrol is the ONLY detector
# for the pull_request_target startup_failure burst class
# (scripts/startup_failure_patrol.sh header), and a patrol that never
# runs at all is invisible to every existing layer — the alert
# workflow's workflow_run arm fires only when a patrol run completes,
# and the canary today checks only scheduled-workflow-failure-issue.yml
# (#837). The mode carries the same single `run_count=<N>` line
# contract, the same exact server-computed `total_count` window count,
# and the same failed-query-is-fatal policy as canary-run-count
# (exit 1, diagnostic on stderr, never a zero or empty count), so the
# future workflow step can be a mirror of the existing one.
# patrol-canary-body is canary-body with the failure-mode wording the
# patrol needs ("never runs" is the detected state, not "fails to
# start") and the same single-line shape the existing step's
# gh issue create/comment --body usage requires. The dedup check ahead
# of it reuses check-existing-issue verbatim with
# WORKFLOW_NAME="Startup Failure Patrol" — the same title the alert
# workflow's patrol arm already files for a failing patrol run, so a
# dead-patrol alarm dedups onto the same open issue rather than opening
# a second one.

  require PATROL_FILE
  require REPOSITORY
  require GITHUB_SERVER_URL
  require GITHUB_RUN_ID
  printf 'No run of `%s` in the last 24h, so the `pull_request_target` `startup_failure` burst class is unwatched — the patrol is the only detector for it. It may be disabled (60 days of inactivity), have a broken schedule trigger, or never have been dispatched. Check https://github.com/%s/actions/workflows/%s and see runbooks/scheduled-workflow-failure.md. Canary run: %s/%s/actions/runs/%s\n' \
    "$PATROL_FILE" "$REPOSITORY" "$PATROL_FILE" "$GITHUB_SERVER_URL" "$REPOSITORY" "$GITHUB_RUN_ID"
