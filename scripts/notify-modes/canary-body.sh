# shellcheck shell=bash
# shellcheck disable=SC2016  # literal backtick/markdown strings in single quotes, not variable expansion (the monolith's file-level disable, moved with the bodies)
# shellcheck disable=SC2154  # now, repo_root_notify and the mode's env contract vars are assigned by the dispatcher and notify_lib.sh before this file is sourced; shellcheck cannot see across the source boundary
# canary-body mode of workflow_failure_notify.sh, split one file per mode
# (issue #1077, the console-marketplace #1386 shape). SOURCED by the
# dispatcher in scripts/workflow_failure_notify.sh after
# scripts/notify-modes/notify_lib.sh: it must never be executed
# standalone. The body below moved verbatim from the monolith's
# `canary-body` case arm, and the contract docs moved with it.
# canary-body mode uses (called by the "Check alert workflow ran in last
# 24h" step in .github/workflows/alert-canary.yml; alert-canary.yml is itself the canary for
# scheduled-workflow-failure-issue.yml, i.e. the one place a silent
# formatting regression would have no other alerting layer to catch it):
#   ALERT_FILE        - e.g. "scheduled-workflow-failure-issue.yml"
#   REPOSITORY        - e.g. "kubestellar/homebrew-tap"
#   GITHUB_SERVER_URL - e.g. "https://github.com"
#   GITHUB_RUN_ID     - e.g. "123456789"
# canary-body prints the single-line issue/comment body used when the
# alert workflow itself hasn't run in 24h. The dedup check ahead of it
# reuses the existing check-existing-issue mode verbatim (same
# "Workflow failure: <WORKFLOW_NAME>" title contract), with
# WORKFLOW_NAME="Open Issue on Scheduled Workflow Failure" — no new mode
# needed for that half.

  require ALERT_FILE
  require REPOSITORY
  require GITHUB_SERVER_URL
  require GITHUB_RUN_ID
  printf 'No run of `%s` in the last 24h. It may be disabled (60 days of inactivity), have a broken `workflow_run.workflows` list, or be failing before it starts. Check https://github.com/%s/actions/workflows/%s and see runbooks/scheduled-workflow-failure.md. Canary run: %s/%s/actions/runs/%s\n' \
    "$ALERT_FILE" "$REPOSITORY" "$ALERT_FILE" "$GITHUB_SERVER_URL" "$REPOSITORY" "$GITHUB_RUN_ID"
