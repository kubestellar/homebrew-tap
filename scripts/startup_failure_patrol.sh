#!/usr/bin/env bash
# startup_failure_patrol.sh - the scheduled Actions-API patrol the
# Scheduled Workflow Failure Runbook's response step 4 proposes for the
# correlated `pull_request_target` `startup_failure` burst class
# (runbooks/scheduled-workflow-failure.md, incident-class section).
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
#   startup_failure_patrol.sh list-runs
#     Queries the Actions API for runs concluded `startup_failure` in
#     this repository, filters to the documented burst class (event
#     `pull_request_target`) and to the last LOOKBACK_HOURS hours
#     (default 26, slightly more than a day so a daily patrol never
#     misses a burst that straddles two patrol runs), and prints one TSV
#     line per run: `<run-id>\t<workflow-name>\t<created-at>\t<branch>`.
#     Prints nothing (exit 0) when the window is clean.
#   startup_failure_patrol.sh patrol-body
#     Renders the markdown body for the burst issue from the TSV on
#     stdin (the output of list-runs): the lookback window, the run
#     count, the run table, and the runbook link. Used for both the
#     new-issue and the comment-on-existing paths, like
#     workflow_failure_notify.sh's comment-body/issue-body.
#   startup_failure_patrol.sh patrol-summary
#     Emits the single-line, machine-readable outcome record for the
#     patrol run itself: `PATROL_SUMMARY: {status,run_count,
#     lookback_hours,action}` via scripts/lib_emit_summary.sh (the
#     shared bash owner of the `*: {json}` CI summary wire contract),
#     plus the generic $GITHUB_STEP_SUMMARY table when that variable
#     is set. Called from the workflow's final `if: always()` step
#     (after the list, check, comment and issue steps) so the record
#     appears on every exit path and can report what the workflow did -
#     the same every-sibling-emits-one convention fuzz_summary.sh,
#     brew_ci_summary.sh, unittest_summary.sh and jscpd-ratchet.mjs
#     established (#544, #730, #726, #735, #811, #829). The patrol is
#     the only detector for the burst class, so its own outcome record
#     is the one place a silently skipped or failing patrol would
#     otherwise leave nothing grep-able behind.
#
# Required env vars:
#   REPOSITORY        - e.g. "kubestellar/homebrew-tap" (list-runs,
#                       patrol-body, patrol-summary)
#   PATROL_STATUS     - patrol-summary only: "pass" (query succeeded,
#                       zero runs in the window - a clean window, the
#                       vocabulary unittest_summary.sh's status field
#                       established), "burst" (query succeeded, one or
#                       more runs - the patrol detected its class, the
#                       record's ❌ icon marks the incident, not a
#                       patrol failure), or "query_error" (the list
#                       step's query failed; run_count is unknown,
#                       never zero - a dead query must not read as a
#                       clean window)
#   RUN_COUNT         - patrol-summary only: the list step's
#                       run_count output (0 for a clean window; for
#                       query_error pass the literal "unknown" so the
#                       record cannot be mistaken for a clean zero)
# Optional:
#   LOOKBACK_HOURS    - lookback window for list-runs / window line in
#                       the body / lookback_hours field in the summary
#                       (default 26)
#   PATROL_ACTION     - patrol-summary only: what the workflow did
#                       about the window ("none" for a clean window,
#                       "issue" or "comment" when a burst issue was
#                       filed or commented on, "skipped" when a later
#                       step was skipped after a query error); defaults
#                       to "unknown"
#   GH                - override the gh binary (used by tests)
#   NOW               - override the timestamp line (used by tests)
#   PATROL_RUN_URL    - link to the patrol run itself, appended to the
#                       body when set (used by the workflow)
#
# list-runs exit status: 0 on a successful query whether or not any runs
# were found (an empty window is a clean window, not a failure), 1 on a
# failed query so a dead patrol never reports a false all-clear.
# patrol-body exit status: 0 on success, 1 on missing env var.
# patrol-summary exit status: 0 when PATROL_STATUS is "pass" or
# "burst", 1 on "query_error" or any other value, so a step wired with
# `if: always()` still surfaces the query failure through the job
# conclusion.
#
# Stdout-only structured output: no exporter, metrics backend, or
# off-box data flow is added.

# shellcheck disable=SC2016  # literal backtick/markdown strings in single quotes, not variable expansion
set -uo pipefail

mode="${1:-}"
now="${NOW:-$(date -u '+%Y-%m-%d %H:%M UTC')}"
lookback_hours="${LOOKBACK_HOURS:-26}"

require() {
  local var_name="$1"
  if [ -z "${!var_name:-}" ]; then
    echo "startup_failure_patrol.sh: missing required env var $var_name" >&2
    exit 1
  fi
}

# md_escape_field <string> - render <string> as inert markdown table-cell
# content (#836). The patrol body interpolates Actions-API fields into a
# GitHub issue; the run's head_branch comes from a pull request's source
# branch, which an outside PR author chooses freely (Git ref-name rules
# still allow backticks, pipes, brackets, <, > and &), and the workflow
# name is repo-maintained but untrusted input all the same. Unescaped,
# a branch name like `ev`il|[b](https://evil.example/x)` breaks out of
# the inline-code span, splits the table row and plants a live link in
# an auto-filed issue an on-call maintainer reads mid-incident.
#
# Escapes: & < > ` [ ] as HTML entities (they render as literal
# characters on GitHub, so the reader still sees the original branch
# name), and | as \| so a cell cannot break the table layout - the same
# rule lib_emit_summary.sh's step-table applies to its values. sed is
# used rather than bash ${var//pat/repl}: a literal & in a pattern
# replacement is special under bash 5.2's patsub_replacement (it reuses
# the matched text), and the entity replacements all contain &.
md_escape_field() {
  printf '%s' "$1" | sed \
    -e 's/&/\&amp;/g' \
    -e 's/</\&lt;/g' \
    -e 's/>/\&gt;/g' \
    -e 's/`/\&#96;/g' \
    -e 's/\[/\&#91;/g' \
    -e 's/\]/\&#93;/g' \
    -e 's/|/\\|/g'
}

# Sourced lazily (only the patrol-summary mode needs it) so the other
# modes keep working unchanged in fixture trees where a test copies
# this script without scripts/lib_emit_summary.sh - the same
# standalone-fixture discipline test_startup_failure_patrol.sh's
# stub-driven cases already rely on.
emit_summary_lib="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/lib_emit_summary.sh"

case "$mode" in
  list-runs)
    require REPOSITORY
    gh_bin="${GH:-gh}"
    # Window and paging design (#846):
    #   - the lookback window is ALSO passed server-side as the Actions
    #     runs API's `created=<since>..*` parameter, so a page is bounded
    #     to the window by the API rather than by the newest-first
    #     ordering that a single page happens to have;
    #   - pages are fetched until one returns fewer than PER_PAGE raw
    #     runs (that partial page is the last; the raw count is the
    #     page's total startup_failure runs BEFORE the pull_request_
    #     target filter, see the marker comment below), with a sanity
    #     cap of MAX_PAGES so a pathological result set cannot loop a
    #     scheduled job forever. The 2026-12-04/05 burst put 107
    #     in-window runs in this repository alone: a single per_page=100
    #     page silently truncated the window by exactly the runs that
    #     mattered (the oldest ones, which establish burst duration).
    # No quotes around the command substitution, and 2>&1 inside it so a
    # failed query's error text is captured in runs_json (the same
    # swallow-into-variable contract as workflow_failure_notify.sh's
    # failed-jobs mode, except here a failure is fatal: the patrol must
    # not report a false all-clear).
    PER_PAGE=100
    MAX_PAGES=10
    since_iso="$(date -u -d "${lookback_hours} hours ago" '+%Y-%m-%dT%H:%M:%SZ')"
    runs_json=""
    page=1
    while [ "$page" -le "$MAX_PAGES" ]; do
      page_json=""
      # The page-raw run count is emitted on the first TSV line as
      # `# page_runs <n>` so the stop condition compares like with like:
      # the page's total startup_failure runs, not the subset that
      # survives the pull_request_target filter. During the
      # 2026-12-04/05 burst, mixed-event pages (startup_failure runs
      # triggered by schedule/push alongside the pull_request_target
      # ones) are the expected case: filtering first and comparing
      # against per_page reads any such full page as partial and stops
      # pagination early, silently re-truncating the window #846 opened
      # up, oldest runs first.
      if ! page_json="$("$gh_bin" api \
        "repos/${REPOSITORY}/actions/runs?status=startup_failure&created=${since_iso}..*&per_page=${PER_PAGE}&page=${page}" \
        --jq '.workflow_runs
              | (. | length | "# page_runs " + tostring),
                (map(select(.event == "pull_request_target"))
                | map([(.id | tostring), .name, .created_at, .head_branch // ""] | @tsv)
                | .[])' 2>&1)"; then
        echo "startup_failure_patrol.sh: list-runs: gh api failed for repo=${REPOSITORY} page=${page}: ${page_json}" >&2
        exit 1
      fi
      # Strip the marker line from the page before appending: it is
      # pagination bookkeeping, not a run.
      page_runs="$(printf '%s\n' "$page_json" | sed -n 's/^# page_runs //p')"
      runs_json="${runs_json}$(printf '%s\n' "$page_json" | grep -v '^# page_runs ')
"
      # A page that came back short is the last page: the API has no
      # more matching runs. The raw page count (all startup_failure
      # runs the API returned, before the event filter) is compared
      # against PER_PAGE so a mixed-event full page still pages on.
      if [ "${page_runs:-0}" -lt "$PER_PAGE" ]; then
        break
      fi
      page=$((page + 1))
    done
    # Filter to the lookback window in a second pass rather than relying
    # on the server-side `created=` filter alone: LOOKBACK_HOURS must
    # stay overridable by tests without their fixtures caring about it,
    # the window math is easier to audit as one datediff loop than as a
    # jq expression, and the client-side filter is defense-in-depth
    # against any clock skew between the runner and the API's created
    # timestamps.
    since_epoch="$(date -u -d "${lookback_hours} hours ago" +%s)"
    while IFS="$(printf '\t')" read -r run_id wf_name created_at branch; do
      [ -n "$run_id" ] || continue
      created_epoch="$(date -u -d "$created_at" +%s 2>/dev/null)" || continue
      if [ "$created_epoch" -ge "$since_epoch" ]; then
        printf '%s\t%s\t%s\t%s\n' "$run_id" "$wf_name" "$created_at" "$branch"
      fi
    done <<EOF2
$runs_json
EOF2
    ;;
  patrol-body)
    require REPOSITORY
    printf '## pull_request_target startup_failure burst\n\n'
    printf 'The scheduled Actions-API patrol found `pull_request_target` workflow runs that concluded `startup_failure` in the last %s hours.\n\n' "$lookback_hours"
    printf '| Detail | Value |\n'
    printf '|--------|-------|\n'
    printf '| **Repository** | `%s` |\n' "$REPOSITORY"
    printf '| **Detected** | %s |\n' "$now"
    if [ -n "${PATROL_RUN_URL:-}" ]; then
      printf '| **Patrol run** | %s |\n' "$PATROL_RUN_URL"
    fi
    printf '\n'
    run_count=0
    branch_summary=""
    while IFS="$(printf '\t')" read -r run_id wf_name created_at branch; do
      [ -n "$run_id" ] || continue
      if [ "$run_count" -eq 0 ]; then
        printf '| Run | Workflow | Created | Branch |\n'
        printf '|-----|----------|---------|--------|\n'
      fi
      # wf_name and branch are escaped (#836): both can carry markdown
      # metacharacters, and branch is attacker-chosen via a PR source
      # branch. run_id and created_at come from the API and are inert.
      printf '| [%s](https://github.com/%s/actions/runs/%s) | %s | %s | `%s` |\n' \
        "$run_id" "$REPOSITORY" "$run_id" "$(md_escape_field "$wf_name")" \
        "$created_at" "$(md_escape_field "$branch")"
      run_count=$((run_count + 1))
      if ! printf '%s\n' "$branch_summary" | grep -qxF "$branch"; then
        branch_summary="${branch_summary}${branch}
"
      fi
    done
    branch_count="$(printf '%s' "$branch_summary" | grep -c .)"
    printf '\n**%s run(s) across %s branch(es).**\n\n' \
      "$run_count" "$branch_count"
    printf 'Follow the [incident-class section of the Scheduled Workflow Failure runbook](https://github.com/%s/blob/main/runbooks/scheduled-workflow-failure.md#incident-class-correlated-startup_failure-bursts-on-pull_request_target-workflows): verify the burst signature, corroborate against sibling repositories before assuming a repo-local cause, and do not change any `.github/workflows/` file in response to a sibling-correlated burst.\n\n' "$REPOSITORY"
    printf -- '---\n'
    printf '*This issue was automatically created by the startup-failure patrol workflow.*\n'
    ;;
  patrol-summary)
    require REPOSITORY
    require PATROL_STATUS
    require RUN_COUNT
    # shellcheck source=scripts/lib_emit_summary.sh
    . "$emit_summary_lib"
    # run_count keeps its caller-given form: 0 for a clean window, N for
    # a burst, or the literal "unknown" after a failed query. Forcing
    # every value through :str keeps "unknown" from being read as a
    # clean zero by anything parsing the record numerically, and keeps a
    # numeric count textual so 0-vs-unknown stays distinguishable in the
    # fixed key order below.
    # shellcheck disable=SC2153  # RUN_COUNT is a caller-supplied env var, not a misspelling of the run_count key below it
    emit_ci_summary PATROL_SUMMARY \
      status:str="${PATROL_STATUS}" \
      run_count:str="${RUN_COUNT}" \
      lookback_hours="$lookback_hours" \
      action:str="${PATROL_ACTION:-unknown}"
    # A query_error (or an unexpected status value) must not read as a
    # passing patrol: the record is emitted first (so the failure is
    # still grep-able), then the exit status carries it to the job
    # conclusion for an if: always() step.
    if [ "$PATROL_STATUS" != "pass" ] && [ "$PATROL_STATUS" != "burst" ]; then
      exit 1
    fi
    ;;
  *)
    echo "startup_failure_patrol.sh: unknown mode '$mode' (expected list-runs|patrol-body|patrol-summary)" >&2
    exit 1
    ;;
esac
