# shellcheck shell=bash
# shellcheck disable=SC2154  # the mode's env contract vars, mode, now, lookback_hours and the shared helpers are assigned by the dispatcher and patrol_lib.sh before this file is sourced; shellcheck cannot see across the source boundary
# event-caller-failure-count mode of startup_failure_patrol.sh, split one file per mode
# (the #1077 notify-modes shape ported to the patrol dispatch). SOURCED by
# the dispatcher in scripts/startup_failure_patrol.sh after
# scripts/patrol-modes/patrol_lib.sh: it must never be executed
# standalone. The body below moved verbatim from the monolith's
# `event-caller-failure-count` case arm (de-indented one level), and the mode's contract
# docs moved with it.
#   startup_failure_patrol.sh event-caller-failure-count
#     The event-triggered reusable-caller observer (the tap port of
#     console-kb#4311 / console#26039, the same five-file class): the
#     five workflows that delegate their entire job body to a
#     kubestellar/infra reusable at a pinned SHA (add-help-wanted,
#     assignment-helper, copilot-dco, feedback, label-helper - the
#     EVENT_CALLER_WATCH_TABLE) sit outside every startup-failure
#     detector: the alert workflow's watch list can never observe a
#     `startup_failure` source (GitHub does not start the downstream
#     run, console-kb#3980), list-runs filters to the
#     `pull_request_target` burst class by design, the liveness table
#     watches `schedule:`-bearing files only, and the stuck-queued
#     window holds runs that never concluded. The class hit this tap
#     on 2026-07-03 (four runs across add-help-wanted and
#     assignment-helper, the org-wide permissions-reshape window
#     console records as #20190), found only by the Actions-API query
#     this mode automates. The mode queries the repository-wide runs
#     endpoint with `status=startup_failure` and a server-side
#     `created=<since>..<until>` window (BOTH bounds server-side: an
#     open-ended `..*` page serves the repository's newest matching
#     runs, so a historical by-hand query would page through every
#     newer run first - this tap holds 512 startup_failure runs on
#     record, all newer than the July window), with the watch-table
#     name filter riding the `--jq` projection (the RUNS_JQ split,
#     one filter over) and a `# page_runs <n>` raw-count marker for
#     pagination (a full mixed page is the incident shape: the four
#     July runs shared their window with other workflows' runs).
#     Pages on the RAW count, stops on the first partial page, and a
#     page-cap-exhausted walk is FATAL (a truncated window must never
#     read as a clean one - the #846 class's contract). Exit contract:
#     0 on a successful query whether the count is zero or non-zero
#     (a non-zero count is the detected state; the alarm branch
#     belongs to the caller), exit 1 on a failed or unparsable query,
#     a malformed EVENT_CALLER_WINDOW_HOURS (non-numeric, zero, or
#     leading-zero - all three refuse the same way), or a page-cap-exhausted
#     walk, with NO count line, so a dead query can never read as a
#     clean window. The workflow half is landed (issue #1108's
#     wiring, the summary record legs issue #1110 added): the
#     ``Check for event-caller startup failures`` step of
#     ``alert-canary.yml`` reads the count and files the tracker;
#     the runbook's event-caller section documents the wired
#     contract.

# The event-triggered reusable-caller observer (the tap port of
# console-kb#4311 / console#26039, the five-file class the
# EVENT_CALLER_WATCH_TABLE enumerates): counts the watch table's
# workflows' runs that concluded `startup_failure` in the
# EVENT_CALLER_WINDOW_HOURS window (default 26). No existing
# detector can see this class - the watch-list arm is dead on
# arrival for startup_failure sources (console-kb#3980),
# list-runs is pull_request_target-only by design, the liveness
# table is schedule-only, and the stuck window holds runs that
# never concluded - so the mode is preventive coverage for the
# class's next instance (this tap's July 2026 four-run window was
# found only by the Actions-API query this mode automates).
require REPOSITORY
# A non-numeric EVENT_CALLER_WINDOW_HOURS would make `date -u -d`
# fail silently, the API would answer the broken window with
# total_count-shaped zeros, and the mode would report a clean
# window it never checked - the exact false all-clear the exit-1
# contract exists to prevent (the LOOKBACK_HOURS and
# STUCK_THRESHOLD_HOURS guards, applied here the same way).
event_caller_window_hours="${EVENT_CALLER_WINDOW_HOURS:-$EVENT_CALLER_DEFAULT_WINDOW_HOURS}"
# '0' and leading-zero shapes are refused in the same breath as the
# non-numeric shape (the stranded mode's sc18 contract): '08'/'09'
# pass a bare digit guard but bash's arithmetic reads a leading-zero
# literal as OCTAL, leaving since_epoch unset and the query going out
# with no lower bound; '0' is a zero-width window that measures
# nothing and prints a false all-clear. The 10# belt below keeps the
# arithmetic base 10 for every shape that reaches it.
case "$event_caller_window_hours" in
  ''|*[!0-9]*|0*)
    echo "startup_failure_patrol.sh: event-caller-failure-count: EVENT_CALLER_WINDOW_HOURS must be a positive integer (got '${event_caller_window_hours}')" >&2
    exit 1
    ;;
esac
gh_bin="${GH:-gh}"
# BOTH window bounds are stated server-side (unlike list-runs's
# open-ended `..*`): an open-ended page serves the repository's
# NEWEST matching runs - with 512 startup_failure runs on record,
# all newer than the July 2026 window, a historical by-hand query
# (NOW set to a past instant) would page through every newer run
# first and count zero watched names. The upper bound is the
# walk's own clock, floored to the second, so a historical run
# counts exactly its window and a patrol run counts nothing
# created after its own clock. NOW is the same env clock every
# other window mode reads (the `now` line's ISO instant, second
# precision), so the mode cannot drift onto a different clock
# shape.
now_epoch="$(date -u -d "$now" +%s)"
since_epoch="$(( now_epoch - 10#$event_caller_window_hours * 3600 ))"
event_since="$(date -u -d "@${since_epoch}" '+%Y-%m-%dT%H:%M:%SZ')"
event_until="$(date -u -d "@${now_epoch}" '+%Y-%m-%dT%H:%M:%SZ')"
event_caller_jq_program="$(event_caller_jq)"
event_run_count=0
event_page=1
event_fetched_total=0
while [ "$event_page" -le "$EVENT_CALLER_MAX_PAGES" ]; do
  event_page_json=""
  # gh's stderr goes to a scratch file, NOT into the captured
  # page (the #1538 shape the stuck mode fixed): a gh that
  # succeeds while warning must not read as an unparsable page,
  # and a failed query's diagnostic stays exact.
  event_gh_stderr="$(mktemp)"
  if ! event_page_json="$("$gh_bin" api \
    "repos/${REPOSITORY}/actions/runs?status=startup_failure&created=${event_since}..${event_until}&per_page=100&page=${event_page}" \
    --jq "$event_caller_jq_program" 2>"$event_gh_stderr")"; then
    echo "startup_failure_patrol.sh: event-caller-failure-count: gh api failed for repo=${REPOSITORY} page=${event_page} window=${event_since}..${event_until}: $(cat "$event_gh_stderr")" >&2
    rm -f "$event_gh_stderr"
    exit 1
  fi
  if [ -s "$event_gh_stderr" ]; then
    cat "$event_gh_stderr" >&2
  fi
  rm -f "$event_gh_stderr"
  # The projected page carries only the marker line and run ids.
  # The raw page count (before the name filter) is the pagination
  # key: a full mixed page is the incident shape (the four July
  # runs shared their window with other workflows' runs), so
  # comparing the WATCHED count against per_page would read any
  # such page as partial and stop early - the #846 truncation
  # list-runs's marker exists to prevent.
  event_page_runs="$(printf '%s\n' "$event_page_json" | sed -n 's/^# page_runs //p')"
  case "$event_page_runs" in
    ''|*[!0-9]*)
      echo "startup_failure_patrol.sh: event-caller-failure-count: unparsable page_runs marker for repo=${REPOSITORY} page=${event_page} (got '${event_page_runs}')" >&2
      exit 1
      ;;
  esac
  event_fetched_total=$(( event_fetched_total + event_page_runs ))
  # The id lines are every non-marker, non-empty line of the
  # projected page. An id that is not a number is an unparsable
  # page (stub drift or a corrupt response), never a silent
  # undercount: fail loudly with the page named.
  while IFS= read -r event_line; do
    [ -n "$event_line" ] || continue
    case "$event_line" in
      '# '*)
        continue
        ;;
      *[!0-9]*)
        echo "startup_failure_patrol.sh: event-caller-failure-count: unparsable run id '${event_line}' for repo=${REPOSITORY} page=${event_page}" >&2
        exit 1
        ;;
      *)
        event_run_count=$(( event_run_count + 1 ))
        ;;
    esac
  done <<EOFEC
$event_page_json
EOFEC
  # A page that came back short is the last page: the API has no
  # more matching runs. The raw page count (all startup_failure
  # runs the API returned, before the name filter) is compared
  # against 100 so a full mixed page still pages on.
  if [ "${event_page_runs:-0}" -lt 100 ]; then
    break
  fi
  event_page=$(( event_page + 1 ))
done
# Cap-exhausted walk: fatal, with the numbers the contract names.
# The watched-name count so far is deliberately NOT printed as
# run_count (the alarm contract reads run_count as a measured
# window; a capped one is a truncated measurement, and a small
# watched subset on those pages would read as CLEAN - the exact
# false all-clear the #846 class's contract forbids).
if [ "$event_page" -gt "$EVENT_CALLER_MAX_PAGES" ]; then
  echo "startup_failure_patrol.sh: event-caller-failure-count: page cap exhausted for repo=${REPOSITORY} window=${event_since}..${event_until}: fetched ${EVENT_CALLER_MAX_PAGES} full pages (${event_fetched_total} raw runs) without a partial page; raise EVENT_CALLER_MAX_PAGES (currently ${EVENT_CALLER_MAX_PAGES} pages x 100 runs) so the mode reports the whole window - a truncated window must never read as a clean one (#846's page-ceiling class)" >&2
  exit 1
fi
printf 'run_count=%s\n' "$event_run_count"
