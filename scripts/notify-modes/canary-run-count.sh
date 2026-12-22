# shellcheck shell=bash
# shellcheck disable=SC2016  # literal backtick/markdown strings in single quotes, not variable expansion (the monolith's file-level disable, moved with the bodies)
# shellcheck disable=SC2154  # now, repo_root_notify and the mode's env contract vars are assigned by the dispatcher and notify_lib.sh before this file is sourced; shellcheck cannot see across the source boundary
# canary-run-count mode of workflow_failure_notify.sh, split one file per mode
# (issue #1077, the console-marketplace #1386 shape). SOURCED by the
# dispatcher in scripts/workflow_failure_notify.sh after
# scripts/notify-modes/notify_lib.sh: it must never be executed
# standalone. The body below moved verbatim from the monolith's
# `canary-run-count` case arm, and the contract docs moved with it.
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
# it with the same `sed -n 's/^run_count=//p'` shape. The count is the
# Actions API's server-computed `total_count` for the lookback window:
# the query hits `repos/<repo>/actions/workflows/<file>/runs` with the
# window passed server-side as the `created=<ISO>..*` range parameter
# (the same mechanism startup_failure_patrol.sh list-runs uses for its
# lookback, #846) and `per_page=1`, so the count is exact no matter how
# many runs the window holds — counting a fetched page instead (gh run
# list --limit 100, the pre-#899 shape, or #899's window-bounded page)
# can only produce `min(runs_in_window, 100)`, which read as exactly
# `100` while this repository's 24h window held 116+ runs. gh's stderr
# is kept off stdout (warnings pass through to this script's own stderr,
# where the workflow's log still shows them) so a successful-but-warned
# query cannot pollute the count line. A failed `gh api` query is
# fatal: exit 1 with a diagnostic on stderr, so a dead canary fails its
# job instead of falling into the COUNT-empty false alarm branch (see
# the inline-`gh` contract note in the case arm).

  require REPOSITORY
  require ALERT_FILE
  gh_bin="${GH:-gh}"
  window_hours="${WINDOW_HOURS:-24}"
  # A malformed WINDOW_HOURS must fail loudly (the stuck mode's
  # refusal shape): `date -u -d` fails, since_iso expands empty, and
  # the query goes out as created=..* - which the live API answers
  # with total_count 0 (it rejects the malformed range), so the
  # canary reads healthy over a window it never measured. '0' is the
  # same false all-clear (a zero-width window measures nothing).
  case "$window_hours" in
    ''|*[!0-9]*|0*)
      echo "workflow_failure_notify.sh: canary-run-count: WINDOW_HOURS must be a positive integer (got '${window_hours}')" >&2
      exit 1
      ;;
  esac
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
  # The count is the Actions API's own server-computed `total_count`
  # for the window, not a count of the runs gh happens to fetch: the
  # endpoint is queried directly (`gh api` on
  # actions/workflows/<file>/runs) with the lookback passed
  # server-side as the `created=<since>..*` range parameter (the same
  # mechanism startup_failure_patrol.sh list-runs uses for its
  # lookback, #846) and `per_page=1`, so one run body crosses the wire
  # while `.total_count` carries the exact in-window total. The first
  # fix for the #846 page-ceiling class here (#899) kept `gh run list
  # --limit 100` and only bounded the page to the window server-side,
  # which made the count `min(runs_in_window, 100)`: on 2026-12-08 the
  # watched workflow's 24h window held 116+ runs and the mode still
  # printed exactly `100` (verified live against this repository),
  # while the runbook and the pending CANARY_SUMMARY record's spec
  # taught that number as the measured window. Counting the fetched
  # page can only ever produce a page count; `total_count` is the
  # window count with no pagination loop and no client-side clock-skew
  # filter to keep in agreement with the server boundary (the window
  # is stated once, in the `created=` parameter).
  since_iso="$(date -u -d "${window_hours} hours ago" +%Y-%m-%dT%H:%M:%SZ)"
  if ! runs_json="$("$gh_bin" api \
    "repos/${REPOSITORY}/actions/workflows/${ALERT_FILE}/runs?created=${since_iso}..*&per_page=1" \
    --jq '.total_count' 2>"$gh_stderr")"; then
    echo "workflow_failure_notify.sh: canary-run-count: gh api failed for repo=${REPOSITORY} workflow=${ALERT_FILE}: $(cat "$gh_stderr")" >&2
    exit 1
  fi
  # gh warned but succeeded: keep the warning visible in the canary
  # job's log (stderr passes through untouched by command
  # substitution) while the stdout contract stays one clean line.
  if [ -s "$gh_stderr" ]; then
    cat "$gh_stderr" >&2
  fi
  printf 'run_count=%s\n' "$runs_json"
