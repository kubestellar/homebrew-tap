# shellcheck shell=bash
# shellcheck disable=SC2016  # literal backtick/markdown strings in single quotes, not variable expansion (the monolith's file-level disable, moved with the bodies)
# shellcheck disable=SC2154  # now, repo_root_notify and the mode's env contract vars are assigned by the dispatcher and notify_lib.sh before this file is sourced; shellcheck cannot see across the source boundary
# shellcheck disable=SC2034
# The library's globals (repo_root_notify, mode, now, the four action
# vocabularies) and the require() helper are consumed by the mode files
# the dispatcher sources after this file; shellcheck cannot see use
# across a source boundary.
# notify_lib.sh - the shared half of workflow_failure_notify.sh
# (issue #1077, the per-mode split, the console-marketplace #1386
# shape ported to this repository's notify dispatch).
#
# Sourced by the dispatcher (scripts/workflow_failure_notify.sh)
# BEFORE the mode dispatch, and by nothing else: a mode body runs with
# exactly the environment the pre-split monolith gave it - the same
# set flags, the same repo root, the same lib_emit_summary owner of
# the CI summary wire contract, the same mode argument and NOW
# default, the same per-leg action vocabularies and the same
# required-var helper. Nothing here dispatches; nothing here prints.
# A mode file must never re-set these - the dispatcher owns the mode
# argument, this library owns everything the mode inherits.
#
# The split is mechanical: every mode body moved verbatim from the
# monolith's case arm (de-indented one level), so this library
# carries the globals and helpers those bodies reference. The
# mode-arm lockstep gate (scripts/check_mode_arm_lockstep.py,
# #1044/#1068) derives the arm set from the dispatcher and pins the
# unknown-mode error string and the per-mode suite coverage to it in
# both directions, so the three lockstep sites stay held together
# through the split.
# shellcheck disable=SC2016  # literal backtick/markdown strings in single quotes, not variable expansion
# shellcheck disable=SC1091  # the lib_emit_summary source path is resolved
# from repo_root_notify at run time; the source= directive above names it
# for readers, and lib_emit_summary.sh itself is shellcheck'd by the
# actionlint step's first invocation.
set -uo pipefail

repo_root_notify="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"

# The dispatcher owns the mode argument (${1}); the library only
# prepares the shared environment the mode bodies inherit. `now`
# keeps its monolith default so a mode body reads it exactly as
# before the split.
mode="${1:-}"
now="${NOW:-$(date -u '+%Y-%m-%d %H:%M UTC')}"
# shellcheck source=scripts/lib_emit_summary.sh
. "$repo_root_notify/scripts/lib_emit_summary.sh"

mode="${1:-}"
# The stuck arm's action vocabulary (canary-summary's STUCK_ACTION leg,
# the mcp #1595 / mp #1350 / console #25766 / docs #7932 / kb #4197
# sibling shape): the arm's two measured actions plus the absent
# binding. "none" is a MEASURED clean window the arm filed nothing
# about; "unknown" is the absent binding; never the other way round.
# One shared constant so the mode's case spelling and the tests cannot
# drift apart (the same rule BURST_TRACKER_TITLE follows in the patrol
# script). No "cancel_clean" member: this repository's stuck arm has no
# self-heal sweep (the cancel is a maintainer step the runbook names),
# so there is no cleared-exit action the arm could record.
STUCK_ACTION_VOCABULARY='none|issue|comment|unknown'

# The run-wide action vocabulary (canary-summary's CANARY_ACTION leg, the
# #1019 remainder): the canary's own measured actions about the
# alert-liveness window plus the two not-measured states. "none" is a
# MEASURED pass the canary filed nothing about; "skipped" is the
# alarm-steps-skipped-after-query-error state the mode's contract
# documents; "unknown" is the absent binding. One member wider than
# STUCK_ACTION_VOCABULARY because the run-wide arm has no clean/stuck
# pair to key on - a query_error status still leaves "skipped" as a
# meaningful action reading (the alarm branches were skipped, not run).
# One shared constant so the mode's case spelling and the tests cannot
# drift apart (the same rule STUCK_ACTION_VOCABULARY follows).
CANARY_ACTION_VOCABULARY='none|issue|comment|skipped|unknown'

# The patrol-liveness arm's action vocabulary (canary-summary's
# PATROL_LIVENESS_ACTION leg, the #1019 family's patrol-liveness
# member): the arm's two measured actions plus the absent binding.
# "none" is a MEASURED healthy patrol window the arm filed nothing
# about (the step's exit 0 path); "unknown" is the absent binding;
# never the other way round. No "skipped" member: unlike the run-wide
# arm the patrol-liveness step has no query-then-skip shape (the count
# query's fatal exit reds the step before any branch runs, so there is
# no skipped-alarm state to record). One shared constant so the mode's
# case spelling and the tests cannot drift apart (the same rule
# STUCK_ACTION_VOCABULARY follows).
PATROL_LIVENESS_ACTION_VOCABULARY='none|issue|comment|unknown'

# The alert-health arm's action vocabulary (canary-summary's
# ALERT_FAILURE_ACTION leg, the #1019 family's alert-health member,
# the record half of the #1063 health step's outputs): the arm's two
# measured actions plus the absent binding. "none" is a MEASURED
# clean alert-health window the arm filed nothing about (the step's
# exit 0 path); "unknown" is the absent binding; never the other way
# round. No "skipped" member: the alert-health step has no
# query-then-skip shape (the count query's capture-then-branch read
# writes the status before its fatal exit, so there is no
# skipped-alarm state to record). One shared constant so the mode's
# case spelling and the tests cannot drift apart (the same rule
# STUCK_ACTION_VOCABULARY follows).
ALERT_FAILURE_ACTION_VOCABULARY='none|issue|comment|unknown'

# The event-caller arm's action vocabulary (canary-summary's
# EVENT_CALLER_ACTION leg, the #1019 family's event-caller member,
# the record half of the event-caller-failure-count mode's future
# step outputs): the arm's two measured actions plus the absent
# binding. "none" is a MEASURED clean event-caller window the arm
# filed nothing about (the step's exit 0 path); "unknown" is the
# absent binding; never the other way round. No "skipped" member:
# like the stuck and alert-health arms, the event-caller step's
# capture-then-branch read writes the status before any fatal exit,
# so there is no skipped-alarm state to record. One shared constant
# so the mode's case spelling and the tests cannot drift apart (the
# same rule STUCK_ACTION_VOCABULARY follows).
EVENT_CALLER_ACTION_VOCABULARY='none|issue|comment|unknown'

# The stranded-check arm's action vocabulary (canary-summary's
# STRANDED_CHECK_ACTION leg, the #1019 family's stranded-check member,
# the record half of the stranded-check-count mode's future step
# outputs): the arm's two measured actions plus the absent binding.
# "none" is a MEASURED clean stranded-check window the arm filed
# nothing about (the step's exit 0 path); "unknown" is the absent
# binding; never the other way round. No "skipped" member: like the
# stuck and event-caller arms, the stranded step's capture-then-branch
# read writes the status before any fatal exit, so there is no
# skipped-alarm state to record. One shared constant so the mode's
# case spelling and the tests cannot drift apart (the same rule
# STUCK_ACTION_VOCABULARY follows).
STRANDED_CHECK_ACTION_VOCABULARY='none|issue|comment|unknown'

# The stuck-inprogress arm's action vocabulary (issue #1251's wiring
# half, the finished-jobs residue class - the stuck-run family's
# second member): "none" is a MEASURED clean stuck-inprogress window
# the arm filed nothing about (the step's exit 0 path); "unknown" is
# the absent binding; never the other way round. No "skipped" member:
# like the stuck-queued and stranded arms, the stuck-inprogress step's
# capture-then-branch read writes the status before any fatal exit, so
# there is no skipped-alarm state to record. One shared constant so
# the mode's case spelling and the tests cannot drift apart (the same
# rule STUCK_ACTION_VOCABULARY follows).
STUCK_INPROGRESS_ACTION_VOCABULARY='none|issue|comment|unknown'

# The cancelled-failure arm's action vocabulary (issue #1266's wiring
# half, the twin-push blind-spot class - the cancelled-run-with-
# failing-jobs detector): "none" is a MEASURED clean window the arm
# filed nothing about (the step's exit 0 path); "unknown" is the
# absent binding; never the other way round. No "skipped" member:
# like the stuck-queued and stranded arms, the cancelled-failure
# step's capture-then-branch read writes the status before any fatal
# exit, so there is no skipped-alarm state to record. One shared
# constant so the mode's case spelling and the tests cannot drift
# apart (the same rule STUCK_ACTION_VOCABULARY follows).
CANCELLED_FAILURE_ACTION_VOCABULARY='none|issue|comment|unknown'

# The push-dispatch arm's action vocabulary (issue #1294's wiring
# half, the push/dispatch startup_failure class - the event-keyed
# complement of the event-caller arm): "none" is a MEASURED clean
# window the arm filed nothing about (the step's exit 0 path);
# "unknown" is the absent binding; never the other way round. No
# "skipped" member: like the stuck-queued and stranded arms, the
# push-dispatch step's capture-then-branch read writes the status
# before any fatal exit, so there is no skipped-alarm state to
# record. One shared constant so the mode's case spelling and the
# tests cannot drift apart (the same rule STUCK_ACTION_VOCABULARY
# follows).
PUSH_DISPATCH_ACTION_VOCABULARY='none|issue|comment|unknown'

# The membership test the nine vocabulary guards below derive from
# (issue #1192): a guard must accept exactly the members its
# *_ACTION_VOCABULARY constant names, nothing wider, nothing
# narrower - and until this helper every guard hand-copied the
# spelling into a `case` arm, so the constant was the error message's
# text but never the guard's source. `case` cannot interpolate a
# pipe-separated alternation (an unquoted expansion's `|` is a
# literal pattern character in POSIX and bash, not an arm separator),
# so the derivation is an exact-string membership walk over the
# constant's members instead: each member is compared whole
# (`[ "$member" = "$value" ]`), so a member carrying glob
# metacharacters still matches only itself. Exit status only; the
# caller's diagnostic keeps interpolating the constant, the message
# every existing suite pin reads.
in_action_vocabulary() {
  local value="$1" vocabulary="$2" member
  local IFS='|'
  for member in $vocabulary; do
    if [ "$member" = "$value" ]; then
      return 0
    fi
  done
  return 1
}

require() {
  local var_name="$1"
  if [ -z "${!var_name:-}" ]; then
    echo "workflow_failure_notify.sh: missing required env var $var_name" >&2
    exit 1
  fi
}

