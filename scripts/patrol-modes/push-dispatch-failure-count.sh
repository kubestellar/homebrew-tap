# shellcheck shell=bash
# shellcheck disable=SC2154  # the mode's env contract vars, mode, now, lookback_hours and the shared helpers are assigned by the dispatcher and patrol_lib.sh before this file is sourced; shellcheck cannot see across the source boundary
# push-dispatch-failure-count mode of startup_failure_patrol.sh, split one file per mode
# (the #1077 notify-modes shape ported to the patrol dispatch). SOURCED by
# the dispatcher in scripts/startup_failure_patrol.sh after
# scripts/patrol-modes/patrol_lib.sh: it must never be executed
# standalone. This file follows the per-mode shape the split
# established (the stuck-inprogress-count creation shape, the mode
# created after the split).
#   startup_failure_patrol.sh push-dispatch-failure-count
#     The push/dispatch startup_failure observer (issue #1294's script
#     half, the event-keyed complement of event-caller-failure-count):
#     counts runs concluded `startup_failure` whose event is `push` or
#     `workflow_dispatch` in the PUSH_DISPATCH_WINDOW_HOURS window
#     (default 26). The two arms partition the startup_failure space
#     the patrol walks instead of double-counting it: list-runs covers
#     `pull_request_target` (the burst class), event-caller-failure-
#     count covers the watch table's NAMES whatever their event, and
#     this mode covers the remaining EVENTS - so a `push` or dispatched
#     run that never started is seen no matter which workflow owns it.
#     No other detector can see this class: the alert workflow's gate
#     reads `workflow_run.conclusion == 'failure'` (`startup_failure`
#     is a different conclusion, and the workflow_run arm cannot
#     observe a startup_failure source at all - GitHub does not start
#     the downstream run, console-kb#3980), list-runs selects
#     `.event == "pull_request_target"` inside its `--jq` projection
#     (a push run is dropped by construction), event-caller-failure-
#     count keys on the seven watch-table names (`OpenSSF Scorecard`
#     is not a member), weekly-stale reads the newest run of ANY event
#     (a failing push run refreshes the freshness signal, so the arm
#     reads verdict=fresh on a workflow failing every push), the
#     stuck-queued/stuck-inprogress windows scope to `status=queued`/
#     `status=in_progress` (a startup_failure run is `completed`),
#     stranded-check-count requires an open PR on the head branch (a
#     `main` push has none), and cancelled-failure-count selects
#     `cancelled` conclusions. The class is not hypothetical: this
#     tap's OpenSSF Scorecard held **14 `push`-event `startup_failure`
#     runs on `main` between 2026-06-24T19:28:40Z and
#     2026-06-27T06:39:39Z** (run ids 28124166120 through 28281451972,
#     every one verified `total_count: 0` on its jobs endpoint), filed
#     by nothing and commented on by nothing, ended only by sync PR
#     #137's scorecard.yml permissions reshape - and the narrower
#     sibling member (a `workflow_dispatch` of `copilot-automation.yml`,
#     a pull_request_target-only caller whose dispatched runs sit in
#     the same blind spot) is preventive coverage the same mode
#     window carries (issue #1294's second member).
#     The walk is the event-caller mode's own, with the name filter
#     replaced by the event filter: one paged query over
#     `repos/<repo>/actions/runs?status=startup_failure&created=<since>..<until>`
#     (BOTH bounds server-side, the event-caller mode's clock
#     discipline), the `push`/`workflow_dispatch` event filter riding
#     the `--jq` projection (the runs endpoint exposes no server-side
#     event filter usable with `status=`, and a client-side select
#     keeps the page-raw marker's pagination key honest: a full mixed
#     page - startup_failure runs of every event - is the incident
#     shape, so pagination must key on the count BEFORE the filter),
#     a `# page_runs <n>` raw-count marker for pagination, and a
#     cap-exhausted walk FATAL (a truncated window must never read as
#     a clean one - the #846 class's contract). Exit contract: 0 on a
#     successful query whether the count is zero or non-zero (a
#     non-zero count is the detected state; the alarm branch belongs
#     to the caller), exit 1 on a failed or unparsable query, a
#     non-numeric PUSH_DISPATCH_WINDOW_HOURS, or a page-cap-exhausted
#     walk, with NO count line, so a dead query can never read as a
#     clean window. The workflow half is landed: the `Check for
#     push/dispatch startup failures` step of `alert-canary.yml` reads
#     the count and files the tracker, with PUSH_DISPATCH_STATUS /
#     PUSH_DISPATCH_RUN_COUNT / PUSH_DISPATCH_ACTION legs in the
#     CANARY_SUMMARY record (the wired-with-the-step order the
#     stuck-inprogress and cancelled-failure families took); this
#     header is held to the landed state in both directions by
#     scripts/test_script_docstring_wiring_doc_drift.py (the #1152
#     class's pin).

# The push/dispatch startup_failure observer (issue #1294's script
# half): counts runs concluded `startup_failure` whose event is `push`
# or `workflow_dispatch` in the PUSH_DISPATCH_WINDOW_HOURS window
# (default 26). No existing detector can see the class: the conclusion
# arms read conclusions it does not carry or sources they cannot
# observe, the liveness arm reads its own timestamps as freshness, the
# status arms scope to statuses it is outside by definition, and the
# PR-keyed arm requires a PR a `main` push never has. The class is
# proven live on this tap (the 14-run OpenSSF Scorecard push streak of
# 2026-06-24..27, run 28124166120 the earliest).
require REPOSITORY
# A non-numeric PUSH_DISPATCH_WINDOW_HOURS would make the window
# computation fail silently, the API would answer the broken window
# with total_count-shaped zeros, and the mode would report a clean
# window it never checked - the exact false all-clear the exit-1
# contract exists to prevent (the LOOKBACK_HOURS, STUCK_THRESHOLD_HOURS
# and EVENT_CALLER_WINDOW_HOURS guards, applied here the same way).
# '0' is refused with the same message: a zero-width window measures
# nothing (the message says positive).
push_dispatch_window_hours="${PUSH_DISPATCH_WINDOW_HOURS:-$PUSH_DISPATCH_DEFAULT_WINDOW_HOURS}"
case "$push_dispatch_window_hours" in
  ''|*[!0-9]*|0*)
    echo "startup_failure_patrol.sh: push-dispatch-failure-count: PUSH_DISPATCH_WINDOW_HOURS must be a positive integer (got '${push_dispatch_window_hours}')" >&2
    exit 1
    ;;
esac
gh_bin="${GH:-gh}"
# BOTH window bounds are stated server-side (the event-caller mode's
# discipline): an open-ended page serves the repository's NEWEST
# matching runs - this tap holds 512 startup_failure runs on record,
# all newer than the June 2026 push window, so a historical by-hand
# query would page through every newer run first and count zero. The
# upper bound is the walk's own clock, floored to the second, so a
# historical run counts exactly its window and a patrol run counts
# nothing created after its own clock. NOW is the same env clock every
# other window mode reads (the `now` line's ISO instant, second
# precision), so the mode cannot drift onto a different clock shape.
push_dispatch_now_epoch="$(date -u -d "$now" +%s)"
push_dispatch_since_epoch="$(( push_dispatch_now_epoch - 10#$push_dispatch_window_hours * 3600 ))"
push_dispatch_since="$(date -u -d "@${push_dispatch_since_epoch}" '+%Y-%m-%dT%H:%M:%SZ')"
push_dispatch_until="$(date -u -d "@${push_dispatch_now_epoch}" '+%Y-%m-%dT%H:%M:%SZ')"
push_dispatch_jq_program="$(push_dispatch_jq)"
push_dispatch_run_count=0
push_dispatch_page=1
push_dispatch_fetched_total=0
while [ "$push_dispatch_page" -le "$PUSH_DISPATCH_MAX_PAGES" ]; do
  push_dispatch_page_json=""
  # gh's stderr goes to a scratch file, NOT into the captured page
  # (the #1538 shape every mode carries): a gh that succeeds while
  # warning must not read as an unparsable page, and a failed query's
  # diagnostic stays exact.
  push_dispatch_gh_stderr="$(mktemp)"
  if ! push_dispatch_page_json="$("$gh_bin" api \
    "repos/${REPOSITORY}/actions/runs?status=startup_failure&created=${push_dispatch_since}..${push_dispatch_until}&per_page=100&page=${push_dispatch_page}" \
    --jq "$push_dispatch_jq_program" 2>"$push_dispatch_gh_stderr")"; then
    echo "startup_failure_patrol.sh: push-dispatch-failure-count: gh api failed for repo=${REPOSITORY} page=${push_dispatch_page} window=${push_dispatch_since}..${push_dispatch_until}: $(cat "$push_dispatch_gh_stderr")" >&2
    rm -f "$push_dispatch_gh_stderr"
    exit 1
  fi
  if [ -s "$push_dispatch_gh_stderr" ]; then
    cat "$push_dispatch_gh_stderr" >&2
  fi
  rm -f "$push_dispatch_gh_stderr"
  # The projected page carries only the marker line and run ids. The
  # RAW page count (before the event filter) is the pagination key:
  # a full mixed page is the incident shape (the June push streak
  # shared its window with other workflows' startup_failure runs), so
  # comparing the EVENT-FILTERED count against per_page would read any
  # such page as partial and stop early - the #846 truncation the
  # event-caller marker exists to prevent.
  push_dispatch_page_runs="$(printf '%s\n' "$push_dispatch_page_json" | sed -n 's/^# page_runs //p')"
  case "$push_dispatch_page_runs" in
    ''|*[!0-9]*)
      echo "startup_failure_patrol.sh: push-dispatch-failure-count: unparsable page_runs marker for repo=${REPOSITORY} page=${push_dispatch_page} (got '${push_dispatch_page_runs}')" >&2
      exit 1
      ;;
  esac
  push_dispatch_fetched_total=$(( push_dispatch_fetched_total + push_dispatch_page_runs ))
  # The id lines are every non-marker, non-empty line of the
  # projected page. An id that is not a number is an unparsable page
  # (stub drift or a corrupt response), never a silent undercount:
  # fail loudly with the page named.
  while IFS= read -r push_dispatch_line; do
    [ -n "$push_dispatch_line" ] || continue
    case "$push_dispatch_line" in
      '# '*)
        continue
        ;;
      *[!0-9]*)
        echo "startup_failure_patrol.sh: push-dispatch-failure-count: unparsable run id '${push_dispatch_line}' for repo=${REPOSITORY} page=${push_dispatch_page}" >&2
        exit 1
        ;;
      *)
        push_dispatch_run_count=$(( push_dispatch_run_count + 1 ))
        ;;
    esac
  done <<EOFPD
$push_dispatch_page_json
EOFPD
  # A page that came back short is the last page: the API has no more
  # matching runs. The raw page count (all startup_failure runs the
  # API returned, before the event filter) is compared against 100 so
  # a full mixed page still pages on.
  if [ "${push_dispatch_page_runs:-0}" -lt 100 ]; then
    break
  fi
  push_dispatch_page=$(( push_dispatch_page + 1 ))
done
# Cap-exhausted walk: fatal, with the numbers the contract names. The
# event-filtered count so far is deliberately NOT printed as run_count
# (the alarm contract reads run_count as a measured window; a capped
# one is a truncated measurement, and its missing pages could hold the
# very runs the class exists to count - the exact false clean window
# the #846 class's contract forbids).
if [ "$push_dispatch_page" -gt "$PUSH_DISPATCH_MAX_PAGES" ]; then
  echo "startup_failure_patrol.sh: push-dispatch-failure-count: page cap exhausted for repo=${REPOSITORY} window=${push_dispatch_since}..${push_dispatch_until}: fetched ${PUSH_DISPATCH_MAX_PAGES} full pages (${push_dispatch_fetched_total} raw runs) without a partial page; raise PUSH_DISPATCH_MAX_PAGES (currently ${PUSH_DISPATCH_MAX_PAGES} pages x 100 runs) so the mode reports the whole window - a truncated window must never read as a clean one (#846's page-ceiling class)" >&2
  exit 1
fi
printf 'run_count=%s\n' "$push_dispatch_run_count"
