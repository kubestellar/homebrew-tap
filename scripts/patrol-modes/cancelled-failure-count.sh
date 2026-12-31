# shellcheck shell=bash
# shellcheck disable=SC2154  # the mode's env contract vars, mode, now, lookback_hours and the shared helpers are assigned by the dispatcher and patrol_lib.sh before this file is sourced; shellcheck cannot see across the source boundary
# cancelled-failure-count mode of startup_failure_patrol.sh, split one file per mode
# (the #1077 notify-modes shape ported to the patrol dispatch). SOURCED by
# the dispatcher in scripts/startup_failure_patrol.sh after
# scripts/patrol-modes/patrol_lib.sh: it must never be executed
# standalone. This file follows the per-mode shape the split
# established (the stuck-inprogress-count creation shape, the mode
# created after the split).
#   startup_failure_patrol.sh cancelled-failure-count
#     The twin-push blind-spot observer (the cancelled-run-with-failing-
#     jobs class, issue #1266's script half): counts completed runs on
#     `main` whose run-level conclusion is `cancelled` while ANY of
#     their jobs concluded `failure` - the combination no detector this
#     repository runs can see. The blind spot is structural, not a
#     missing filter: the alert workflow's gate reads
#     `workflow_run.conclusion == 'failure'` (a cancelled run has
#     neither conclusion the failure arms read), the canary's failure
#     window counts `failure`/`startup_failure` conclusions
#     (`list-runs` and `event-caller-failure-count` filter those same
#     sets, `stranded-check-count` filters `cancelled` conclusions but
#     only on `pull_request_target` events against open PRs - a `main`
#     push has no PR on its head branch, which is exactly the half of
#     stranded-check's own required shape that excludes this class),
#     the weekly-stale liveness read takes the NEWEST run's age (a
#     cancelled newest run is fresh), and stuck-queued/
#     stuck-inprogress scope to `status=queued`/`status=in_progress`
#     while a cancelled run is `status=completed`. The failing job's
#     own check-run on the commit reads `failure`, so a human browsing
#     the commit sees a red X - but nothing files, comments, or records
#     it. The class is not hypothetical: it fires on every stable
#     `kubestellar-mcp` release, because `goreleaserbot` pushes the two
#     lockstep formulae as two separate commits about two seconds
#     apart, and the second push lands inside the first run's window,
#     so the shared `${{ github.workflow }}-${{ github.ref }}`
#     concurrency group (the #869 fix working as designed) cancels the
#     first run mid-flight and the run-level conclusion becomes
#     `cancelled` while its jobs' verdicts stand: run 50584717228
#     (v0.9.28, 2026-12-20 05:12:41Z, `unit tests + drift check` =
#     failure, 5 lockstep assertions) and run 52061314961 (v0.9.29,
#     2026-12-27 05:13:10Z, same job, same verdict) - both recorded
#     live in issue #1266's evidence table, neither filed anything.
#     The discriminator (why a bare `cancelled` count is not the
#     alarm, the same reasoning stranded-check-count carries): the
#     legitimate merge-train cancel (`9f37d58`/`fbb4e6a` shapes) is a
#     run cancelled with ZERO failing jobs - the concurrency group
#     suppressing a duplicate analysis on a superseded head - and
#     treating every `cancelled` as failure would page on exactly that
#     noise. The JOB-level read is the discriminator, which is why the
#     mode reads each candidate run's jobs.
#     The walk: one paged query over
#     `repos/<repo>/actions/runs?branch=main&created=<since>..<until>`
#     (BOTH bounds server-side, the event-caller mode's clock
#     discipline), projecting each run to its id with the `cancelled`
#     conclusion selected CLIENT-SIDE in the --jq projection
#     (`select(.conclusion == "cancelled")`, the stranded-check mode's
#     projection discipline for its own conclusion field) and a
#     `# page_runs <n>` raw-count marker for pagination (the RAW
#     count is the pagination key, the #846 class's page-ceiling
#     contract: a page-cap-exhausted walk is FATAL, never a truncated
#     clean window; the raw count also stays the key because the page
#     the API returns for a `branch=main` window query carries EVERY
#     conclusion, not only cancelled runs - the runs endpoint does not
#     apply a `conclusion` filter alongside `created`, verified live
#     2026-12-31: the same window answers total_count 268 for
#     conclusion=cancelled, conclusion=success and conclusion=failure
#     alike, so a server-side filter there would silently widen the
#     candidate set to every main run in the window and miscount
#     ordinary failing runs as cancelled ones). Each candidate (a
#     cancelled run on `main`) is
#     resolved by one bounded jobs query
#     `repos/<repo>/actions/runs/<id>/jobs?per_page=100`; a run whose
#     jobs carry at least one `failure` conclusion is the detected
#     state. The per-run walk is capped the same way
#     (CANCELLED_FAILURE_MAX_JOB_PAGES): a run with more failing-job
#     pages than the cap is fatal, never an undercount.
#     Exit contract: 0 on a successful query whether the count is
#     zero or non-zero (a non-zero count is the detected state; the
#     alarm branch belongs to the caller), exit 1 on a failed or
#     unparsable query, a non-numeric CANCELLED_FAILURE_WINDOW_HOURS,
#     a page-cap-exhausted run-page walk or a job-page walk, with NO
#     count line, so a dead query can never read as a clean window -
#     the same dead-query-reds-the-detector polarity every mode in
#     this script carries.
#     The workflow half is landed: the `Check for cancelled-but-failing
#     main runs` step of `alert-canary.yml` reads the count (this mode)
#     and files the tracker, with CANCELLED_FAILURE_STATUS /
#     CANCELLED_FAILURE_RUN_COUNT / CANCELLED_FAILURE_ACTION legs in
#     the CANARY_SUMMARY record (the record-side-first order every
#     window family took); scripts/test_canary_summary_
#     cancelled_failure_wiring_doc_drift.py held the unwired state in
#     both directions until the step landed, and this header is held
#     to the landed state in both directions by
#     scripts/test_script_docstring_wiring_doc_drift.py (the #1152
#     class's pin).

# The twin-push blind-spot observer (the cancelled-run-with-failing-
# jobs class, issue #1266's script half): counts completed runs on
# `main` whose run-level conclusion is `cancelled` while any of their
# jobs concluded `failure`. No existing detector can see this class:
# the failure arms read conclusions a cancelled run does not have, the
# stale arms read ages it satisfies as fresh, the stuck arms scope to
# statuses it is outside by definition, and the stranded-check mode
# requires an open PR on the head branch - a `main` push has none. The
# class fires on every stable kubestellar-mcp release (the
# goreleaserbot twin push; runs 50584717228 and 52061314961 are the
# recorded live instances).
require REPOSITORY
# A non-numeric CANCELLED_FAILURE_WINDOW_HOURS would make the window
# computation fail silently, the API would answer the broken window
# with an empty page, and the mode would report a clean window it
# never checked - the exact false all-clear the exit-1 contract exists
# to prevent (the LOOKBACK_HOURS, STUCK_THRESHOLD_HOURS and
# STRANDED_CHECK_WINDOW_HOURS guards, applied here the same way).
# '0' is refused with the same message: a zero-width window measures
# nothing (the message says positive).
cancelled_failure_window_hours="${CANCELLED_FAILURE_WINDOW_HOURS:-$CANCELLED_FAILURE_DEFAULT_WINDOW_HOURS}"
case "$cancelled_failure_window_hours" in
  ''|*[!0-9]*|0*)
    echo "startup_failure_patrol.sh: cancelled-failure-count: CANCELLED_FAILURE_WINDOW_HOURS must be a positive integer (got '${cancelled_failure_window_hours}')" >&2
    exit 1
    ;;
esac
gh_bin="${GH:-gh}"
# The walk's clock is the `now` line's ISO instant (the same env clock
# every window mode reads), floored to the second, so the mode cannot
# drift onto a different clock shape. BOTH window bounds are stated
# server-side (the event-caller mode's discipline): an open-ended page
# serves the repository's NEWEST matching runs, so a historical
# by-hand query would page through every newer run first.
cancelled_failure_now_epoch="$(date -u -d "$now" +%s)"
# 10# forces base 10: an all-digit value with a leading zero must read
# as decimal hours, never as the octal literal bash's arithmetic would
# otherwise parse (the guard above rejects those shapes, this keeps
# the arithmetic honest for every shape that reaches it).
cancelled_failure_since_epoch="$(( cancelled_failure_now_epoch - 10#$cancelled_failure_window_hours * 3600 ))"
cancelled_failure_since="$(date -u -d "@${cancelled_failure_since_epoch}" '+%Y-%m-%dT%H:%M:%SZ')"
cancelled_failure_until="$(date -u -d "@${cancelled_failure_now_epoch}" '+%Y-%m-%dT%H:%M:%SZ')"
# The candidate walk: every cancelled run on `main` in the window.
# The query carries branch and the closed window server-side but the
# `cancelled` conclusion is selected client-side in the projection
# (the header's note: the runs endpoint does not apply a conclusion
# filter alongside `created`, so a server-side-only filter reads the
# page as every main run in the window). The RAW page count (all main
# runs the window holds, cancelled or not) is what the page-cap
# arithmetic measures; the candidate set the projection emits is the
# cancelled subset, which on this branch is few (the legitimate
# merge-train cancels and the twin-push intermediates), so a 100-run
# page with a 10-page cap covers any real window with the same
# headroom the other paged walks carry; beyond it the mode fails
# loudly (never reports a truncated window as a clean one - the #846
# class's contract).
cancelled_failure_ids=""
cancelled_failure_page=1
cancelled_failure_fetched_total=0
while [ "$cancelled_failure_page" -le "$CANCELLED_FAILURE_MAX_PAGES" ]; do
  cancelled_failure_page_json=""
  # gh's stderr goes to a scratch file, NOT into the captured page
  # (the #1538 shape every mode carries): a gh that succeeds while
  # warning must not read as an unparsable page, and a failed query's
  # diagnostic stays exact.
  cancelled_failure_gh_stderr="$(mktemp)"
  if ! cancelled_failure_page_json="$("$gh_bin" api \
    "repos/${REPOSITORY}/actions/runs?branch=main&created=${cancelled_failure_since}..${cancelled_failure_until}&per_page=100&page=${cancelled_failure_page}" \
    --jq '["# page_runs \(.workflow_runs | length)"] + [.workflow_runs[] | select(.conclusion == "cancelled") | "\(.id)"] | .[]' 2>"$cancelled_failure_gh_stderr")"; then
    echo "startup_failure_patrol.sh: cancelled-failure-count: gh api failed for repo=${REPOSITORY} branch=main cancelled-selected-client-side page=${cancelled_failure_page} window=${cancelled_failure_since}..${cancelled_failure_until}: $(cat "$cancelled_failure_gh_stderr")" >&2
    rm -f "$cancelled_failure_gh_stderr"
    exit 1
  fi
  if [ -s "$cancelled_failure_gh_stderr" ]; then
    cat "$cancelled_failure_gh_stderr" >&2
  fi
  rm -f "$cancelled_failure_gh_stderr"
  cancelled_failure_page_runs="$(printf '%s\n' "$cancelled_failure_page_json" | sed -n 's/^# page_runs //p')"
  case "$cancelled_failure_page_runs" in
    ''|*[!0-9]*)
      echo "startup_failure_patrol.sh: cancelled-failure-count: unparsable page_runs marker for repo=${REPOSITORY} page=${cancelled_failure_page} (got '${cancelled_failure_page_runs}')" >&2
      exit 1
      ;;
  esac
  cancelled_failure_fetched_total=$(( cancelled_failure_fetched_total + cancelled_failure_page_runs ))
  while IFS= read -r cancelled_failure_line; do
    [ -n "$cancelled_failure_line" ] || continue
    case "$cancelled_failure_line" in
      '# '*)
        continue
        ;;
    esac
    # Each projected line is a run id (digits only). A line that is
    # not all digits is an unparsable page (stub drift or a corrupt
    # response), never a silent undercount - the same contract the
    # stranded walk's four-field projection carries.
    case "$cancelled_failure_line" in
      ''|*[!0-9]*)
        echo "startup_failure_patrol.sh: cancelled-failure-count: unparsable run line '${cancelled_failure_line}' for repo=${REPOSITORY} page=${cancelled_failure_page}" >&2
        exit 1
        ;;
    esac
    cancelled_failure_ids="${cancelled_failure_ids}${cancelled_failure_line}
"
  done <<EOFCF1
$cancelled_failure_page_json
EOFCF1
  # A page that came back short is the last page: the API has no more
  # matching runs. The RAW page count (all cancelled main-branch runs
  # the API returned) is compared against 100 so a full page still
  # pages on.
  if [ "${cancelled_failure_page_runs:-0}" -lt 100 ]; then
    break
  fi
  cancelled_failure_page=$(( cancelled_failure_page + 1 ))
done
# Cap-exhausted walk: fatal, with the numbers the contract names. The
# candidate count so far is deliberately NOT printed as run_count (the
# alarm contract reads run_count as a measured window; a capped one is
# a truncated measurement, and its missing pages could hold the very
# runs the class exists to count - the exact false clean window the
# #846 class's contract forbids).
if [ "$cancelled_failure_page" -gt "$CANCELLED_FAILURE_MAX_PAGES" ]; then
  echo "startup_failure_patrol.sh: cancelled-failure-count: page cap exhausted for repo=${REPOSITORY} window=${cancelled_failure_since}..${cancelled_failure_until}: fetched ${CANCELLED_FAILURE_MAX_PAGES} full pages (${cancelled_failure_fetched_total} raw runs) without a partial page; raise CANCELLED_FAILURE_MAX_PAGES (currently ${CANCELLED_FAILURE_MAX_PAGES} pages x 100 runs) so the mode reports the whole window - a truncated window must never read as a clean one (#846's page-ceiling class)" >&2
  exit 1
fi
# Job-level resolution: one bounded jobs query per candidate run. A
# run whose jobs carry at least one `failure` conclusion is the
# detected state; a run cancelled with zero failing jobs is the
# legitimate merge-train cancel, the exact noise the job-level
# discriminator exists to exclude. The failed query is fatal like the
# walk's own (a dead jobs query must not read as "no failing jobs" -
# the candidate would be dropped from the count, and the count is the
# alarm). The server-computed total_count is read instead of paging
# jobs when it fits one page (per_page=100 covers every workflow in
# this repository's job counts); a run whose job set exceeds one page
# is walked page by page under CANCELLED_FAILURE_MAX_JOB_PAGES, and a
# cap-exhausted job walk is fatal for the same truncation reason the
# run walk's is.
cancelled_failure_count=0
while IFS= read -r cancelled_failure_run_id; do
  [ -n "$cancelled_failure_run_id" ] || continue
  cancelled_failure_hit=0
  cancelled_failure_job_page=1
  while [ "$cancelled_failure_job_page" -le "$CANCELLED_FAILURE_MAX_JOB_PAGES" ]; do
    cancelled_failure_jobs_json=""
    cancelled_failure_jobs_stderr="$(mktemp)"
    if ! cancelled_failure_jobs_json="$("$gh_bin" api \
      "repos/${REPOSITORY}/actions/runs/${cancelled_failure_run_id}/jobs?per_page=100&page=${cancelled_failure_job_page}" \
      --jq '["# jobs_runs \(.jobs | length)"] + [.jobs[] | select(.conclusion == "failure") | "fail"] | .[]' 2>"$cancelled_failure_jobs_stderr")"; then
      echo "startup_failure_patrol.sh: cancelled-failure-count: gh api failed reading jobs for run=${cancelled_failure_run_id} repo=${REPOSITORY}: $(cat "$cancelled_failure_jobs_stderr")" >&2
      rm -f "$cancelled_failure_jobs_stderr"
      exit 1
    fi
    if [ -s "$cancelled_failure_jobs_stderr" ]; then
      cat "$cancelled_failure_jobs_stderr" >&2
    fi
    rm -f "$cancelled_failure_jobs_stderr"
    cancelled_failure_jobs_page_runs="$(printf '%s\n' "$cancelled_failure_jobs_json" | sed -n 's/^# jobs_runs //p')"
    case "$cancelled_failure_jobs_page_runs" in
      ''|*[!0-9]*)
        echo "startup_failure_patrol.sh: cancelled-failure-count: unparsable jobs page marker '${cancelled_failure_jobs_page_runs}' for run=${cancelled_failure_run_id} repo=${REPOSITORY}" >&2
        exit 1
        ;;
    esac
    # One failing job anywhere in the run is the detected state: the
    # discriminator has its answer, no further pages needed.
    if printf '%s\n' "$cancelled_failure_jobs_json" | grep -qx 'fail'; then
      cancelled_failure_hit=1
      break
    fi
    if [ "${cancelled_failure_jobs_page_runs:-0}" -lt 100 ]; then
      break
    fi
    cancelled_failure_job_page=$(( cancelled_failure_job_page + 1 ))
  done
  # Cap-exhausted job walk: fatal, never an undercount (a run with
  # more than CANCELLED_FAILURE_MAX_JOB_PAGES pages of jobs has not
  # been fully read, so its verdict is unknown, not clean).
  if [ "$cancelled_failure_job_page" -gt "$CANCELLED_FAILURE_MAX_JOB_PAGES" ]; then
    echo "startup_failure_patrol.sh: cancelled-failure-count: job page cap exhausted for run=${cancelled_failure_run_id} repo=${REPOSITORY}: raise CANCELLED_FAILURE_MAX_JOB_PAGES (currently ${CANCELLED_FAILURE_MAX_JOB_PAGES} pages x 100 jobs) so the run's verdict is measured, not truncated" >&2
    exit 1
  fi
  if [ "$cancelled_failure_hit" -eq 1 ]; then
    cancelled_failure_count=$(( cancelled_failure_count + 1 ))
  fi
done <<EOFCF2
$cancelled_failure_ids
EOFCF2
printf 'run_count=%s\n' "$cancelled_failure_count"
