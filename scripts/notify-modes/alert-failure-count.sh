# shellcheck shell=bash
# shellcheck disable=SC2016  # literal backtick/markdown strings in single quotes, not variable expansion (the monolith's file-level disable, moved with the bodies)
# shellcheck disable=SC2154  # now, repo_root_notify and the mode's env contract vars are assigned by the dispatcher and notify_lib.sh before this file is sourced; shellcheck cannot see across the source boundary
# alert-failure-count mode of workflow_failure_notify.sh, split one file per mode
# (issue #1077, the console-marketplace #1386 shape). SOURCED by the
# dispatcher in scripts/workflow_failure_notify.sh after
# scripts/notify-modes/notify_lib.sh: it must never be executed
# standalone. The body below moved verbatim from the monolith's
# `alert-failure-count` case arm, and the contract docs moved with it.
# alert-failure-count mode uses (to be called from a health step of
# .github/workflows/alert-canary.yml beside the liveness step, the
# workflow half of the alert-health finding; the same two-half shape
# canary-summary and the patrol-canary modes took):
#   REPOSITORY        - e.g. "kubestellar/homebrew-tap"
#   ALERT_FILE        - e.g. "scheduled-workflow-failure-issue.yml"
# Optional:
#   GH                - override the gh binary (used by tests)
#   WINDOW_HOURS      - lookback window in hours (default 24, matching
#                       canary-run-count's own window)
# alert-failure-count prints one `failure_count=<N>` line and one
# `startup_failure_count=<M>` line - the counts of the alert
# workflow's in-window runs that concluded `failure` and
# `startup_failure` respectively, each through the Actions API's
# server-computed `total_count` with the window passed server-side as
# the `created=` range parameter and the conclusion as the `status=`
# filter (the same exact-count mechanism canary-run-count reads, so
# no page ceiling can undercount either). It exits 0 whatever the
# counts (a non-zero count is the DETECTED state; the alarm branch
# belongs to the calling step, the same polarity the liveness count
# carries) and 1 on a failed or unparsable query, so a dead query can
# never read as a healthy window. An empty window (both counts 0) is
# also exit 0 here: zero runs at all is the LIVENESS step's alarm,
# not this mode's - a health alarm on an empty window would
# double-file the liveness step's tracker with different wording.

  # The HEALTH question the canary's liveness count cannot ask (the
  # alert workflow's own job-level failure mode): canary-run-count
  # is conclusions-free BY DESIGN - the alert's runs are
  # overwhelmingly `skipped` (the if: gate rejects the vast majority
  # of watched completions), so any-conclusion-counts is the only
  # correct liveness query - but that same property is blind to
  # health: an alert workflow stuck failing reads run_count=100 and
  # the canary's record prints status:"pass" while every protection
  # it owes the nine watched workflows is offline. This mode asks
  # the complementary question through the same Actions API: of the
  # alert's runs in the same window, how many concluded `failure`
  # (and `startup_failure`, the mode a workflow_run arm can never
  # fire for). This repository's own history is the evidence the
  # class is live, not theoretical: a 12-run failure burst on
  # 2026-09-15/16 (runs 34932285931..35148794218, all failing at
  # the `Open new issue` step, #447's missing-checkout defect) left
  # ZERO trackers - the alert failed at exactly the step that files
  # the tracker, so nothing was filed, and no detector existed.
  # Verified live 2026-12-16: the alert holds 13 historical
  # failures and 0 in any recent window - the mode lands while the
  # window is clean, before the next instance.
  require REPOSITORY
  require ALERT_FILE
  gh_bin="${GH:-gh}"
  window_hours="${WINDOW_HOURS:-24}"
  # A non-numeric WINDOW_HOURS makes `date -u -d` fail silently, the
  # API answers the empty window with total_count 0, and the mode
  # reports a healthy alert it never checked - the exact false
  # all-clear the failed-query-is-fatal contract exists to prevent
  # (the STUCK_THRESHOLD_HOURS guard, applied here the same way).
  # '0' is the same false all-clear: a zero-width window counts no
  # failures at all and reports a healthy alert.
  case "$window_hours" in
    ''|*[!0-9]*|0*)
      echo "workflow_failure_notify.sh: alert-failure-count: WINDOW_HOURS must be a positive integer (got '${window_hours}')" >&2
      exit 1
      ;;
  esac
  gh_stderr="$(mktemp)"
  trap 'rm -f "$gh_stderr"' EXIT
  # Same server-side window, same endpoint, same stderr-separation
  # contract as canary-run-count (the comment block in that arm
  # applies verbatim here); the only differences are the `status=`
  # filter, which the Actions API applies server-side so the count
  # is exact no matter how many green/skipped runs share the window,
  # and the two printed lines. `status=failure` cannot include
  # `startup_failure` (a separate API status value), so a second
  # query covers it; each query keeps its own failed-query-is-fatal
  # policy, and per_page=1 keeps each to one run body while
  # `.total_count` carries the exact count.
  since_iso="$(date -u -d "${window_hours} hours ago" +%Y-%m-%dT%H:%M:%SZ)"
  if ! failure_count="$("$gh_bin" api \
    "repos/${REPOSITORY}/actions/workflows/${ALERT_FILE}/runs?created=${since_iso}..*&status=failure&per_page=1" \
    --jq '.total_count' 2>"$gh_stderr")"; then
    echo "workflow_failure_notify.sh: alert-failure-count: gh api failed for repo=${REPOSITORY} workflow=${ALERT_FILE} status=failure window=created=${since_iso}..*: $(cat "$gh_stderr")" >&2
    exit 1
  fi
  if [ -s "$gh_stderr" ]; then
    cat "$gh_stderr" >&2
  fi
  if ! startup_failure_count="$("$gh_bin" api \
    "repos/${REPOSITORY}/actions/workflows/${ALERT_FILE}/runs?created=${since_iso}..*&status=startup_failure&per_page=1" \
    --jq '.total_count' 2>"$gh_stderr")"; then
    echo "workflow_failure_notify.sh: alert-failure-count: gh api failed for repo=${REPOSITORY} workflow=${ALERT_FILE} status=startup_failure window=created=${since_iso}..*: $(cat "$gh_stderr")" >&2
    exit 1
  fi
  if [ -s "$gh_stderr" ]; then
    cat "$gh_stderr" >&2
  fi
  # An unparsable response must not print as a count: total_count is
  # a JSON number, so anything non-numeric is a corrupt or
  # stub-drifted response and fails loudly rather than reading as a
  # healthy alert (the stuck-queued-count rule).
  case "$failure_count" in
    ''|*[!0-9]*)
      echo "workflow_failure_notify.sh: alert-failure-count: unparsable total_count for repo=${REPOSITORY} workflow=${ALERT_FILE} status=failure (got '${failure_count}')" >&2
      exit 1
      ;;
  esac
  case "$startup_failure_count" in
    ''|*[!0-9]*)
      echo "workflow_failure_notify.sh: alert-failure-count: unparsable total_count for repo=${REPOSITORY} workflow=${ALERT_FILE} status=startup_failure (got '${startup_failure_count}')" >&2
      exit 1
      ;;
  esac
  # Exit 0 whatever the counts: a non-zero failure count is the
  # DETECTED state, and the alarm branch belongs to the calling
  # step (the same polarity the liveness count carries - the mode
  # measures, the step decides). A dead query already exited 1
  # above, so an unmeasured window can never read as a healthy one.
  printf 'failure_count=%s\n' "$failure_count"
  printf 'startup_failure_count=%s\n' "$startup_failure_count"
