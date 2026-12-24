#!/usr/bin/env bash
# alert_issue_summary.sh — emit a single-line, machine-readable summary
# of an alert-dispatch job run, mirroring the ACTIONLINT_SUMMARY: /
# SCAN_SUMMARY: pattern in actionlint_summary.sh / scan_summary.sh (one
# script, one JOB_NAME arm per job, lib_emit_summary.sh as the bash
# owner of the shared '<PREFIX>: {json}' contract).
#
# scheduled-workflow-failure-issue.yml ("Open Issue on Scheduled
# Workflow Failure") is the alert layer's dispatch workflow - it files
# every workflow-failure tracker this repository's records justify -
# and the last workflow in that layer whose runs leave no structured
# per-run outcome record (issue #1113, the console-marketplace #1428
# class the sibling closed for its monitor pair). Verified live
# 2026-12-18: firing run 49088667281 (commented on tracker #1001)
# carries zero *_SUMMARY: lines while the same grep on a canary or
# patrol run returns several; the workflow's 4518 lifetime runs are
# overwhelmingly `skipped` (the newest 600 all are), and a skipped run
# produces zero log lines, so "saw a green run and correctly did
# nothing" and "the gate drifted so far it admits nothing" read
# identically from the Actions tab. The job's whole filing decision
# is already delegated to the tested file-alarm mode, whose write-ahead
# action=comment|issue line (#1028's rule) the step captures into a
# shell variable and never republishes - the one observable that says
# what the run did dies in the step log of every firing run.
#
# The record this script emits closes the class: one
# ALERT_ISSUE_SUMMARY: line whose action leg names what the run did
# (comment/issue/none, the literal `unknown` when unmeasured - never
# `none`, so the checked-nothing class stays distinguishable from a
# measured did-nothing, the absent-measurement polarity every record
# in this family carries).
#
# This script is invoked once per run from the "Emit CI-observability
# summary" step of the workflow's alert-issue-summary job (JOB_NAME=
# alert-issue, JOB_STATUS from needs.open-issue.result, ALERT_ISSUE_
# ACTION from the open-issue job's alert_issue_action output), the
# needs + if: always() sibling-job shape #1124 moved the record to
# after a step-level if: always() proved unable to cross the
# job-level gate, analogous to scan_summary.sh's usage in
# codeql.yml/scorecard.yml/stale.yml.
# scripts/test_alert_issue_summary_wiring_doc_drift.py holds the
# wired state in both directions.
#
# The summary line (and its $GITHUB_STEP_SUMMARY table) is emitted via
# the shared scripts/lib_emit_summary.sh, which owns the JSON
# shape/escaping contract for every *_SUMMARY: marker in this repo.
#
# Stdout-only structured output: no exporter, metrics backend, or
# off-box data flow is added, and labels are bounded
# (status/job/action/watched_count only; watched_count is derived from
# the workflow file's own watch list at run time, never pasted - the
# #810 file_count:0 lesson).
#
# Usage: JOB_STATUS=skipped JOB_NAME=alert-issue scripts/alert_issue_summary.sh
#   Required inputs (fall back to "unknown" if unset, mirroring
#   fuzz_summary.sh's outcome defaults):
#     JOB_STATUS          - the dispatch job's result as the sibling
#                           summary job binds it (needs.open-issue.result,
#                           #1124): skipped (the gate correctly
#                           rejected a green source run), success (the
#                           job ran and every step passed), failure (a
#                           step died), cancelled (a superseded run)
#     JOB_NAME            - "alert-issue" (the one job this record
#                           covers; the vocabulary guard refuses any
#                           other value so a typo cannot emit a record
#                           that reads as a different job's)
#   Optional:
#     ALERT_ISSUE_ACTION  - what the filing arm did: "comment" or
#                           "issue" (the file-alarm mode's write-ahead
#                           action line, re-published by the calling
#                           step), "none" for a measured did-nothing.
#                           Unset or off-vocabulary maps to the literal
#                           "unknown" - never "none" - so a gated-out
#                           job and a measured did-nothing stay
#                           distinguishable (the checked-nothing rule).
#     WORKFLOWS_DIR       - override the .github/workflows/ directory
#                           (used by tests), read to derive
#                           watched_count from the workflow's own
#                           on.workflow_run.workflows: watch list.
#
# Exit status: 0 if JOB_STATUS is "success", "skipped" (the dispatch
# job's correct, by-design state for a green source run - the record
# exists to name it, not to fail it) or "cancelled" (a superseded
# dispatch), 1 otherwise.

set -uo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
WORKFLOWS_DIR="${WORKFLOWS_DIR:-$REPO_ROOT/.github/workflows}"

# shellcheck source=scripts/lib_emit_summary.sh
. "$REPO_ROOT/scripts/lib_emit_summary.sh"

# The action-vocabulary membership walk (the in_action_vocabulary
# helper's exact-string shape, duplicated script-locally because this
# script does not source notify_lib.sh - the #1192 rule needs the
# derivation, not the shared file): each member is compared whole
# (`[ "$member" = "$value" ]`), so a member carrying glob
# metacharacters still matches only itself, and `case` is not usable
# (an interpolated `|` is a literal pattern character, not an arm
# separator). Exit status only; the refusal message keeps
# interpolating the constant, the same contract the notify-modes
# helper carries. check_action_vocabulary_derivation.py pins this
# function's whole-member comparison and pipe split for this site.
alert_issue_action_in_vocabulary() {
  local value="$1" vocabulary="$2" member
  local IFS='|'
  for member in $vocabulary; do
    if [ "$member" = "$value" ]; then
      return 0
    fi
  done
  return 1
}

JOB_STATUS="${JOB_STATUS:-unknown}"
JOB_NAME="${JOB_NAME:-unknown}"

# The one job this record covers. The vocabulary is one member wide on
# purpose: a JOB_NAME typo must refuse loudly (below), not emit a
# record that reads as some other job's, and a second job landing in
# the workflow later adds its own arm here in the same change.
case "$JOB_NAME" in
  alert-issue) ;;
  *)
    echo "alert_issue_summary.sh: JOB_NAME must be 'alert-issue' (got '${JOB_NAME}')" >&2
    exit 1
    ;;
esac

# The action leg's vocabulary: what the filing arm did. `comment` and
# `issue` are the file-alarm mode's two write-ahead action words; `none`
# is a measured did-nothing (a firing run whose dedup and filing both
# completed without either arm - not a state today's job produces, but
# the honest word if the filing step is ever re-shaped to measure and
# decide not to file). The absent word is `unknown`, never `none`: a
# skipped run or a step that died before any branch ran is an
# unmeasured action, not a measured did-nothing (the patrol's
# checked-nothing rule, the same polarity PATROL_ACTION /
# STUCK_ACTION / CANARY_ACTION carry). One shared constant (the
# #1192 rule the notify-modes family landed as #1193) so the guard's
# membership walk and the refusal message it interpolates cannot
# drift apart - this script is standalone (it sources only
# lib_emit_summary.sh, not notify_lib.sh), so the constant and the
# exact-string walk live here, and
# scripts/check_action_vocabulary_derivation.py's census covers this
# site as its second lib/site pair.
ALERT_ISSUE_ACTION_VOCABULARY='comment|issue|none|unknown'
alert_issue_action="${ALERT_ISSUE_ACTION:-unknown}"
if ! alert_issue_action_in_vocabulary "$alert_issue_action" "$ALERT_ISSUE_ACTION_VOCABULARY"; then
  echo "alert_issue_summary.sh: ALERT_ISSUE_ACTION must be one of ${ALERT_ISSUE_ACTION_VOCABULARY} (got '${alert_issue_action}')" >&2
  exit 1
fi

# The status/action coherence guard (the same crossed-binding class
# the patrol-summary and canary-summary coherence guards reject): a
# skipped job never reached its filing arm, so only `unknown` - or the
# documented `none`, for a future wiring that measures a did-nothing
# before the gate - can describe it; a firing job's action was
# measured, so `unknown` on a success/failure run is a missing
# binding (the one-sided rule the family carries: the caller that
# binds no action is unmeasured, never wrong, so this guard only
# rejects the shape that cannot be true - a skipped run claiming a
# filing action it never could have performed).
if [ "$JOB_STATUS" = "skipped" ]; then
  case "$alert_issue_action" in
    unknown|none) ;;
    *)
      echo "alert_issue_summary.sh: a skipped JOB_STATUS cannot carry a filing ALERT_ISSUE_ACTION (got '${alert_issue_action}'); a skipped run never reached its filing arm" >&2
      exit 1
      ;;
  esac
fi

# watched_count: how many workflows the dispatch layer watches, derived
# at run time from scheduled-workflow-failure-issue.yml's own
# on.workflow_run.workflows: watch list so a watch-list edit flows into
# the record with no paired script edit (the #810 lesson: a pasted
# constant reports a stale count forever). An unreadable workflow file
# (a rename, a missing file) maps to 0 with the status leg carrying
# the outcome, never a clean-looking 0-and-pass pair standing in for a
# missing read - the honest-unreadable fallback scan_summary.sh's
# language_count established.
watched_count=0
if [ -f "$WORKFLOWS_DIR/scheduled-workflow-failure-issue.yml" ]; then
  # The watch list lives under the workflow_run: trigger: the
  # `workflows:` key inside that block, its entries the quoted
  # `- "Name"` lines before the next key at the same or lower indent
  # (`types:`). The awk walk below counts those entry lines and stops
  # at the first non-entry, non-comment, non-blank line after them, so
  # a second `workflows:` key elsewhere in the file (none today; a
  # future `workflow_call` block could carry one) is not
  # double-counted: only the first watch list - the one that follows
  # the `on:`-level `workflow_run:` - is read.
  watched_count="$(awk '
    /^  workflow_run:/ { in_run = 1; next }
    in_run && /^  [a-zA-Z]/ && $0 !~ /^  workflow_run:/ { in_run = 0 }
    in_run && /^[[:space:]]*workflows:/ { in_list = 1; next }
    in_list && /^[[:space:]]*#/ { next }
    in_list && /^[[:space:]]*$/ { next }
    in_list && /-[[:space:]]*"/ { count++ ; next }
    in_list { in_list = 0 }
    END { print count + 0 }
  ' "$WORKFLOWS_DIR/scheduled-workflow-failure-issue.yml")"
fi

emit_ci_summary ALERT_ISSUE_SUMMARY \
  status:str="$JOB_STATUS" job:str="$JOB_NAME" \
  action:str="$alert_issue_action" watched_count="$watched_count"

# A skipped run is the job's correct state for a green source run (the
# gate working as designed) and a cancelled run is a superseded
# dispatch, neither a summary failure - the #1114 family's exit
# vocabulary (needs.<job>.result can carry either). Only a failure
# reds the step. Any other value (unknown included) also fails: an
# unmeasured status must never read as a clean one.
case "$JOB_STATUS" in
  success|skipped|cancelled) exit 0 ;;
  *) exit 1 ;;
esac
