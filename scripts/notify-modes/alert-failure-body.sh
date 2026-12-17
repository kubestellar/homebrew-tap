# shellcheck shell=bash
# shellcheck disable=SC2016  # literal backtick/markdown strings in single quotes, not variable expansion (the monolith's file-level disable, moved with the bodies)
# shellcheck disable=SC2154  # now, repo_root_notify and the mode's env contract vars are assigned by the dispatcher and notify_lib.sh before this file is sourced; shellcheck cannot see across the source boundary
# alert-failure-body mode of workflow_failure_notify.sh, split one file per mode
# (issue #1077, the console-marketplace #1386 shape). SOURCED by the
# dispatcher in scripts/workflow_failure_notify.sh after
# scripts/notify-modes/notify_lib.sh: it must never be executed
# standalone. The body below moved verbatim from the monolith's
# `alert-failure-body` case arm, and the contract docs moved with it.
# alert-failure-body mode uses (called by the same health step's
# alarm branch):
#   ALERT_FILE          - e.g. "scheduled-workflow-failure-issue.yml"
#   REPOSITORY          - e.g. "kubestellar/homebrew-tap"
#   GITHUB_SERVER_URL   - e.g. "https://github.com"
#   GITHUB_RUN_ID       - the canary's own run id
#   FAILURE_COUNT       - the count mode's failure_count value
#   STARTUP_FAILURE_COUNT - the count mode's startup_failure_count value
# alert-failure-body prints the single-line issue/comment body used
# when the alert workflow's own runs are failing (running but
# concluding failure) - the job-level failure-mode wording, never the
# never-runs modes canary-body names, because the liveness step
# counted these runs and a trigger hunt is provably the wrong
# response. The dedup check ahead of it reuses the existing
# check-existing-issue mode verbatim with WORKFLOW_NAME="Open Issue
# on Scheduled Workflow Failure", the same title the canary's
# liveness alarm files, so a failing alert and a dead alert share one
# tracker instead of opening a second one.

  # The alarm body for the health mode (the mirror of canary-body's
  # never-runs alarm): the wording a RUNNING-but-FAILING alert
  # needs, never the never-runs modes canary-body names - pointing
  # an operator at a disabled workflow or a broken trigger list
  # when the liveness step counted these runs sends them hunting
  # for a trigger that is provably alive. The job-level failure
  # modes are the ones this repository has lived: a step failing
  # after the gate selected a failing source run (#447's missing
  # checkout, the 12-run Sept 15/16 burst), the dedup query's
  # by-design exit 1, and the `gh issue create` call itself.
  require ALERT_FILE
  require REPOSITORY
  require GITHUB_SERVER_URL
  require GITHUB_RUN_ID
  require FAILURE_COUNT
  require STARTUP_FAILURE_COUNT
  # SC2153: FAILURE_COUNT/STARTUP_FAILURE_COUNT are the step-supplied
  # env vars the health step exports from the count mode's output
  # lines, not the script-local lowercase failure_count/
  # startup_failure_count.
  # shellcheck disable=SC2153
  printf 'The alert workflow `%s` is RUNNING but FAILING: %s run(s) concluded `failure` and %s `startup_failure` in its own window. The canary counted these runs (the trigger is alive), so do not hunt a disabled workflow or a broken trigger list: the alert ran, its gate selected a failing source run, and its own steps died - check the newest failed run at https://github.com/%s/actions/workflows/%s for the failing step (this repository has lived the missing-checkout shape, #447). Every watched workflow is unalerted while the alert itself fails. See runbooks/scheduled-workflow-failure.md. Canary run: %s/%s/actions/runs/%s\n' \
    "$ALERT_FILE" "$FAILURE_COUNT" "$STARTUP_FAILURE_COUNT" "$REPOSITORY" "$ALERT_FILE" "$GITHUB_SERVER_URL" "$REPOSITORY" "$GITHUB_RUN_ID"
