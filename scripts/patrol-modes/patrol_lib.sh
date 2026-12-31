# shellcheck shell=bash
# shellcheck disable=SC2154  # mode, now, lookback_hours and the mode contract vars are assigned here or by the dispatcher before any mode file is sourced; shellcheck cannot see across the source boundary
# shellcheck disable=SC2034
# The library's globals (mode, now, lookback_hours, emit_summary_lib,
# EVENT_CALLER_DEFAULT_WINDOW_HOURS, EVENT_CALLER_MAX_PAGES,
# PATROL_ACTION_VOCABULARY) are consumed by the mode files the
# dispatcher sources after this file; shellcheck cannot see use across a
# source boundary (the notify_lib.sh shape, issue #1077).
# shellcheck disable=SC2016  # literal backtick/markdown strings in single quotes, not variable expansion
# patrol_lib.sh - the shared half of startup_failure_patrol.sh
# (the per-mode split, the #1077 notify-modes shape ported to the
# patrol dispatch).
#
# Sourced by the dispatcher (scripts/startup_failure_patrol.sh)
# BEFORE the mode dispatch, and by nothing else: a mode body runs with
# exactly the environment the pre-split monolith gave it - the same
# set flags, the same mode argument, NOW and LOOKBACK_HOURS defaults,
# the same shared vocabularies, watch tables, window constants and
# the same required-var, markdown-escape and cutoff helpers. Nothing
# here dispatches; nothing here prints. A mode file must never re-set
# these - the dispatcher owns the mode argument, this library owns
# everything the mode inherits.
#
# The split is mechanical: every mode body moved verbatim from the
# monolith's case arm (de-indented one level), so this library
# carries the globals and helpers those bodies reference. The
# mode-arm lockstep gate (scripts/check_mode_arm_lockstep.py,
# #1044/#1068) derives the arm set from the dispatcher and pins the
# unknown-mode error string and the per-mode suite coverage to it in
# both directions, so the three lockstep sites stay held together
# through the split.

# Required env vars:
#   REPOSITORY        - e.g. "kubestellar/homebrew-tap" (list-runs,
#                       patrol-body, clean-window-body, patrol-summary,
#                       stuck-queued-count, stuck-inprogress-count)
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
#                       (default 26). A non-numeric, zero, or
#                       leading-zero value fails loudly (a positive
#                       integer is required): a broken window
#                       computation must not read as a clean burst
#                       window. In list-runs the window's lower bound
#                       is NOW minus LOOKBACK_HOURS (the shared `now`
#                       clock, never the raw wall clock - tracker
#                       #1232): a pinned NOW keeps a fixture's window
#                       arithmetic exact at any wall clock the suite
#                       runs at.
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
#                       non-numeric, zero, or leading-zero value fails
#                       loudly exactly like LOOKBACK_HOURS, for the
#                       same false-all-clear reason: a broken window
#                       computation must not read as a clean queue.
#   STUCK_INPROGRESS_THRESHOLD_HOURS - stuck-inprogress-count only:
#                       how old a run still `in_progress` must be
#                       before it counts as stuck (default 6; every
#                       genuine run of any workflow in this repository
#                       finishes in minutes, so 6h is far above any
#                       legitimate execution while still catching a
#                       same-day residue, the same discrimination
#                       STUCK_THRESHOLD_HOURS holds for the queued
#                       class). A non-numeric, zero, or leading-zero
#                       value fails loudly exactly like
#                       LOOKBACK_HOURS, for the same false-all-clear
#                       reason: a broken window computation must not
#                       read as a clean window.
#   EVENT_CALLER_WINDOW_HOURS - event-caller-failure-count only: the
#                       lookback window for the event-triggered
#                       reusable-caller class (default 26, a separate
#                       value from LOOKBACK_HOURS - the burst class's
#                       evidence window and this class's lookback
#                       bound different questions, and coupling them
#                       would widen one by widening another). A
#                       non-numeric, zero, or leading-zero value
#                       fails loudly exactly like LOOKBACK_HOURS, for
#                       the same false-all-clear reason: a broken
#                       window computation must not read as a clean
#                       window.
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
# stuck-inprogress-count exit status: 0 on a successful query whether
# the count is zero or non-zero (a non-zero count is the detected
# state, the alarm branch belongs to the caller), 1 on a failed or
# unparsable query or a non-numeric
# STUCK_INPROGRESS_THRESHOLD_HOURS, so a dead query can never read as
# a clean window.
# event-caller-failure-count exit status: 0 on a successful query
# whether the count is zero or non-zero (a non-zero count is the
# detected state, the alarm branch belongs to the caller), 1 on a
# failed or unparsable query, a non-numeric EVENT_CALLER_WINDOW_HOURS,
# or a page-cap-exhausted walk, so a dead or truncated query can never
# read as a clean window.
#
# Stdout-only structured output: no exporter, metrics backend, or
# off-box data flow is added.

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
# standalone-fixture discipline test_startup_failure_patrol.list-runs.sh's
# stub-driven cases already rely on.
emit_summary_lib="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)/lib_emit_summary.sh"

# The burst class the patrol scopes to (the cutoff's event).
PATROL_EVENT="pull_request_target"

# The watch table for event-caller-failure-count (the tap port of
# console-kb#4311 / console#26039): the event-triggered
# workflows that delegate their ENTIRE job body to a
# kubestellar/infra reusable at a pinned SHA and so sit outside every
# startup-failure detector this repository runs - the alert's watch
# list (no workflow_run arm can observe a startup_failure source
# anyway, console-kb#3980), list-runs (pull_request_target-only, by
# design for the burst class), the liveness table (schedule:-bearing
# files only) and the stuck-queued window (concluded runs are not
# queued). Each line is `<file>|<name>`: `file` is the
# .github/workflows/ filename the drift suite pins presence-and-shape
# for (a deleted workflow file leaves a stale entry; a ninth
# event-triggered infra caller lands un-enumerated), `name` is the
# workflow name as the Actions API serves it, the membership set the
# mode's --jq projection inlines (a run's payload carries name, not
# its file). Both fields are required per entry: the projection keys
# on names because the runs endpoint exposes no server-side name
# filter, and the drift pin keys on files because a name alone cannot
# prove the file still exists. The table is enumerated here rather
# than derived from the workflows directory at run time so the drift
# suite's both-directions pin is the enforcement (a derived table
# would silently drop a deleted-then-restored caller). The
# copilot-automation.yml entry is the #1294 widening: a
# pull_request_target + workflow_dispatch caller whose DISPATCHED
# runs are dropped by the burst projection's event-scoped select and
# by nothing else, so its entry covers the dispatch arm the burst
# arm cannot (its pull_request_target runs stay with list-runs,
# which keys on the event, not the name - no double count).
#
# The class hit this tap on 2026-07-03 01:40-03:15 UTC (four runs:
# add-help-wanted x2, assignment-helper x2, all zero-job
# startup_failures - run ids 28632807156, 28634872723, 28635957169,
# 28635994692), the same org-wide permissions-reshape window console
# records as its #20190 instance (88 feedback + 39 label-helper runs
# there over 3.25 days, found by a chance audit, not a detector).
EVENT_CALLER_WATCH_TABLE='add-help-wanted.yml|Add Help Wanted Label
assignment-helper.yml|Assignment Helper
copilot-automation.yml|Copilot PR Automation
copilot-dco.yml|Copilot DCO
feedback.yml|Feedback Wanted
greetings.yml|Greetings
ai-fix.yml|AI Fix with Copilot
label-helper.yml|Label Helper'

# The default window for event-caller-failure-count, in hours. 26h
# mirrors LOOKBACK_HOURS's slightly-more-than-a-day shape so a daily
# patrol never misses a straddling window, and is deliberately a
# SEPARATE value from LOOKBACK_HOURS and STUCK_THRESHOLD_HOURS: the
# burst class's evidence window, the never-started class's age bound
# and this class's lookback bound different questions, and coupling
# them would widen one by widening another. Overridable via
# EVENT_CALLER_WINDOW_HOURS (validated by the same
# malformed-value-fails-loudly contract the other windows carry:
# non-numeric, zero and leading-zero values all refuse).
EVENT_CALLER_DEFAULT_WINDOW_HOURS=26

# The page-walk bound for event-caller-failure-count: how many pages
# of 100 raw runs the count walk may fetch before the cap exhaustion
# is fatal. A 26h window holds at most ~1100 startup_failure runs on
# the worst day this repository has recorded (the 2026-12-09 tail day
# served 490 of the 512 on record), so 10 pages x 100 runs covers any
# real window with the same headroom MAX_PAGES gives list-runs;
# beyond it the mode fails loudly (never reports a truncated window
# as a clean one - the #846 class's contract, the same rule list-runs
# carries one tier up). A separate constant from MAX_PAGES so the
# burst walk's bound and this walk's bound can move independently.
EVENT_CALLER_MAX_PAGES=10

# event_caller_names - the watch table's workflow names as a plain
# list (the membership set the mode's --jq projection inlines), kept
# derived from the table so the two cannot drift apart.
event_caller_names() {
  printf '%s\n' "$EVENT_CALLER_WATCH_TABLE" | while IFS='|' read -r _f n; do
    [ -n "$n" ] && printf '%s\n' "$n"
  done
}

# event_caller_jq - renders the full event-caller-failure-count
# projection: the `# page_runs <n>` raw-count marker (BEFORE the name
# filter, because pagination keys on it - during a watched-name
# incident the page is full of OTHER workflows' startup_failure runs
# too, so a name-filtered count compared against per_page would read
# any full mixed page as partial and stop pagination early, the exact
# early-stop truncation the RUNS_JQ contract forbids for the burst
# class) plus one run id per watched-name run. Deliberately NO
# `# window_total` marker (unlike list-runs): the response's
# server-computed total_count is the repository-wide startup_failure
# total for the window, ALL workflow names, watched or not - emitting
# it would invite reading the wrong number as the mode's count.
event_caller_jq() {
  local membership="" name
  while IFS= read -r name; do
    [ -n "$name" ] || continue
    if [ -n "$membership" ]; then membership="${membership} or "; fi
    membership="${membership}.name == \"${name}\""
  done <<EOFJ
$(event_caller_names)
EOFJ
  printf '%s' "(.workflow_runs
  | (. | length | \"# page_runs \" + tostring),
    (map(select(${membership}))
    | .[] | (.id | tostring)))"
}

# The default window for stranded-check-count, in hours. 26h mirrors
# the other window modes' slightly-more-than-a-day shape so a daily
# patrol never misses a straddling window, and is deliberately a
# SEPARATE value from LOOKBACK_HOURS, STUCK_THRESHOLD_HOURS and
# EVENT_CALLER_WINDOW_HOURS: this class's lookback bounds its own
# question (which (workflow, branch) pairs' newest runs are cancelled
# on open PRs), and coupling it to another window would widen or
# narrow one by moving another. Overridable via
# STRANDED_CHECK_WINDOW_HOURS (validated by the same
# malformed-value-fails-loudly contract the other windows carry:
# non-numeric, zero and leading-zero values all refuse).
STRANDED_CHECK_DEFAULT_WINDOW_HOURS=26

# The page-walk bound for stranded-check-count: how many pages of 100
# raw pull_request_target runs the walk may fetch before the cap
# exhaustion is fatal. A 26h window holds at most ~1000 such runs on
# the busiest burst day this repository has recorded (the 2026-12-09
# remediation day), so 10 pages x 100 runs covers any real window with
# the same headroom EVENT_CALLER_MAX_PAGES gives its walk; beyond it
# the mode fails loudly (never reports a truncated window as a clean
# one - the #846 class's contract). A separate constant so the two
# walks' bounds can move independently.
STRANDED_CHECK_MAX_PAGES=10

# The default window for cancelled-failure-count, in hours. 26h mirrors
# the other window modes' slightly-more-than-a-day shape so a daily
# patrol never misses a straddling window, and is deliberately a
# SEPARATE value from LOOKBACK_HOURS, STUCK_THRESHOLD_HOURS,
# EVENT_CALLER_WINDOW_HOURS and STRANDED_CHECK_WINDOW_HOURS: this
# class's lookback bounds its own question (which cancelled `main`
# runs hid a failing job), and coupling it to another window would
# widen or narrow one by moving another. Overridable via
# CANCELLED_FAILURE_WINDOW_HOURS (validated by the same
# malformed-value-fails-loudly contract the other windows carry:
# non-numeric, zero and leading-zero values all refuse).
CANCELLED_FAILURE_DEFAULT_WINDOW_HOURS=26

# The page-walk bound for cancelled-failure-count's run walk: how many
# pages of 100 raw main-branch runs (every conclusion, the header's
# client-side select note) the walk may fetch before the cap
# exhaustion is fatal. The raw page the window query returns holds
# every main run in the window, not only cancelled ones: measured
# live 2026-12-31, the 26h window held 268 runs (the busiest recent
# days hold 300+), so the raw page count is what the cap arithmetic
# must bound. The cancelled subset the projection emits stays in the
# single digits per day (the legitimate merge-train cancels plus the
# twin-push intermediates), so the JOB walk below stays cheap while
# this RUN walk pages the mixed window; 10 pages x 100 runs covers a
# thousand-run window with the same headroom the other paged walks
# carry, and beyond it the mode fails loudly (never reports a
# truncated window as a clean one - the #846 class's contract). A
# separate constant so the walks' bounds can move independently.
CANCELLED_FAILURE_MAX_PAGES=10

# The page-walk bound for cancelled-failure-count's per-run job walk:
# how many pages of 100 jobs one candidate run's jobs query may fetch
# before the cap exhaustion is fatal. No workflow in this repository
# runs anywhere near 1000 jobs (the busiest brew-ci gate carries a
# handful), so 10 pages x 100 jobs is pure headroom; a run whose job
# set exceeds it has not been read to its verdict, and an unread
# verdict is fatal, never a clean one - the same truncation contract
# the run walk carries one tier up.
CANCELLED_FAILURE_MAX_JOB_PAGES=10

# The default window for push-dispatch-failure-count, in hours. 26h
# mirrors the other window modes' slightly-more-than-a-day shape so a
# daily patrol never misses a straddling window, and is deliberately a
# SEPARATE value from LOOKBACK_HOURS, STUCK_THRESHOLD_HOURS,
# EVENT_CALLER_WINDOW_HOURS, STRANDED_CHECK_WINDOW_HOURS and
# CANCELLED_FAILURE_WINDOW_HOURS: this class's lookback bounds its own
# question (which push/dispatch runs never started), and coupling it
# to another window would widen or narrow one by moving another.
# Overridable via PUSH_DISPATCH_WINDOW_HOURS (validated by the same
# malformed-value-fails-loudly contract the other windows carry:
# non-numeric, zero and leading-zero values all refuse).
PUSH_DISPATCH_DEFAULT_WINDOW_HOURS=26

# The page-walk bound for push-dispatch-failure-count: how many pages
# of 100 raw startup_failure runs the walk may fetch before the cap
# exhaustion is fatal. The worst startup_failure day this repository
# has recorded (the 2026-12-09 tail of the burst class) served 490
# runs, so 10 pages x 100 runs covers any real window with the same
# headroom EVENT_CALLER_MAX_PAGES gives its walk; beyond it the mode
# fails loudly (never reports a truncated window as a clean one - the
# #846 class's contract). A separate constant so the walks' bounds
# can move independently.
PUSH_DISPATCH_MAX_PAGES=10

# push_dispatch_jq - renders the full push-dispatch-failure-count
# projection: the `# page_runs <n>` raw-count marker (BEFORE the event
# filter, because pagination keys on it - during a push-window
# incident the page is full of OTHER events' startup_failure runs too,
# so an event-filtered count compared against per_page would read any
# full mixed page as partial and stop pagination early, the exact
# early-stop truncation the RUNS_JQ contract forbids for the burst
# class) plus one run id per push-or-dispatch run. Deliberately NO
# `# window_total` marker (unlike list-runs): the response's
# server-computed total_count is the repository-wide startup_failure
# total for the window, ALL events - emitting it would invite reading
# the wrong number as the mode's count. The event filter selects
# `push` and `workflow_dispatch` and drops `pull_request_target`
# (list-runs owns that arm - the two arms partition the
# startup_failure space instead of double-counting it).
push_dispatch_jq() {
  printf '%s' '(.workflow_runs
  | (. | length | "# page_runs " + tostring),
    (map(select(.event == "push" or .event == "workflow_dispatch"))
    | .[] | (.id | tostring)))'
}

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
