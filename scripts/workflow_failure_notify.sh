#!/usr/bin/env bash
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
#   workflow_failure_notify.sh canary-summary
#   workflow_failure_notify.sh patrol-canary-run-count
#   workflow_failure_notify.sh patrol-canary-body
#
# Required env vars (mirroring the workflow_run event context):
#   WORKFLOW_NAME   - e.g. "Fuzzing"
#   RUN_ID          - e.g. "123456789"
#   RUN_URL         - e.g. "https://github.com/.../actions/runs/123456789"
# issue-body also uses:
#   WORKFLOW_FILE   - e.g. ".github/workflows/fuzz.yml"
# Optional for comment-body / issue-body:
#   FAILED_JOBS     - comma-joined failed job names; omitted row if unset/empty.
#   NOW             - override the timestamp line (used by tests); defaults
#                     to the current UTC time.
#
# failed-jobs mode uses (called by the single `Fetch failed jobs` step in
# .github/workflows/scheduled-workflow-failure-issue.yml, which previously
# inlined the same `gh run view … --jq …` snippet twice):
#   REPOSITORY      - e.g. "kubestellar/homebrew-tap"
#   RUN_ID          - e.g. "123456789"
# failed-jobs prints the comma-joined names of jobs whose conclusion is
# "failure" for that run, or the empty string if `gh run view` errors
# (matching the `2>/dev/null || echo ""` swallow-on-error contract the
# workflow already relies on so the follow-up step is not blocked).
#
# check-existing-issue mode uses (called by the `Check for existing open
# issue` step in .github/workflows/scheduled-workflow-failure-issue.yml,
# which previously inlined the same `gh issue list … --jq …` dedup
# snippet untested):
#   REPOSITORY      - e.g. "kubestellar/homebrew-tap"
#   WORKFLOW_NAME   - e.g. "Fuzzing"
# check-existing-issue prints two lines, mirroring the step's
# $GITHUB_OUTPUT contract:
#   exists=true|false
#   issue_number=<N>        (second line only when exists=true)
# It searches open issues labeled "workflow-failure" whose title is
# exactly "Workflow failure: <WORKFLOW_NAME>" (the `--search` full-text
# query narrows the candidate set; the `select(.title == …)` jq filter
# then enforces an exact match so a workflow name that is a substring of
# another, e.g. "CodeQL" vs. "CodeQL Analysis", cannot dedup onto the
# wrong issue).
#
# canary-run-count mode uses (called by the same
# .github/workflows/alert-canary.yml step as canary-body, after its own
# `gh run list` query, so the query lives in one tested place instead of
# inline in the workflow — the same extraction this script already did
# for the alert workflow's dedup/failed-jobs snippets):
#   REPOSITORY      - e.g. "kubestellar/homebrew-tap"
#   ALERT_FILE      - e.g. "scheduled-workflow-failure-issue.yml"
#   GH              - override the gh binary (used by tests)
#   WINDOW_HOURS    - lookback window in hours (default 24; used by tests)
# canary-run-count prints a single line `run_count=<N>` (N >= 0) on a
# successful query, mirroring the `issue_number=<N>` line contract
# check-existing-issue already established, so the workflow can consume
# it with the same `sed -n 's/^run_count=//p'` shape. gh's stderr is
# kept off stdout (warnings pass through to this script's own stderr,
# where the workflow's log still shows them) so a successful-but-warned
# query cannot pollute the count line. A failed `gh run list` query is
# fatal: exit 1 with a diagnostic on stderr, so a dead canary fails its
# job instead of falling into the COUNT-empty false alarm branch (see
# the inline-`gh` contract note in the case arm).
#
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
#
# canary-summary mode uses (to be called from an `if: always()` step of
# .github/workflows/alert-canary.yml once the workflow half lands, the
# same two-half shape the patrol's PATROL_SUMMARY record took — #839
# script half / #855 wiring):
#   REPOSITORY        - e.g. "kubestellar/homebrew-tap"
#   ALERT_FILE        - e.g. "scheduled-workflow-failure-issue.yml"
#   CANARY_STATUS     - the canary's outcome vocabulary, mirroring
#                       PATROL_STATUS: "pass" (query succeeded, the
#                       alert workflow ran in the window), "stale" (query
#                       succeeded, zero runs — the canary's alarm
#                       condition, the detected state this record
#                       exists to make grep-able), or "query_error" (the
#                       canary-run-count query failed; run_count is
#                       unknown, never zero)
#   RUN_COUNT         - the canary-run-count step's count (0 for a stale
#                       window; for query_error pass the literal
#                       "unknown" so the record cannot be mistaken for
#                       a clean zero)
# Optional:
#   WINDOW_HOURS      - the window the count was measured over (default
#                       24, matching canary-run-count's own default)
#   CANARY_ACTION     - what the canary did about the window ("none"
#                       for a pass, "comment" or "issue" when it filed
#                       or commented on the workflow-failure alarm,
#                       "skipped" when the alarm steps were skipped
#                       after a query error); defaults to "unknown"
# canary-summary prints a single `CANARY_SUMMARY:
# {status,run_count,window_hours,action}` line via
# scripts/lib_emit_summary.sh (the shared bash owner of the
# `'<PREFIX>: {json}'` CI summary wire contract), plus the generic
# $GITHUB_STEP_SUMMARY table when that variable is set — the
# every-sibling-emits-one convention fuzz_summary.sh, brew_ci_summary.sh,
# unittest_summary.sh, jscpd-ratchet.mjs and startup_failure_patrol.sh's
# patrol-summary established (#544, #730, #726, #735, #811, #829, #839).
# The canary is the alerting layer's own watchdog — the one workflow in
# this repository whose scheduled green run otherwise leaves nothing
# grep-able behind (its job log today shows only the run-count echo and
# the Actions step name), so a clean window, a detected stale alert
# workflow, and a dead query are indistinguishable from the log alone.
#
# Exit status: 0 on success (including failed-jobs' swallow-on-error
# case), 1 on missing mode or missing required env var. canary-summary
# exits 0 when CANARY_STATUS is "pass" or "stale" and 1 on
# "query_error" or any other value, so a step wired with `if: always()`
# still surfaces the query failure through the job conclusion — the
# same contract patrol-summary established for the patrol's own record.
#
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
# contract and the same failed-query-is-fatal policy as canary-run-count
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

# shellcheck disable=SC2016  # literal backtick/markdown strings in single quotes, not variable expansion
set -uo pipefail

repo_root_notify="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
# shellcheck source=scripts/lib_emit_summary.sh
. "$repo_root_notify/scripts/lib_emit_summary.sh"

mode="${1:-}"
now="${NOW:-$(date -u '+%Y-%m-%d %H:%M UTC')}"

require() {
  local var_name="$1"
  if [ -z "${!var_name:-}" ]; then
    echo "workflow_failure_notify.sh: missing required env var $var_name" >&2
    exit 1
  fi
}

case "$mode" in
  comment-body)
    require WORKFLOW_NAME
    require RUN_ID
    require RUN_URL
    # WORKFLOW_NAME and FAILED_JOBS are escaped (#847): both can carry
    # markdown metacharacters (a workflow `name:` key and an Actions job
    # name permit backticks, pipes, brackets, & and angle brackets), and
    # this body feeds the same auto-filed workflow-failure issues the
    # patrol's #836 fix protects. RUN_ID/RUN_URL come from the API and
    # are inert.
    printf '**Still failing** — `%s` failed again.\n\n' "$(md_escape_field "$WORKFLOW_NAME")"
    printf -- '- **Run:** [#%s](%s)\n' "$RUN_ID" "$RUN_URL"
    printf -- '- **Time:** %s\n' "$now"
    if [ -n "${FAILED_JOBS:-}" ]; then
      printf -- '- **Failed jobs:** `%s`\n' "$(md_escape_field "$FAILED_JOBS")"
    fi
    ;;
  issue-body)
    require WORKFLOW_NAME
    require RUN_ID
    require RUN_URL
    require WORKFLOW_FILE
    # Same escaping rule as comment-body (#847); WORKFLOW_FILE comes
    # from the Actions API's run path and is repo-maintained like the
    # other two fields.
    printf '## Workflow Failure\n\n'
    printf 'The **%s** workflow failed.\n\n' "$(md_escape_field "$WORKFLOW_NAME")"
    printf '| Detail | Value |\n'
    printf '|--------|-------|\n'
    printf '| **Workflow** | `%s` |\n' "$(md_escape_field "$WORKFLOW_NAME")"
    printf '| **Run** | [#%s](%s) |\n' "$RUN_ID" "$RUN_URL"
    printf '| **File** | `%s` |\n' "$(md_escape_field "$WORKFLOW_FILE")"
    printf '| **Time** | %s |\n' "$now"
    if [ -n "${FAILED_JOBS:-}" ]; then
      printf '| **Failed jobs** | `%s` |\n' "$(md_escape_field "$FAILED_JOBS")"
    fi
    printf '\n### Next Steps\n'
    printf '1. Check the [failed run](%s) for error details\n' "$RUN_URL"
    printf '2. Follow the [Scheduled Workflow Failure runbook](https://github.com/kubestellar/homebrew-tap/blob/main/runbooks/scheduled-workflow-failure.md)\n'
    printf '3. Fix the underlying issue\n'
    printf '4. **Do not close** this issue until the workflow passes on `main`\n\n'
    printf -- '---\n'
    printf '*This issue was automatically created by the scheduled workflow failure monitor.*\n'
    ;;
  failed-jobs)
    require REPOSITORY
    require RUN_ID
    # Preserve the contract of the snippet formerly inlined (twice,
    # byte-identically) in scheduled-workflow-failure-issue.yml's
    # `Fetch failed jobs for comment` / `Fetch failed job details` steps:
    # swallow any `gh run view` failure to an empty string so the calling
    # workflow step keeps its exit-0 contract and downstream steps still run.
    #
    # Unlike the snippet it replaced, a `gh` failure is still logged (to
    # this script's own stderr, which the calling workflow step does not
    # redirect) instead of being fully discarded via `2>/dev/null`. Before
    # this, a `gh run view` failure here (auth hiccup, rate limit, API
    # outage) left no trace at all: the comment/issue body would just
    # silently omit the "Failed jobs" row with nothing in the CI log
    # explaining why.
    if ! jobs_output=$(gh run view "$RUN_ID" \
      --repo "$REPOSITORY" \
      --json jobs \
      --jq '[.jobs[] | select(.conclusion == "failure") | .name] | join(", ")' \
      2>&1); then
      echo "workflow_failure_notify.sh: failed-jobs: gh run view failed for repo=$REPOSITORY run=$RUN_ID: ${jobs_output}" >&2
      echo ""
    else
      printf '%s\n' "$jobs_output"
    fi
    ;;
  check-existing-issue)
    require REPOSITORY
    require WORKFLOW_NAME
    search_title="Workflow failure: ${WORKFLOW_NAME}"
    export SEARCH_TITLE="$search_title"
    existing=$(gh issue list \
      --repo "$REPOSITORY" \
      --state open \
      --label "workflow-failure" \
      --search "in:title \"${search_title}\"" \
      --json number,title \
      --jq '.[] | select(.title == env.SEARCH_TITLE) | .number' \
    )
    if [ -n "$existing" ]; then
      printf 'exists=true\n'
      printf 'issue_number=%s\n' "$existing"
    else
      printf 'exists=false\n'
    fi
    ;;
  canary-run-count)
    require REPOSITORY
    require ALERT_FILE
    gh_bin="${GH:-gh}"
    window_hours="${WINDOW_HOURS:-24}"
    # Same capture-into-variable contract as startup_failure_patrol.sh's
    # list-runs (and the opposite swallow policy from failed-jobs above):
    # a failed query is FATAL here, because the workflow's inline
    # `[ "$COUNT" -gt 0 ]` guard treats an empty COUNT as "no runs" and
    # falls into the false-alarm branch (files a workflow-failure issue
    # for a healthy alert workflow) rather than failing the canary job.
    # With the query delegated here, the workflow can key its exit path
    # on this mode's own exit status instead of on an empty variable.
    #
    # Unlike list-runs, gh's stderr is redirected to a scratch file
    # instead of into runs_json: this mode must print a single
    # `run_count=<N>` line on stdout even when gh exits 0 but warns on
    # stderr (rate-limit notices, deprecation warnings). Merging stderr
    # into the captured stdout made runs_json multi-line, so printf
    # emitted `run_count=gh: warning ...` plus a second count line; the
    # workflow's `COUNT=${COUNT#run_count=}` strip then left a
    # multi-line value for the `-gt 0` guard, which bash rejects with
    # "integer expression expected" — landing in the false-alarm branch
    # (a workflow-failure issue for a healthy alert workflow) with the
    # step's exit status lost. Keeping the streams separate also means
    # the diagnostic below shows exactly gh's error text, not the count
    # plus the warning interleaved. The scratch file is removed by the
    # EXIT trap, so no cleanup on the success path is needed.
    gh_stderr="$(mktemp)"
    trap 'rm -f "$gh_stderr"' EXIT
    if ! runs_json="$("$gh_bin" run list \
      --repo "$REPOSITORY" \
      --workflow "$ALERT_FILE" \
      --limit 100 \
      --json createdAt \
      --jq "[.[] | select(.createdAt >= \"$(date -u -d "${window_hours} hours ago" +%Y-%m-%dT%H:%M:%SZ)\")] | length" 2>"$gh_stderr")"; then
      echo "workflow_failure_notify.sh: canary-run-count: gh run list failed for repo=${REPOSITORY} workflow=${ALERT_FILE}: $(cat "$gh_stderr")" >&2
      exit 1
    fi
    # gh warned but succeeded: keep the warning visible in the canary
    # job's log (stderr passes through untouched by command
    # substitution) while the stdout contract stays one clean line.
    if [ -s "$gh_stderr" ]; then
      cat "$gh_stderr" >&2
    fi
    printf 'run_count=%s\n' "$runs_json"
    ;;
  canary-body)
    require ALERT_FILE
    require REPOSITORY
    require GITHUB_SERVER_URL
    require GITHUB_RUN_ID
    printf 'No run of `%s` in the last 24h. It may be disabled (60 days of inactivity), have a broken `workflow_run.workflows` list, or be failing before it starts. Check https://github.com/%s/actions/workflows/%s and see runbooks/scheduled-workflow-failure.md. Canary run: %s/%s/actions/runs/%s\n' \
      "$ALERT_FILE" "$REPOSITORY" "$ALERT_FILE" "$GITHUB_SERVER_URL" "$REPOSITORY" "$GITHUB_RUN_ID"
    ;;
  patrol-canary-run-count)
    # Mirror of canary-run-count with the watched file bound to the
    # patrol (#837): every comment there about the false-alarm branch
    # and the single-line contract applies verbatim here.
    require REPOSITORY
    require PATROL_FILE
    gh_bin="${GH:-gh}"
    window_hours="${WINDOW_HOURS:-24}"
    gh_stderr="$(mktemp)"
    trap 'rm -f "$gh_stderr"' EXIT
    if ! runs_json="$("$gh_bin" run list \
      --repo "$REPOSITORY" \
      --workflow "$PATROL_FILE" \
      --limit 100 \
      --json createdAt \
      --jq "[.[] | select(.createdAt >= \"$(date -u -d "${window_hours} hours ago" +%Y-%m-%dT%H:%M:%SZ)\")] | length" 2>"$gh_stderr")"; then
      echo "workflow_failure_notify.sh: patrol-canary-run-count: gh run list failed for repo=${REPOSITORY} workflow=${PATROL_FILE}: $(cat "$gh_stderr")" >&2
      exit 1
    fi
    if [ -s "$gh_stderr" ]; then
      cat "$gh_stderr" >&2
    fi
    printf 'run_count=%s\n' "$runs_json"
    ;;
  patrol-canary-body)
    require PATROL_FILE
    require REPOSITORY
    require GITHUB_SERVER_URL
    require GITHUB_RUN_ID
    printf 'No run of `%s` in the last 24h, so the `pull_request_target` `startup_failure` burst class is unwatched — the patrol is the only detector for it. It may be disabled (60 days of inactivity), have a broken schedule trigger, or never have been dispatched. Check https://github.com/%s/actions/workflows/%s and see runbooks/scheduled-workflow-failure.md. Canary run: %s/%s/actions/runs/%s\n' \
      "$PATROL_FILE" "$REPOSITORY" "$PATROL_FILE" "$GITHUB_SERVER_URL" "$REPOSITORY" "$GITHUB_RUN_ID"
    ;;
  canary-summary)
    require REPOSITORY
    require ALERT_FILE
    require CANARY_STATUS
    require RUN_COUNT
    # run_count keeps its caller-given form: 0 for a stale window, N for
    # a healthy one, or the literal "unknown" after a failed query.
    # Forcing every value through :str keeps "unknown" from being read
    # as a clean zero by anything parsing the record numerically, and
    # keeps a numeric count textual so 0-vs-unknown stays
    # distinguishable in the fixed key order below — the same rule
    # patrol-summary's RUN_COUNT carries (startup_failure_patrol.sh).
    emit_ci_summary CANARY_SUMMARY \
      status:str="${CANARY_STATUS}" \
      run_count:str="${RUN_COUNT}" \
      window_hours="${WINDOW_HOURS:-24}" \
      action:str="${CANARY_ACTION:-unknown}"
    # A query_error (or an unexpected status value) must not read as a
    # passing canary: the record is emitted first (so the failure is
    # still grep-able), then the exit status carries it to the job
    # conclusion for an if: always() step.
    if [ "$CANARY_STATUS" != "pass" ] && [ "$CANARY_STATUS" != "stale" ]; then
      exit 1
    fi
    ;;
  *)
    echo "workflow_failure_notify.sh: unknown mode '$mode' (expected comment-body|issue-body|failed-jobs|check-existing-issue|canary-run-count|canary-body|canary-summary|patrol-canary-run-count|patrol-canary-body)" >&2
    exit 1
    ;;
esac
