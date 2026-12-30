# shellcheck shell=bash
# shellcheck disable=SC2016  # literal backtick/markdown strings in single quotes, not variable expansion, not command substitution
# shellcheck disable=SC2154  # now, repo_root_notify and the mode's env contract vars are assigned by the dispatcher and notify_lib.sh before this file is sourced; shellcheck cannot see across the source boundary
# canary-liveness-count mode of workflow_failure_notify.sh, split one
# file per mode (issue #1077, the console-marketplace #1386 shape).
# SOURCED by the dispatcher in scripts/workflow_failure_notify.sh after
# scripts/notify-modes/notify_lib.sh: it must never be executed
# standalone. The body is the patrol-canary-run-count mirror with the
# watched file bound to the canary itself (issue #1136): the alert
# workflow's workflow_run arm fires only when a canary run COMPLETES,
# so a canary that stops triggering entirely (disabled in the Actions
# UI, `schedule:` dropped in a refactor, GitHub's 60-day
# scheduled-workflow inactivity auto-disable) produces zero events and
# zero signal anywhere - and with it die all nine detector windows the
# canary carries (alert-liveness, alert-failure, patrol-liveness,
# weekly-stale, stuck-queued, event-caller, stranded-check,
# stuck-inprogress, cancelled-failure). The runbook's #926
# reverse-direction observer covers only a RED canary run; a canary
# that never runs reddens nothing and files nothing. This mode is the
# count half of the mirror observation that closes the loop: the
# startup-failure patrol (daily 08:13 UTC, a different scheduled
# workflow) reads the canary's 24h run count through the Actions API,
# exactly the shape the canary's own patrol-liveness step reads the
# patrol's - loop-free by construction (an Actions-API query triggers
# no workflow_run event, so neither workflow can re-trigger the
# other), the mutual-watch pair the #837 single-direction shape leaves
# open at its root.
# canary-liveness-count mode uses (to be called from a
# `Check alert canary ran in last 24h` step of
# .github/workflows/startup-failure-patrol.yml once that workflow half
# lands - the same script-first, wiring-after two-half shape
# patrol-canary-run-count took: script + tests first, wiring after):
#   REPOSITORY       - e.g. "kubestellar/homebrew-tap"
#   CANARY_FILE      - e.g. "alert-canary.yml" (the watched canary)
#   GH               - override the gh binary (used by tests)
#   WINDOW_HOURS     - lookback window in hours (default 24; used by
#                      tests)
# canary-liveness-count prints a single line `run_count=<N>` (N >= 0)
# on a successful query, the same `issue_number=<N>` /
# `run_count=<N>` line contract check-existing-issue and
# canary-run-count established, so the future workflow step can
# consume it with the same `COUNT=${COUNT#run_count=}` prefix-strip
# read. The count is the Actions API's server-computed `total_count`
# for the lookback window (the query hits
# `repos/<repo>/actions/workflows/<file>/runs` with the window passed
# server-side as the `created=<ISO>..*` range parameter and
# `per_page=1`), so the count is exact no matter how many runs the
# window holds - counting a fetched page instead can only produce
# `min(runs_in_window, <page limit>)`, the #846 page-ceiling class.
# A failed `gh api` query is fatal: exit 1 with a diagnostic on
# stderr, never a zero or empty count, so a dead query reds the
# future patrol step instead of reading as a quiet canary (the same
# failed-query-is-fatal policy canary-run-count carries).

  require REPOSITORY
  require CANARY_FILE
  gh_bin="${GH:-gh}"
  window_hours="${WINDOW_HOURS:-24}"
  # A malformed WINDOW_HOURS must fail loudly (the stuck mode's
  # refusal shape): `date -u -d` fails, since_iso expands empty, and
  # the query goes out as created=..* - which the live API answers
  # with total_count 0 (it rejects the malformed range), so the
  # liveness count reads healthy over a window it never measured.
  # '0' is the same false all-clear (a zero-width window measures
  # nothing).
  case "$window_hours" in
    ''|*[!0-9]*|0*)
      echo "workflow_failure_notify.sh: canary-liveness-count: WINDOW_HOURS must be a positive integer (got '${window_hours}')" >&2
      exit 1
      ;;
  esac
  gh_stderr="$(mktemp)"
  trap 'rm -f "$gh_stderr"' EXIT
  since_iso="$(date -u -d "${window_hours} hours ago" +%Y-%m-%dT%H:%M:%SZ)"
  if ! runs_json="$("$gh_bin" api \
    "repos/${REPOSITORY}/actions/workflows/${CANARY_FILE}/runs?created=${since_iso}..*&per_page=1" \
    --jq '.total_count' 2>"$gh_stderr")"; then
    echo "workflow_failure_notify.sh: canary-liveness-count: gh api failed for repo=${REPOSITORY} workflow=${CANARY_FILE}: $(cat "$gh_stderr")" >&2
    exit 1
  fi
  if [ -s "$gh_stderr" ]; then
    cat "$gh_stderr" >&2
  fi
  printf 'run_count=%s\n' "$runs_json"
