# shellcheck shell=bash
# shellcheck disable=SC2154  # the mode's env contract vars, mode, now, lookback_hours and the shared helpers are assigned by the dispatcher and patrol_lib.sh before this file is sourced; shellcheck cannot see across the source boundary
# stuck-inprogress-count mode of startup_failure_patrol.sh, split one file per mode
# (the #1077 notify-modes shape ported to the patrol dispatch). SOURCED by
# the dispatcher in scripts/startup_failure_patrol.sh after
# scripts/patrol-modes/patrol_lib.sh: it must never be executed
# standalone. This file follows the per-mode shape the split
# established (the mode was created after the split, the
# stranded-check-count shape).
#   startup_failure_patrol.sh stuck-inprogress-count
#     The finished-jobs residue observer (the sibling class of the
#     stuck-queued detector, the stuck-run family's second member): counts
#     this repository's workflow runs that are STILL `in_progress` older
#     than STUCK_INPROGRESS_THRESHOLD_HOURS - runs whose jobs ran and
#     completed while the run-level record never closed, the class
#     console's Label Helper run 30165202220 has held live since
#     2026-07-25 while console's own hourly patrol printed "No stuck
#     workflow runs found" (console #26612: that patrol queries the runs
#     endpoint without the status filter and only inspects the newest 30
#     runs, so a run that stops producing newer entries sinks below the
#     default page within hours - the structural blindness the
#     server-side `status=in_progress` filter closes by construction).
#     No existing detector can see this class (the alert workflow's
#     `workflow_run` arms fire only on completed events, list-runs
#     queries runs that CONCLUDED `startup_failure`,
#     event-caller-failure-count and stranded-check-count filter
#     other conclusion sets, check-liveness reads the newest run's
#     age - and a stuck in_progress run UPDATES that timestamp, so the
#     liveness read counts it as alive - and stuck-queued-count scopes
#     to `status=queued`, which a run stuck in_progress is outside by
#     definition). The distinction from the queued zombie matters: a
#     stuck in_progress run on a PR-gating workflow sits as a pending
#     check forever WITH green jobs behind it, so the run's own log
#     page looks healthy while the check silently blocks the merge.
#     This repository holds zero in_progress zombies today (verified
#     live at the mode's landing), so the mode is preventive coverage
#     for the org-wide class, the same reasoning the stuck-queued
#     detector (#1055) and the liveness job (#1169) used. The mode
#     queries
#     `repos/<repo>/actions/runs?status=in_progress&created=*..<before>`
#     (the server-side window excludes genuinely-running young runs:
#     every genuine run in this repository finishes in minutes, so
#     STUCK_INPROGRESS_THRESHOLD_HOURS defaults to 6, far above any
#     legitimate execution) and prints one `run_count=<N>` line, where
#     N is the API's server-computed `total_count` (`per_page=1`, so a
#     residue set larger than any client page still counts exactly -
#     the #846 page-ceiling class closed by construction). gh's stderr
#     is kept out of that line (captured to a scratch file, passed back
#     to stderr on success), so a gh that succeeds while warning
#     cannot read as an unparsable multi-line total. Exit contract: 0
#     on a successful query whether the count is zero or non-zero (a
#     non-zero count is the detected state; the alarm branch belongs
#     to the caller), exit 1 on a failed or unparsable query or a
#     non-numeric STUCK_INPROGRESS_THRESHOLD_HOURS so a dead query can
#     never read as a clean window - the same dead-query-reds-the-
#     detector polarity every mode in this script carries.
#     The workflow half is landed: the `Check for stuck in_progress
#     runs` step of `alert-canary.yml` reads the count (this mode)
#     and files the tracker, with STUCK_INPROGRESS_STATUS /
#     STUCK_INPROGRESS_RUN_COUNT / STUCK_INPROGRESS_ACTION legs in
#     the CANARY_SUMMARY record (the canary-summary mode's guards
#     hold the vocabulary and the status/count and status/action
#     coherence the stuck legs established),
#     scripts/test_stuck_inprogress_wiring_doc_drift.py held the
#     unwired state in both directions until the step landed, and
#     scripts/test_script_docstring_
#     wiring_doc_drift.py holds this header to the landed state in
#     both directions.

# The finished-jobs residue observer (the sibling class of the
# stuck-queued detector): counts this repository's workflow runs that
# are STILL `in_progress` older than
# STUCK_INPROGRESS_THRESHOLD_HOURS - runs whose jobs ran and completed
# while the run-level record never closed (status=in_progress,
# conclusion=null, forever). No existing detector can see this class:
# the conclusion-based arms filter other conclusion sets, the
# liveness arms read the newest run's age (which a stuck in_progress
# run updates, so it reads as alive), and stuck-queued-count scopes to
# status=queued. This repository holds zero in_progress zombies today,
# so the mode is preventive coverage for the org-wide class (console's
# Label Helper run 30165202220, stuck since 2026-07-25 with its one
# job green seven seconds in, is the live org instance - console
# #26612 records the status-filter-less patrol that stayed blind to
# it for five months).
# The threshold window is stated once, server-side, in the
# `created=*..<before>` parameter (the same single-source-of-truth
# shape stuck-queued-count uses), so a young run legitimately still
# running is excluded by the API, not by a client-side filter that
# could drift from the query.
require REPOSITORY
# A non-numeric STUCK_INPROGRESS_THRESHOLD_HOURS would make
# `date -u -d` fail silently, the API would answer the empty window
# with total_count: 0, and the mode would report a clean window it
# never checked - the exact false all-clear the exit-1 contract exists
# to prevent (the LOOKBACK_HOURS guard, applied here the same way).
# '0' is refused with the same message: a zero-width threshold counts
# every in_progress run ever, again a clean-looking number over an
# unmeasured window (the #1164 contract STUCK_THRESHOLD_HOURS carries).
stuck_inprogress_threshold_hours="${STUCK_INPROGRESS_THRESHOLD_HOURS:-6}"
case "$stuck_inprogress_threshold_hours" in
  ''|*[!0-9]*|0*)
    echo "startup_failure_patrol.sh: STUCK_INPROGRESS_THRESHOLD_HOURS must be a positive integer (got '${stuck_inprogress_threshold_hours}')" >&2
    exit 1
    ;;
esac
gh_bin="${GH:-gh}"
stuck_inprogress_before="$(date -u -d "${stuck_inprogress_threshold_hours} hours ago" '+%Y-%m-%dT%H:%M:%SZ')"
# A failed query is fatal: a dead query must never read as a clean
# window. gh's stderr goes to a scratch file, NOT into the captured
# count, because gh can exit 0 while warning on stderr and merging
# the streams would make the captured value multi-line (the #1538
# review shape the mcp sibling fixed in its landed copy of this
# mode). The scratch file also keeps the failure diagnostic exact:
# it shows gh's own error text.
stuck_inprogress_stderr="$(mktemp)"
trap 'rm -f "$stuck_inprogress_stderr"' EXIT
if ! stuck_inprogress_runs="$("$gh_bin" api \
  "repos/${REPOSITORY}/actions/runs?status=in_progress&created=*..${stuck_inprogress_before}&per_page=1" \
  --jq '.total_count' 2>"$stuck_inprogress_stderr")"; then
  echo "startup_failure_patrol.sh: stuck-inprogress-count: gh api failed for repo=${REPOSITORY} status=in_progress window=*..${stuck_inprogress_before}: $(cat "$stuck_inprogress_stderr")" >&2
  exit 1
fi
# gh warned but succeeded: keep the warning visible in the job log
# while the stdout contract stays one clean line.
if [ -s "$stuck_inprogress_stderr" ]; then
  cat "$stuck_inprogress_stderr" >&2
fi
# An unparsable response must not print as a count: total_count is
# a JSON number, so anything non-numeric is a corrupt or
# stub-drifted response and fails loudly rather than reading as a
# clean window.
case "$stuck_inprogress_runs" in
  ''|*[!0-9]*)
    echo "startup_failure_patrol.sh: stuck-inprogress-count: unparsable total_count for repo=${REPOSITORY} status=in_progress (got '${stuck_inprogress_runs}')" >&2
    exit 1
    ;;
esac
printf 'run_count=%s\n' "$stuck_inprogress_runs"
