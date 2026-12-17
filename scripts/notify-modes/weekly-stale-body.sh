# shellcheck shell=bash
# shellcheck disable=SC2016  # literal backtick/markdown strings in single quotes, not variable expansion (the monolith's file-level disable, moved with the bodies)
# shellcheck disable=SC2154  # now, repo_root_notify and the mode's env contract vars are assigned by the dispatcher and notify_lib.sh before this file is sourced; shellcheck cannot see across the source boundary
# weekly-stale-body mode of workflow_failure_notify.sh, split one file per mode
# (issue #1077, the console-marketplace #1386 shape). SOURCED by the
# dispatcher in scripts/workflow_failure_notify.sh after
# scripts/notify-modes/notify_lib.sh: it must never be executed
# standalone. The body below moved verbatim from the monolith's
# `weekly-stale-body` case arm, and the contract docs moved with it.
# weekly-stale and weekly-stale-body modes use (to be called from a
# weekly-liveness step of .github/workflows/alert-canary.yml once that
# wiring lands — the same script-first, wiring-after two-half shape
# patrol-canary took): four workflows in this repository run on a
# weekly cron (codeql.yml Mon 04:00, scorecard.yml Mon 06:00, fuzz.yml
# Mon 08:00, actionlint.yml Mon 12:00), and the scheduled-workflow
# failure alert fires only on workflow_run *completed* events, so a
# weekly workflow that stops triggering entirely (disabled in the
# Actions UI, `schedule:` dropped in a refactor, or GitHub's 60-day
# scheduled-workflow inactivity auto-disable) produces zero events and
# zero signal anywhere — the alert workflow cannot see a run that never
# happened, and the canary's existing 24h liveness check watches only
# the alert workflow itself. A weekly period also means the loss is
# invisible for up to a week before a human could even suspect it, and
# the SLO table's "fraction of scheduled runs that succeed" is vacuous
# with no runs in the denominator.
#   REPOSITORY        - e.g. "kubestellar/homebrew-tap"
#   WEEKLY_FILE       - e.g. "codeql.yml" (the watched weekly workflow)
#   GH                - override the gh binary (used by tests)
#   PERIOD_HOURS      - the workflow's expected cron period in hours
#                       (default 168, one week; used by tests)
#   GRACE_HOURS       - slack on top of the period before a workflow
#                       counts as stale (default 60; a missed cron slot
#                       plus GitHub's schedule jitter should not file an
#                       issue, but two missed slots must)
# weekly-stale queries the newest run of WEEKLY_FILE of ANY event (a
# push/PR run refreshes the workflow's health signal the same way a
# scheduled run does; what the check catches is a workflow with no runs
# of any kind for period+grace, which is exactly the disabled/dead
# state) and prints a single verdict line:
#   verdict=fresh  age_hours=<A>  limit_hours=<P+G>  created_at=<ISO>
#   verdict=stale  age_hours=<A>  limit_hours=<P+G>  created_at=<ISO>
# A failed `gh run list` query is fatal (exit 1, diagnostic on stderr,
# never a verdict line) — the same failed-query-is-fatal policy
# canary-run-count established, so a dead query reds the future canary
# step instead of reading as a fresh workflow. A workflow with NO runs
# at all also prints verdict=stale with age_hours=unknown (never
# fresh); the workflow file may have been renamed or the query scope
# may be wrong, both of which an operator must look at, not swallow.
# weekly-stale-body prints the single-line alarm body for the stale
# case, carrying the weekly-cadence context (period + grace, the
# newest run's age, the workflows URL, the runbook link, and the canary
# run URL). The dedup half ahead of it reuses check-existing-issue
# verbatim with WORKFLOW_NAME="Open Issue on Scheduled Workflow
# Failure" — the same title the canary's existing alarm path files, so
# a weekly-staleness alarm dedups onto the same open issue rather than
# opening a second one, and an operator reading that issue sees both
# alarm classes in one thread.

  require WEEKLY_FILE
  require REPOSITORY
  require GITHUB_SERVER_URL
  require GITHUB_RUN_ID
  require AGE_HOURS
  require LIMIT_HOURS
  # SC2153: AGE_HOURS/LIMIT_HOURS are the step-supplied env vars the
  # workflow passes verbatim from the weekly-stale verdict line, not
  # the script-local lowercase age_hours/limit_hours.
  # shellcheck disable=SC2153
  printf 'No run of `%s` newer than its weekly cadence allows (newest run is %s hours old, limit %s; the scheduled-workflow failure alert fires only on runs that complete, so a workflow that stops triggering produces no events and no signal). It may be disabled (Actions UI, or the 60-day scheduled-workflow inactivity auto-disable), have lost its `schedule:` trigger in a refactor, or been renamed. Check https://github.com/%s/actions/workflows/%s and see runbooks/scheduled-workflow-failure.md. Canary run: %s/%s/actions/runs/%s\n' \
    "$WEEKLY_FILE" "$AGE_HOURS" "$LIMIT_HOURS" "$REPOSITORY" "$WEEKLY_FILE" "$GITHUB_SERVER_URL" "$REPOSITORY" "$GITHUB_RUN_ID"
