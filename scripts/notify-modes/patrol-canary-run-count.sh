# shellcheck shell=bash
# shellcheck disable=SC2016  # literal backtick/markdown strings in single quotes, not variable expansion (the monolith's file-level disable, moved with the bodies)
# shellcheck disable=SC2154  # now, repo_root_notify and the mode's env contract vars are assigned by the dispatcher and notify_lib.sh before this file is sourced; shellcheck cannot see across the source boundary
# patrol-canary-run-count mode of workflow_failure_notify.sh, split one file per mode
# (issue #1077, the console-marketplace #1386 shape). SOURCED by the
# dispatcher in scripts/workflow_failure_notify.sh after
# scripts/notify-modes/notify_lib.sh: it must never be executed
# standalone. The body below moved verbatim from the monolith's
# `patrol-canary-run-count` case arm, and the contract docs moved with it.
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

  # Mirror of canary-run-count with the watched file bound to the
  # patrol (#837): every comment there about the false-alarm branch
  # and the single-line contract applies verbatim here — including
  # the exact `total_count` window count canary-run-count reads (see
  # the comment block in that arm for the page-ceiling defect class
  # it closes for good; the patrol itself is a once-a-day workflow,
  # but the mirror must not re-open the class for any watched file
  # whose run rate grows past any page).
  require REPOSITORY
  require PATROL_FILE
  gh_bin="${GH:-gh}"
  window_hours="${WINDOW_HOURS:-24}"
  # A malformed WINDOW_HOURS must fail loudly (the stuck mode's
  # refusal shape, mirrored from canary-run-count): `date -u -d`
  # fails, since_iso expands empty, and the query goes out as
  # created=..* - which the live API answers with total_count 0 (it
  # rejects the malformed range), so the patrol canary reads healthy
  # over a window it never measured. '0' is the same false all-clear
  # (a zero-width window measures nothing).
  case "$window_hours" in
    ''|*[!0-9]*|0*)
      echo "workflow_failure_notify.sh: patrol-canary-run-count: WINDOW_HOURS must be a positive integer (got '${window_hours}')" >&2
      exit 1
      ;;
  esac
  gh_stderr="$(mktemp)"
  trap 'rm -f "$gh_stderr"' EXIT
  since_iso="$(date -u -d "${window_hours} hours ago" +%Y-%m-%dT%H:%M:%SZ)"
  if ! runs_json="$("$gh_bin" api \
    "repos/${REPOSITORY}/actions/workflows/${PATROL_FILE}/runs?created=${since_iso}..*&per_page=1" \
    --jq '.total_count' 2>"$gh_stderr")"; then
    echo "workflow_failure_notify.sh: patrol-canary-run-count: gh api failed for repo=${REPOSITORY} workflow=${PATROL_FILE}: $(cat "$gh_stderr")" >&2
    exit 1
  fi
  if [ -s "$gh_stderr" ]; then
    cat "$gh_stderr" >&2
  fi
  printf 'run_count=%s\n' "$runs_json"
