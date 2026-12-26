# shellcheck shell=bash
# shellcheck disable=SC2154  # the mode's env contract vars, mode, now, lookback_hours and the shared helpers are assigned by the dispatcher and patrol_lib.sh before this file is sourced; shellcheck cannot see across the source boundary
# list-runs mode of startup_failure_patrol.sh, split one file per mode
# (the #1077 notify-modes shape ported to the patrol dispatch). SOURCED by
# the dispatcher in scripts/startup_failure_patrol.sh after
# scripts/patrol-modes/patrol_lib.sh: it must never be executed
# standalone. The body below moved verbatim from the monolith's
# `list-runs` case arm (de-indented one level), and the mode's contract
# docs moved with it.
#   startup_failure_patrol.sh list-runs
#     Queries the Actions API for runs concluded `startup_failure` in
#     this repository, filters to the documented burst class (event
#     `pull_request_target`), to the last LOOKBACK_HOURS hours
#     (default 26, slightly more than a day so a daily patrol never
#     misses a burst that straddles two patrol runs), and to runs
#     created after the repository Actions policy allowing
#     `pull_request_target` was created (the burst cutoff: the
#     earliest active enabling policy's created_at from
#     repos/<owner>/<repo>/actions/policies, falling back to the
#     POLICY_CUTOFF override and then a recorded activation instant,
#     so a resolved burst's pre-fix history can never count as
#     current evidence and re-file a settled issue - the 2026-12-10
#     re-filing of five repositories, the console #25668 canonical
#     fix ported), and prints one TSV line per run:
#     `<run-id>\t<workflow-name>\t<created-at>\t<branch>`.
#     Prints nothing (exit 0) when the window is clean. The window is
#     anchored on the shared `now` clock (the NOW env override, the
#     same clock every other window mode reads): the lower bound is
#     `now` minus LOOKBACK_HOURS, never the raw wall clock, so a
#     pinned clock makes every fixture's window arithmetic exact
#     (tracker #1232: the wall-clock bound aged a fixture out of its
#     500h window overnight and reddened the daily battery on a
#     commit that changed nothing).

require REPOSITORY
# A malformed LOOKBACK_HOURS must fail loudly (the refusal contract
# patrol_lib.sh's env docs already state for this var): a non-numeric
# value makes `date -u -d` fail and sends the walk out with an empty
# lower bound, and the client-side filter then crashes on the empty
# epoch - a broken window computation must not read as a clean burst
# window. '0' is refused too: a zero-width lookback excludes every
# run, another clean-looking unmeasured window. (The `date -d` form
# cannot octal-read a leading zero, so no 10# belt is needed here.)
case "$lookback_hours" in
  ''|*[!0-9]*|0*)
    echo "startup_failure_patrol.sh: list-runs: LOOKBACK_HOURS must be a positive integer (got '${lookback_hours}')" >&2
    exit 1
    ;;
esac
gh_bin="${GH:-gh}"
# The burst cutoff (the console #25668 canonical fix, ported): a run
# created before the repository Actions policy that allows
# `pull_request_target` existed cannot evidence a current failure
# and must not count toward a burst. The 2026-12-10 re-filing of
# #945 was exactly this shape: the patrol filed a fresh tracker
# because its 26-hour lookback still held 22 pre-policy runs (the
# newest the 14:54:44Z Dec-9 run), all created before this
# repository's policy 28097 went on at ~15:38 UTC - pre-fix
# history being counted as current failure. Resolution order (see
# policy_cutoff_epoch_ms above): the policy API's earliest active
# enabling created_at; then POLICY_CUTOFF; then the recorded
# activation instant. Resolved BEFORE the walk so the policy reads
# do not interleave with the run pages. Every burst step downstream
# is gated on run_count != '0', so filtering the runs in the loop
# below makes "at least one post-policy startup_failure before
# filing" hold by construction - a window of only pre-policy runs
# reads as a clean window.
# The malformed-POLICY_CUTOFF exit inside the helper cannot cross
# the command substitution, so the helper prints the literal
# "invalid" marker for that case and the caller fails the mode.
# (The lowercase hand-off keeps shellcheck's SC2153 misspelling
# heuristic quiet: the helper's parameter is `repository`, and a
# $REPOSITORY/$repository pair at one call site reads to it as a
# typo, not a case distinction.)
cutoff_epoch="$(policy_cutoff_epoch_ms "$gh_bin" "${REPOSITORY}")"
if [ "$cutoff_epoch" = "invalid" ]; then
  exit 1
fi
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
#     A cap-exhausted walk (MAX_PAGES full pages) is FATAL, not
#     silent: the API's own `total_count` for the same window is
#     compared against the fetched total in `window_total` below,
#     and a window the cap cannot cover fails the mode (exit 1)
#     rather than reporting a truncated burst as the whole window -
#     the #846 page-ceiling class one tier up, closed for the
#     canary's count by #903 and held to the same rule here.
# No quotes around the command substitution, and 2>&1 inside it so a
# failed query's error text is captured in runs_json (the same
# swallow-into-variable contract as workflow_failure_notify.sh's
# failed-jobs mode, except here a failure is fatal: the patrol must
# not report a false all-clear).
PER_PAGE=100
MAX_PAGES=10
# The window's lower bound derives from the shared `now` clock
# (patrol_lib.sh, the NOW-overrideable instant every window mode
# reads: stranded and event-caller derive their bounds from it the
# same way), not from a bare `date -u`: a walk whose clock and its
# own fixtures disagree ages its "fresh" fixtures out of the window
# (the #1232 time-bomb class - a pinned 2026-12-05 fixture crossed
# the test's own 500h lookback boundary on 2026-12-26 and redded the
# patrol on a clean main). In production NOW is unset and `now` is
# the real clock, so the walk is unchanged.
now_epoch="$(date -u -d "$now" +%s)"
since_epoch="$(( now_epoch - 10#$lookback_hours * 3600 ))"
since_iso="$(date -u -d "@${since_epoch}" '+%Y-%m-%dT%H:%M:%SZ')"
runs_json=""
page=1
window_total=""
fetched_total=0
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
    --jq '(if .total_count then "# window_total " + (.total_count | tostring) else empty end),
          (.workflow_runs
          | (. | length | "# page_runs " + tostring),
            (map(select(.event == "pull_request_target"))
            | map([(.id | tostring), .name, .created_at, .head_branch // ""] | @tsv)
            | .[]))' 2>&1)"; then
    echo "startup_failure_patrol.sh: list-runs: gh api failed for repo=${REPOSITORY} page=${page}: ${page_json}" >&2
    exit 1
  fi
  # Strip the marker lines from the page before appending: they are
  # pagination bookkeeping, not runs.
  page_runs="$(printf '%s\n' "$page_json" | sed -n 's/^# page_runs //p')"
  page_window_total="$(printf '%s\n' "$page_json" | sed -n 's/^# window_total //p')"
  if [ -n "$page_window_total" ]; then
    window_total="$page_window_total"
  fi
  # Raw runs collected so far, summed per page (page_runs is the
  # current page's raw count, before the event filter): this is
  # the number the cap check below compares against the API's
  # total_count, so it must count every fetched page exactly once.
  fetched_total=$(( fetched_total + ${page_runs:-0} ))
  runs_json="${runs_json}$(printf '%s\n' "$page_json" | grep -v '^# \(page_runs\|window_total\) ')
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
# The cap must not truncate silently (#846's class, one tier up):
# when the walk consumed MAX_PAGES full pages without a partial
# one, the window may hold more runs than were fetched. The API's
# `total_count` (the same server-computed field canary-run-count
# reads since #903) is the exact in-window raw-run total, so when
# it exceeds the fetched total the mode fails loudly with both
# numbers instead of reporting a truncated window as complete -
# the burst body's counts, the workflow's run_count and the
# PATROL_SUMMARY record would all otherwise carry a ceiling as if
# it were the window. A stub or API variant that omits
# total_count cannot be checked this way; the walk is then
# reported unverified rather than assumed complete, so no silent
# path remains either way.
if [ "$page" -gt "$MAX_PAGES" ]; then
  # A non-numeric total_count marker (corrupt response, stub drift)
  # must not crash the comparison: treat it as absent so the
  # unverified-capped branch below reports it rather than a bash
  # arithmetic error mid-diagnostic.
  case "$window_total" in
    ''|*[!0-9]*) window_total="" ;;
  esac
  if [ -n "$window_total" ] && [ "$window_total" -gt "$fetched_total" ]; then
    echo "startup_failure_patrol.sh: list-runs: page cap truncated the window for repo=${REPOSITORY}: the API reports ${window_total} startup_failure runs since ${since_iso} but the ${MAX_PAGES}-page walk fetched only ${fetched_total}; raise MAX_PAGES (currently ${MAX_PAGES} pages x ${PER_PAGE} runs) so the patrol reports the whole window - the burst class's oldest runs, which establish burst duration, are the ones a cap drops first (#846's page-ceiling class, one tier up)" >&2
    exit 1
  fi
  if [ -z "$window_total" ]; then
    echo "startup_failure_patrol.sh: list-runs: page cap reached for repo=${REPOSITORY} and the API response carried no total_count to verify the window against: fetched ${fetched_total} runs in ${MAX_PAGES} full pages; raise MAX_PAGES (currently ${MAX_PAGES} pages x ${PER_PAGE} runs) or verify the window total by hand - a capped walk must not report a truncated window as complete (#846's page-ceiling class, one tier up)" >&2
    exit 1
  fi
fi
# Filter to the lookback window in a second pass rather than relying
# on the server-side `created=` filter alone: LOOKBACK_HOURS must
# stay overridable by tests without their fixtures caring about it,
# the window math is easier to audit as one datediff loop than as a
# jq expression, and the client-side filter is defense-in-depth
# against any clock skew between the runner and the API's created
# timestamps. Same `now`-derived epoch the server-side bound above
# uses, so the two passes cannot disagree.
since_epoch="$(( now_epoch - 10#$lookback_hours * 3600 ))"
while IFS="$(printf '\t')" read -r run_id wf_name created_at branch; do
  [ -n "$run_id" ] || continue
  created_epoch="$(date -u -d "$created_at" +%s 2>/dev/null)" || continue
  if [ "$created_epoch" -ge "$since_epoch" ] && \
     [ "$created_epoch" -ge "$cutoff_epoch" ]; then
    printf '%s\t%s\t%s\t%s\n' "$run_id" "$wf_name" "$created_at" "$branch"
  fi
done <<EOF2
$runs_json
EOF2
