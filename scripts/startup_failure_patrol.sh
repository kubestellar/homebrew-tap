#!/usr/bin/env bash
# startup_failure_patrol.sh - the scheduled Actions-API patrol the
# Scheduled Workflow Failure Runbook's response step 4 proposes for the
# correlated `pull_request_target` `startup_failure` burst class
# (runbooks/scheduled-workflow-failure.md, incident-class section).
#
# Why this exists: a `workflow_run`-triggered arm can never observe a
# source run that concluded `startup_failure` - GitHub does not start
# the downstream run for such a source (the constraint proven in
# kubestellar/console-kb#3980) - so
# .github/workflows/scheduled-workflow-failure-issue.yml cannot be
# extended to cover the burst class. The only viable detector is a
# scheduled workflow querying the Actions API over a lookback window,
# which is what .github/workflows/startup-failure-patrol.yml runs; this
# script is its tested half (the query, the lookback filter and the
# body rendering live here, not inline in the workflow, matching how
# workflow_failure_notify.sh serves the alert workflow and
# alert-canary.yml).
#
# Modes:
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
#     Prints nothing (exit 0) when the window is clean.
#   startup_failure_patrol.sh patrol-body
#     Renders the markdown body for the burst issue from the TSV on
#     stdin (the output of list-runs): the lookback window, the run
#     count, the run table, and the runbook link. Used for both the
#     new-issue and the comment-on-existing paths, like
#     workflow_failure_notify.sh's comment-body/issue-body.
#   startup_failure_patrol.sh clean-window-body
#     Renders the single resolution comment body the workflow posts on
#     the still-open burst-tracking issue when a patrol window comes
#     back clean (run_count == 0): the close condition the issue was
#     waiting on ("the burst clears and a patrol window reports a clean
#     pass", the runbook's Closing the Loop section) had no detector -
#     every patrol step used to be skipped on a clean window, so the
#     patrol went silent exactly when the issue needed its all-clear.
#     The body names the clean window, the runbook's close condition
#     and this run; closing the issue stays a human/verify-close act,
#     so an incident is never ended by automation alone.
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
#   startup_failure_patrol.sh patrol-summary
#     Emits the single-line, machine-readable outcome record for the
#     patrol run itself: `PATROL_SUMMARY: {status,run_count,
#     lookback_hours,action}` via scripts/lib_emit_summary.sh (the
#     shared bash owner of the `*: {json}` CI summary wire contract),
#     plus the generic $GITHUB_STEP_SUMMARY table when that variable
#     is set. Called from the workflow's final `if: always()` step
#     (after the list, check, comment and issue steps) so the record
#     appears on every exit path and can report what the workflow did -
#     the same every-sibling-emits-one convention fuzz_summary.sh,
#     brew_ci_summary.sh, unittest_summary.sh and jscpd-ratchet.mjs
#     established (#544, #730, #726, #735, #811, #829). The patrol is
#     the only detector for the burst class, so its own outcome record
#     is the one place a silently skipped or failing patrol would
#     otherwise leave nothing grep-able behind.
#
# Required env vars:
#   REPOSITORY        - e.g. "kubestellar/homebrew-tap" (list-runs,
#                       patrol-body, clean-window-body, patrol-summary,
#                       stuck-queued-count)
#   PATROL_STATUS     - patrol-summary only: "pass" (query succeeded,
#                       zero runs in the window - a clean window, the
#                       vocabulary unittest_summary.sh's status field
#                       established), "burst" (query succeeded, one or
#                       more runs - the patrol detected its class, the
#                       record's ❌ icon marks the incident, not a
#                       patrol failure), or "query_error" (the list
#                       step's query failed; run_count is unknown,
#                       never zero - a dead query must not read as a
#                       clean window)
#   RUN_COUNT         - patrol-summary only: the list step's
#                       run_count output (0 for a clean window; for
#                       query_error pass the literal "unknown" so the
#                       record cannot be mistaken for a clean zero)
# Optional:
#   LOOKBACK_HOURS    - lookback window for list-runs / window line in
#                       the body / lookback_hours field in the summary
#                       (default 26)
#   POLICY_CUTOFF     - list-runs only: ISO-8601 instant used as the
#                       burst cutoff when the repository Actions policy
#                       lookup gives none (the "configurable date"
#                       fallback; unset means the recorded activation
#                       instant 2026-12-09T15:27:20Z). A malformed value
#                       fails the patrol (never silently widens it).
#                       Epoch 0 (1970-01-01T00:00:00Z) legitimately
#                       disables the cutoff for the window-filter tests.
#   STUCK_THRESHOLD_HOURS - stuck-queued-count only: how old a run
#                       still in `queued` must be before it counts as
#                       stuck (default 6; this tap's queue latency is
#                       ~0s, so 6h is far above any legitimate delay
#                       while still catching a same-day zombie). A
#                       non-numeric value fails loudly exactly like
#                       LOOKBACK_HOURS, for the same false-all-clear
#                       reason: a broken window computation must not
#                       read as a clean queue.
#   PATROL_ACTION     - patrol-summary only: what the workflow did
#                       about the window ("none" for a clean window
#                       with no open tracking issue, "issue" or
#                       "comment" when a burst issue was filed or
#                       commented on, "clean_window" when the
#                       resolution comment was posted on a still-open
#                       tracking issue for a clean window, "skipped"
#                       when a later step was skipped after a query
#                       error); defaults to "unknown". Guarded (issue
#                       #1031): an out-of-vocabulary value exits 1
#                       before any record is emitted, and a measured
#                       PATROL_STATUS pins the allowed pairs (pass
#                       pairs none/clean_window/unknown, burst pairs
#                       issue/comment/unknown, query_error pairs
#                       unknown/skipped - the same status/action
#                       coherence the canary record's legs carry)
#   GH                - override the gh binary (used by tests)
#   NOW               - override the timestamp line (used by tests)
#   PATROL_RUN_URL    - link to the patrol run itself, appended to the
#                       body when set (used by the workflow)
#
# list-runs exit status: 0 on a successful query whether or not any runs
# were found (an empty window is a clean window, not a failure), 1 on a
# failed query so a dead patrol never reports a false all-clear.
# patrol-body exit status: 0 on success, 1 on missing env var.
# clean-window-body exit status: 0 on success, 1 on missing env var.
# patrol-summary exit status: 0 when PATROL_STATUS is "pass" or
# "burst", 1 on "query_error" or any other value, so a step wired with
# `if: always()` still surfaces the query failure through the job
# conclusion.
# stuck-queued-count exit status: 0 on a successful query whether the
# count is zero or non-zero (a non-zero count is the detected state,
# the alarm branch belongs to the caller), 1 on a failed or unparsable
# query or a non-numeric STUCK_THRESHOLD_HOURS, so a dead query can
# never read as a clean queue.
#
# Stdout-only structured output: no exporter, metrics backend, or
# off-box data flow is added.

# shellcheck disable=SC2016  # literal backtick/markdown strings in single quotes, not variable expansion
set -uo pipefail

mode="${1:-}"
now="${NOW:-$(date -u '+%Y-%m-%d %H:%M UTC')}"
lookback_hours="${LOOKBACK_HOURS:-26}"

require() {
  local var_name="$1"
  if [ -z "${!var_name:-}" ]; then
    echo "startup_failure_patrol.sh: missing required env var $var_name" >&2
    exit 1
  fi
}

# md_escape_field <string> - render <string> as inert markdown table-cell
# content (#836). The patrol body interpolates Actions-API fields into a
# GitHub issue; the run's head_branch comes from a pull request's source
# branch, which an outside PR author chooses freely (Git ref-name rules
# still allow backticks, pipes, brackets, <, > and &), and the workflow
# name is repo-maintained but untrusted input all the same. Unescaped,
# a branch name like `ev`il|[b](https://evil.example/x)` breaks out of
# the inline-code span, splits the table row and plants a live link in
# an auto-filed issue an on-call maintainer reads mid-incident.
#
# Escapes: & < > ` [ ] as HTML entities (they render as literal
# characters on GitHub, so the reader still sees the original branch
# name), and | as \| so a cell cannot break the table layout - the same
# rule lib_emit_summary.sh's step-table applies to its values. sed is
# used rather than bash ${var//pat/repl}: a literal & in a pattern
# replacement is special under bash 5.2's patsub_replacement (it reuses
# the matched text), and the entity replacements all contain &.
md_escape_field() {
  printf '%s' "$1" | sed \
    -e 's/&/\&amp;/g' \
    -e 's/</\&lt;/g' \
    -e 's/>/\&gt;/g' \
    -e 's/`/\&#96;/g' \
    -e 's/\[/\&#91;/g' \
    -e 's/\]/\&#93;/g' \
    -e 's/|/\\|/g'
}

# Sourced lazily (only the patrol-summary mode needs it) so the other
# modes keep working unchanged in fixture trees where a test copies
# this script without scripts/lib_emit_summary.sh - the same
# standalone-fixture discipline test_startup_failure_patrol.sh's
# stub-driven cases already rely on.
emit_summary_lib="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/lib_emit_summary.sh"

# The burst class the patrol scopes to (the cutoff's event).
PATROL_EVENT="pull_request_target"
# Fallback burst cutoff (ISO-8601, whole seconds UTC), used only when
# neither the repository's Actions policy API nor POLICY_CUTOFF yields
# an instant: the earliest activation instant recorded for the fleet's
# "Allow pull_request_target for PR automation workflows" policies
# (2026-12-09T15:27:20Z; this repository's own policy 28097 went on at
# ~15:38 UTC, inside the same window), so a run created before the
# remediation can never re-file a settled burst even on a runner whose
# token cannot read the policies endpoint (the repository GITHUB_TOKEN
# cannot: the endpoint needs an admin-scoped read, which is why the
# fallback is loud, not silent).
DEFAULT_POLICY_CUTOFF_ISO="2026-12-09T15:27:20Z"

# The patrol record's run-wide action vocabulary (patrol-summary's
# PATROL_ACTION leg, the console #25766 record-contract class the
# sibling repositories each closed - console #25766, docs #7932,
# console-kb #4197/#4238, kubestellar-mcp #1595, console-marketplace
# #1335 - and this repository's own canary record closed for its two
# action legs, #1020 and #1028): the workflow's four measured actions
# plus the two not-measured states. "none" is a MEASURED clean window
# the workflow filed nothing about; "clean_window" is the measured
# clean window that posted its all-clear comment on a still-open
# tracker (the resolution half no sibling leg carries); "issue" and
# "comment" are the burst arm's two filings; "skipped" is the
# alarm-steps-skipped-after-a-dead-query state the workflow's
# expression writes when the list step failed; "unknown" is the
# absent binding. One shared constant so the mode's case spelling and
# the tests cannot drift apart (the same rule STUCK_ACTION_VOCABULARY
# and CANARY_ACTION_VOCABULARY follow in workflow_failure_notify.sh,
# and the same value set the PATROL_ACTION env doc above names).
PATROL_ACTION_VOCABULARY='none|issue|comment|clean_window|skipped|unknown'

# policy_cutoff_epoch_ms <gh_bin> <repo_slug>
# Resolves the burst cutoff, in epoch seconds, that list-runs filters
# the window against (the console #25668 canonical fix, ported to this
# shell copy the same way kubestellar-mcp #1553 and
# console-marketplace #1284 ported theirs). Resolution order:
#   1. Policy activation (primary): read
#      repos/<owner>/<repo>/actions/policies, then each policy's detail
#      for its allowed_events, and take the EARLIEST created_at among
#      active policies that allow $PATROL_EVENT. Earliest, not latest,
#      so a later enabling policy cannot push the cutoff past genuine
#      post-activation failures.
#   2. POLICY_CUTOFF env (fallback 1): an ISO-8601 instant. A malformed
#      value fails the patrol (exit 1) instead of widening the window -
#      reading it as "no cutoff" would re-open the re-filing bug, the
#      same contract a non-numeric LOOKBACK_HOURS would break.
#   3. DEFAULT_POLICY_CUTOFF_ISO (fallback 2), logged on stderr because
#      a silent fallback would hide a token-permission change that
#      quietly pins the cutoff to the built-in default.
# The policy lookup is best-effort BY DESIGN: the policies endpoint is
# not readable by the repository token the patrol runs with (a 403 is
# the expected live shape), so a failed lookup falls back loudly and
# the patrol still runs with the recorded instant - it never widens
# the window and never dies on the 403.
policy_cutoff_epoch_ms() {
  local gh_bin="$1" repo_slug="$2" policy_ids detail_tsv earliest_ms ms
  earliest_ms=""
  # The list projection emits one line per policy: `id\tcreated_at`.
  # A failed or unparsable lookup is NOT fatal here (the policies
  # endpoint needs an admin-scoped read the repository token lacks, so
  # a 403 is the expected live shape on the runner): the fallbacks
  # below carry the window, loudly.
  if policy_ids="$("$gh_bin" api "repos/${repo_slug}/actions/policies" \
      --jq '(.policies // []) | map([(.id | tostring), (.created_at // "")] | @tsv) | .[]' 2>/dev/null)"; then
    # Walk each policy's detail for its allowed_events (the list
    # endpoint omits the rules array, where the allow-list lives). The
    # detail projection emits one line per rule that allows the event:
    # `created_at\tenforcement` - so a policy without an allowing
    # restrict_action_events rule contributes no line at all.
    while IFS="$(printf '\t')" read -r policy_id _list_created; do
      [ -n "$policy_id" ] || continue
      # One detail read per policy: the projection emits exactly one
      # `created_at\tenforcement\tallows` line, where the third field
      # is the event name ONLY when a restrict_action_events rule's
      # allow-list names it (the collected stream is empty otherwise,
      # and join of an empty array is the empty string), so a policy
      # that does not allow the event still yields a parseable line
      # with an empty third field.
      detail_tsv="$("$gh_bin" api \
        "repos/${repo_slug}/actions/policies/${policy_id}" \
        --jq "[.created_at, .enforcement, ([(.rules // []) | map(select(.type == \"restrict_action_events\") | (.parameters.allowed_events // []) | .[]) | .[] | select(. == \"${PATROL_EVENT}\")] | join(\"\"))] | @tsv" 2>/dev/null || true)"
      if [ -n "$detail_tsv" ]; then
        local pol_created pol_enforcement allows
        pol_created="$(printf '%s' "$detail_tsv" | cut -f1)"
        pol_enforcement="$(printf '%s' "$detail_tsv" | cut -f2)"
        allows="$(printf '%s' "$detail_tsv" | cut -f3)"
        if [ "$pol_enforcement" = "active" ] && [ "$allows" = "$PATROL_EVENT" ]; then
          ms="$(date -u -d "$pol_created" +%s 2>/dev/null)" || ms=""
          if [ -n "$ms" ] && [ "$ms" -gt 0 ] 2>/dev/null; then
            if [ -z "$earliest_ms" ] || [ "$ms" -lt "$earliest_ms" ]; then
              earliest_ms="$ms"
            fi
          fi
        fi
      fi
    done <<EOF3
$(printf '%s\n' "$policy_ids")
EOF3
  else
    echo "startup_failure_patrol.sh: list-runs: policy lookup failed for repo=${repo_slug}; falling back to POLICY_CUTOFF / ${DEFAULT_POLICY_CUTOFF_ISO}" >&2
  fi
  if [ -n "$earliest_ms" ]; then
    printf '%s\n' "$earliest_ms"
    return 0
  fi
  # Loud in both fallback arms: a silent one would hide a token change
  # or a policy edit that quietly pins the cutoff to the fallback.
  if [ -z "${POLICY_CUTOFF:-}" ]; then
    echo "startup_failure_patrol.sh: list-runs: no active policy allows ${PATROL_EVENT} in repo=${repo_slug}; using the recorded activation instant ${DEFAULT_POLICY_CUTOFF_ISO}" >&2
  else
    echo "startup_failure_patrol.sh: list-runs: no active policy allows ${PATROL_EVENT} in repo=${repo_slug}; falling back to POLICY_CUTOFF / ${DEFAULT_POLICY_CUTOFF_ISO}" >&2
  fi
  if [ -n "${POLICY_CUTOFF:-}" ]; then
    # A parse failure is the only invalid shape: epoch 0 (1970-01-01) is
    # a legitimate "disable the cutoff" value the window-filter tests
    # use, so emptiness (not smallness) is the refusal condition.
    ms="$(date -u -d "${POLICY_CUTOFF}" +%s 2>/dev/null)" || ms=""
    case "$ms" in
      ''|*[!0-9]*)
        echo "startup_failure_patrol.sh: invalid POLICY_CUTOFF '${POLICY_CUTOFF}' (expected an ISO-8601 instant)" >&2
        printf 'invalid\n'
        return 0
        ;;
    esac
    printf '%s\n' "$ms"
    return 0
  fi
  date -u -d "${DEFAULT_POLICY_CUTOFF_ISO}" +%s
}

case "$mode" in
  list-runs)
    require REPOSITORY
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
    since_iso="$(date -u -d "${lookback_hours} hours ago" '+%Y-%m-%dT%H:%M:%SZ')"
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
    # timestamps.
    since_epoch="$(date -u -d "${lookback_hours} hours ago" +%s)"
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
    ;;
  patrol-body)
    require REPOSITORY
    printf '## pull_request_target startup_failure burst\n\n'
    printf 'The scheduled Actions-API patrol found `pull_request_target` workflow runs that concluded `startup_failure` in the last %s hours.\n\n' "$lookback_hours"
    printf '| Detail | Value |\n'
    printf '|--------|-------|\n'
    printf '| **Repository** | `%s` |\n' "$REPOSITORY"
    printf '| **Detected** | %s |\n' "$now"
    if [ -n "${PATROL_RUN_URL:-}" ]; then
      printf '| **Patrol run** | %s |\n' "$PATROL_RUN_URL"
    fi
    printf '\n'
    run_count=0
    branch_summary=""
    while IFS="$(printf '\t')" read -r run_id wf_name created_at branch; do
      [ -n "$run_id" ] || continue
      if [ "$run_count" -eq 0 ]; then
        printf '| Run | Workflow | Created | Branch |\n'
        printf '|-----|----------|---------|--------|\n'
      fi
      # wf_name and branch are escaped (#836): both can carry markdown
      # metacharacters, and branch is attacker-chosen via a PR source
      # branch. run_id and created_at come from the API and are inert.
      printf '| [%s](https://github.com/%s/actions/runs/%s) | %s | %s | `%s` |\n' \
        "$run_id" "$REPOSITORY" "$run_id" "$(md_escape_field "$wf_name")" \
        "$created_at" "$(md_escape_field "$branch")"
      run_count=$((run_count + 1))
      # No grep -q here (SIGPIPE race under pipefail, the class #907
      # filed for the test library's assert helpers): grep -q exits at
      # the first match while printf is still writing, so on a large
      # branch_summary the writer takes SIGPIPE (141), pipefail fails
      # the pipeline with the needle PRESENT, and the branch is
      # appended a second time - inflating branch_count below. grep
      # without -q reads all stdin, so the writer can never race it;
      # exit-status semantics are identical.
      if ! printf '%s\n' "$branch_summary" | grep -xF "$branch" >/dev/null; then
        branch_summary="${branch_summary}${branch}
"
      fi
    done
    branch_count="$(printf '%s' "$branch_summary" | grep -c .)"
    printf '\n**%s run(s) across %s branch(es).**\n\n' \
      "$run_count" "$branch_count"
    printf 'Follow the [incident-class section of the Scheduled Workflow Failure runbook](https://github.com/%s/blob/main/runbooks/scheduled-workflow-failure.md#incident-class-correlated-startup_failure-bursts-on-pull_request_target-workflows): verify the burst signature, corroborate against sibling repositories before assuming a repo-local cause, and do not change any `.github/workflows/` file in response to a sibling-correlated burst.\n\n' "$REPOSITORY"
    printf -- '---\n'
    printf '*This issue was automatically created by the startup-failure patrol workflow.*\n'
    ;;
  clean-window-body)
    # The resolution half of the burst-tracking issue's close condition:
    # the burst half was always covered (the burst steps above), but
    # "and a patrol window reports a clean pass" had no detector - on a
    # clean window every one of those steps is skipped, so the issue
    # waited forever for an all-clear the patrol never delivered. The
    # workflow calls this mode from the clean-window resolution step
    # (run_count == 0 && an open dedup issue exists) and posts the body
    # as one comment. The issue is not closed here: a human (or the
    # verify-close lane) closes it with this evidence, keeping a person
    # in the loop on ending an incident.
    require REPOSITORY
    printf '## Clean window: pull_request_target startup_failure burst\n\n'
    printf 'The scheduled Actions-API patrol found **zero** `pull_request_target` workflow runs that concluded `startup_failure` in the last %s hours.\n\n' "$lookback_hours"
    printf '| Detail | Value |\n'
    printf '|--------|-------|\n'
    printf '| **Repository** | `%s` |\n' "$REPOSITORY"
    printf '| **Clean window reported** | %s |\n' "$now"
    if [ -n "${PATROL_RUN_URL:-}" ]; then
      printf '| **Patrol run** | %s |\n' "$PATROL_RUN_URL"
    fi
    printf '\n'
    printf "This is the close condition this issue was waiting on: the runbook's Closing the Loop section keeps the auto-filed burst issue open until the burst clears **and** a patrol window reports a clean pass. Both halves now hold: the burst steps of the patrol stopped firing, and this run's %s-hour lookback found no in-class run.\n\n" "$lookback_hours"
    printf "A maintainer can close this issue with this comment as the evidence (the patrol deliberately does not close it itself, so ending an incident stays a human act). If the burst recurs, the patrol files or comments on this issue again within its next %s-hour window.\n\n" "$lookback_hours"
    printf -- '---\n'
    printf '*This comment was automatically created by the startup-failure patrol workflow.*\n'
    ;;
  patrol-summary)
    require REPOSITORY
    require PATROL_STATUS
    require RUN_COUNT
    # The run-wide action leg's vocabulary guard (issue #1031, the
    # same fail-fast contract the canary's STUCK_ACTION and
    # CANARY_ACTION guards carry): a typo'd or renamed binding exits 1
    # without emitting a record that reads as a run that happened. The
    # case spelling mirrors PATROL_ACTION_VOCABULARY's members
    # exactly, so the constant and the spelling cannot drift apart
    # (a re-worded member changes both here and in the tests).
    patrol_action="${PATROL_ACTION:-unknown}"
    case "$patrol_action" in
      none|issue|comment|clean_window|skipped|unknown) ;;
      *)
        echo "startup_failure_patrol.sh: patrol-summary: PATROL_ACTION must be one of ${PATROL_ACTION_VOCABULARY} (got '${patrol_action}')" >&2
        exit 1
        ;;
    esac
    # The run-wide status/action pair coherence (issue #1031, the same
    # broken-hand-off class the canary's status/action checks reject):
    # a measured PATROL_STATUS pins what the run-wide action leg may
    # say, because the workflow writes PATROL_ACTION on the exit path
    # the burst window selected - the burst steps are gated on
    # run_count != '0', the clean-window resolution step on
    # run_count == '0', and both sit behind the list step's success.
    # A pass window only reaches the arms that cannot have filed
    # (none, or clean_window when an open tracker got its all-clear);
    # a burst window always reaches a filing arm, so burst/none is
    # the invisible-filing shape (a run that opened a tracker reading
    # as an idle run in the one grep-able line) and burst/clean_window
    # is a crossed binding; a query_error status never reached any
    # burst step at all, so only the absent-binding unknown describes
    # it - plus the documented word `skipped`, which the workflow's
    # expression writes on the dead-query arm (the tap sibling's #855
    # wiring shape kb's #4238 vocabulary also accepts, so a future
    # tap-shaped wiring is never refused). An unknown action keeps
    # every status - the one-sided rule the canary's coherence guards
    # carry (a caller that binds no PATROL_ACTION is unmeasured, not
    # wrong), and the polarity that keeps by-hand runs and pre-guard
    # sibling ports working.
    if [ "$PATROL_STATUS" = "pass" ]; then
      case "$patrol_action" in
        unknown|none|clean_window) ;;
        *)
          echo "startup_failure_patrol.sh: patrol-summary: a pass PATROL_STATUS requires PATROL_ACTION none or clean_window (got '${patrol_action}')" >&2
          exit 1
          ;;
      esac
    fi
    if [ "$PATROL_STATUS" = "burst" ]; then
      case "$patrol_action" in
        unknown|issue|comment) ;;
        *)
          echo "startup_failure_patrol.sh: patrol-summary: a burst PATROL_STATUS requires a filing PATROL_ACTION, not none (got '${patrol_action}')" >&2
          exit 1
          ;;
      esac
    fi
    if [ "$PATROL_STATUS" = "query_error" ] && [ "$patrol_action" != "unknown" ] && [ "$patrol_action" != "skipped" ]; then
      echo "startup_failure_patrol.sh: patrol-summary: a query_error PATROL_STATUS requires PATROL_ACTION unknown or skipped (got '${patrol_action}')" >&2
      exit 1
    fi
    # shellcheck source=scripts/lib_emit_summary.sh
    . "$emit_summary_lib"
    # run_count keeps its caller-given form: 0 for a clean window, N for
    # a burst, or the literal "unknown" after a failed query. Forcing
    # every value through :str keeps "unknown" from being read as a
    # clean zero by anything parsing the record numerically, and keeps a
    # numeric count textual so 0-vs-unknown stays distinguishable in the
    # fixed key order below.
    # shellcheck disable=SC2153  # RUN_COUNT is a caller-supplied env var, not a misspelling of the run_count key below it
    emit_ci_summary PATROL_SUMMARY \
      status:str="${PATROL_STATUS}" \
      run_count:str="${RUN_COUNT}" \
      lookback_hours="$lookback_hours" \
      action:str="${patrol_action}"
    # A query_error (or an unexpected status value) must not read as a
    # passing patrol: the record is emitted first (so the failure is
    # still grep-able), then the exit status carries it to the job
    # conclusion for an if: always() step.
    if [ "$PATROL_STATUS" != "pass" ] && [ "$PATROL_STATUS" != "burst" ]; then
      exit 1
    fi
    ;;
  stuck-queued-count)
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
    stuck_threshold_hours="${STUCK_THRESHOLD_HOURS:-6}"
    case "$stuck_threshold_hours" in
      ''|*[!0-9]*)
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
    ;;
  *)
    echo "startup_failure_patrol.sh: unknown mode '$mode' (expected list-runs|patrol-body|clean-window-body|patrol-summary|stuck-queued-count)" >&2
    exit 1
    ;;
esac
