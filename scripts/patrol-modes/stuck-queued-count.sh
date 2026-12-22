# shellcheck shell=bash
# shellcheck disable=SC2154  # the mode's env contract vars, mode, now, lookback_hours and the shared helpers are assigned by the dispatcher and patrol_lib.sh before this file is sourced; shellcheck cannot see across the source boundary
# stuck-queued-count mode of startup_failure_patrol.sh, split one file per mode
# (the #1077 notify-modes shape ported to the patrol dispatch). SOURCED by
# the dispatcher in scripts/startup_failure_patrol.sh after
# scripts/patrol-modes/patrol_lib.sh: it must never be executed
# standalone. The body below moved verbatim from the monolith's
# `stuck-queued-count` case arm (de-indented one level), and the mode's contract
# docs moved with it.
#   startup_failure_patrol.sh stuck-queued-count
#     The stuck-run observer (the run-that-never-starts class, the
#     port of kubestellar-mcp's #1552 / docs's #7905 sibling modes):
#     counts this repository's workflow runs that are STILL `queued`
#     older than STUCK_THRESHOLD_HOURS. No existing detector can see
#     this class - the alert workflow's `workflow_run` arm fires only
#     on completed events, the canary's patrol-liveness step counts
#     the patrol's own runs, list-runs queries runs that CONCLUDED
#     `startup_failure`, and the weekly-stale modes read the newest
#     run's age - a run that never starts has no conclusion, no jobs
#     and no events, so it sits invisible in the Actions tab forever
#     while a PR-gating workflow stuck this way would block its merge
#     with a pending check no gate can red (the sibling evidence: 36
#     zombies in console since 2026-03-05, 27 in docs since 2026-05-12,
#     1 in kubestellar-mcp since 2026-12-07; this tap holds zero today
#     - verified 2026-12-11 - which is exactly when the detector
#     should land, before the class's next burst). The mode queries
#     `repos/<repo>/actions/runs?status=queued&created=*..<before>`
#     (the server-side window excludes legitimately-queued young runs:
#     this tap's queue latency is ~0s, so STUCK_THRESHOLD_HOURS
#     defaults to 6, far above any legitimate delay) and prints one
#     `run_count=<N>` line, where N is the API's server-computed
#     `total_count` (`per_page=1`, so a queue holding more stuck runs
#     than any client page still counts exactly - the #846
#     page-ceiling class closed by construction). gh's stderr is kept
#     out of that line (captured to a scratch file, passed back to
#     stderr on success), so a gh that succeeds while warning cannot
#     read as an unparsable multi-line total. Exit contract: 0 on a
#     successful query whether the count is zero or non-zero (a
#     non-zero count is the detected state; the alarm branch belongs
#     to the caller), exit 1 on a failed or unparsable query or a
#     non-numeric STUCK_THRESHOLD_HOURS so a dead query can never read
#     as a clean queue - the same dead-query-reds-the-detector
#     polarity every mode in this script carries.

# The stuck-run observer (the run-that-never-starts class, the
# port of kubestellar-mcp's #1552 sibling mode): counts this
# repository's workflow runs that are STILL `queued` older than
# STUCK_THRESHOLD_HOURS. No existing detector can see this class -
# the alert workflow's `workflow_run` arm fires only on completed
# events, the canary's patrol-liveness step counts the patrol's
# own runs, list-runs reads runs that CONCLUDED `startup_failure`,
# and the weekly-stale modes read the newest run's age - a run
# that never starts has no conclusion, no jobs and no events.
# This tap holds zero stuck runs today (verified 2026-12-11), so
# the mode is preventive coverage for the burst shape the
# siblings recorded (a 2026-12-07 event left 7 zombies in console,
# 6 in docs and 1 in kubestellar-mcp in one 19:28Z window).
# The threshold window is stated once, server-side, in the
# `created=*..<before>` parameter (the same single-source-of-truth
# shape list-runs uses), so a young run legitimately waiting in
# queue is excluded by the API, not by a client-side filter that
# could drift from the query.
require REPOSITORY
# A non-numeric STUCK_THRESHOLD_HOURS would make `date -u -d` fail
# silently, the API would answer the empty window with
# total_count: 0, and the mode would report a clean queue it never
# checked - the exact false all-clear the exit-1 contract exists to
# prevent (the LOOKBACK_HOURS guard, applied here the same way).
# '0' is refused with the same message: a zero-width threshold
# counts every queued run ever, again a clean-looking number over an
# unmeasured window. (This mode's `date -d` form cannot octal-read a
# leading zero, but the zero arm must still refuse.)
stuck_threshold_hours="${STUCK_THRESHOLD_HOURS:-6}"
case "$stuck_threshold_hours" in
  ''|*[!0-9]*|0*)
    echo "startup_failure_patrol.sh: STUCK_THRESHOLD_HOURS must be a positive integer (got '${stuck_threshold_hours}')" >&2
    exit 1
    ;;
esac
gh_bin="${GH:-gh}"
stuck_before="$(date -u -d "${stuck_threshold_hours} hours ago" '+%Y-%m-%dT%H:%M:%SZ')"
# A failed query is fatal: a dead query must never read as a clean
# queue. gh's stderr goes to a scratch file, NOT into the captured
# count, because gh can exit 0 while warning on stderr and merging
# the streams would make the captured value multi-line (the #1538
# review shape the mcp sibling fixed in its landed copy of this
# mode). The scratch file also keeps the failure diagnostic exact:
# it shows gh's own error text.
gh_stderr="$(mktemp)"
trap 'rm -f "$gh_stderr"' EXIT
if ! stuck_runs="$("$gh_bin" api \
  "repos/${REPOSITORY}/actions/runs?status=queued&created=*..${stuck_before}&per_page=1" \
  --jq '.total_count' 2>"$gh_stderr")"; then
  echo "startup_failure_patrol.sh: stuck-queued-count: gh api failed for repo=${REPOSITORY} status=queued window=*..${stuck_before}: $(cat "$gh_stderr")" >&2
  exit 1
fi
# gh warned but succeeded: keep the warning visible in the job log
# while the stdout contract stays one clean line.
if [ -s "$gh_stderr" ]; then
  cat "$gh_stderr" >&2
fi
# An unparsable response must not print as a count: total_count is
# a JSON number, so anything non-numeric is a corrupt or
# stub-drifted response and fails loudly rather than reading as a
# clean queue.
case "$stuck_runs" in
  ''|*[!0-9]*)
    echo "startup_failure_patrol.sh: stuck-queued-count: unparsable total_count for repo=${REPOSITORY} status=queued (got '${stuck_runs}')" >&2
    exit 1
    ;;
esac
printf 'run_count=%s\n' "$stuck_runs"
