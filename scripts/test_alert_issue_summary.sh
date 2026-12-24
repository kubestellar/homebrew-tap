#!/usr/bin/env bash
# test_alert_issue_summary.sh — regression tests for
# scripts/alert_issue_summary.sh (issue #1113's script half).
#
# Guards against the summary line silently losing its stdout-only,
# always-emitted contract: every JOB_STATUS the job's own `if:` gate
# and step outcomes can produce (skipped/success/failure) must still
# yield exactly one ALERT_ISSUE_SUMMARY: JSON line with the correct
# status, job and action legs; the action vocabulary's absent word is
# the literal `unknown` - never `none` - so a gated-out job (the
# checked-nothing class) and a measured did-nothing stay
# distinguishable; a skipped status cannot carry a filing action; the
# watched_count leg must be derived from the workflow's own watch list
# (never a pasted constant - the #810 lesson); and the script's exit
# status must key on JOB_STATUS so a future edit cannot reintroduce a
# "no structured record on failure" or a "skipped reds the job" gap.
#
# Usage: scripts/test_alert_issue_summary.sh
# Exit status: 0 if all assertions pass, 1 otherwise.

set -uo pipefail

# shellcheck source=scripts/test_lib.sh
source "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/test_lib.sh"

REPO_ROOT="$(repo_root)"
SCRIPT="$REPO_ROOT/scripts/alert_issue_summary.sh"

make_work_dir
mkdir -p "$work_dir/workflows"

# A fixture carrying the same watch-list shape as the real workflow,
# so the derivation cases below read a list the script must count from
# the file (never a pasted 9).
write_watch_fixture() {
  local count="$1"
  {
    printf 'name: Open Issue on Scheduled Workflow Failure\n'
    printf 'on:\n'
    printf '  workflow_run:\n'
    printf '    workflows:\n'
    local i=0
    while [ "$i" -lt "$count" ]; do
      printf '      - "Watched %s"\n' "$i"
      i=$((i + 1))
    done
    printf '    types:\n'
    printf '      - completed\n'
    printf 'permissions: read-all\n'
    printf 'jobs:\n'
    printf '  open-issue:\n'
    printf '    steps:\n'
    printf '      - run: echo hi\n'
  } > "$work_dir/workflows/scheduled-workflow-failure-issue.yml"
}

assert_case() {
  local name="$1" job_status="$2" action="$3" expected_action="$4" expected_exit="$5"
  local output exit_code
  if [ "$action" = "-" ]; then
    output=$(WORKFLOWS_DIR="$work_dir/workflows" JOB_NAME="alert-issue" JOB_STATUS="$job_status" "$SCRIPT" 2>&1)
  else
    output=$(WORKFLOWS_DIR="$work_dir/workflows" JOB_NAME="alert-issue" JOB_STATUS="$job_status" ALERT_ISSUE_ACTION="$action" "$SCRIPT" 2>&1)
  fi
  exit_code=$?

  assert_grep "$name" "$output" '^ALERT_ISSUE_SUMMARY: {' "missing ALERT_ISSUE_SUMMARY: line. Got: $output" || return
  assert_grep "$name" "$output" "\"status\":\"$job_status\"" "expected status=$job_status. Got: $output" || return
  assert_grep "$name" "$output" "\"job\":\"alert-issue\"" "expected job=alert-issue. Got: $output" || return
  assert_grep "$name" "$output" "\"action\":\"$expected_action\"" "expected action=$expected_action. Got: $output" || return
  assert_exit_code "$name" "$expected_exit" "$exit_code" "expected exit=$expected_exit, got exit=$exit_code" || return
  echo "OK ($name)"
}

write_watch_fixture 2

# The three statuses the job's gate and steps can produce. skipped is
# the by-design green state for a correctly-rejected source run: the
# record exists to name it (action unknown), and it must NOT red the
# step - a skipped run is the canary's liveness query answering yes,
# not an error.
assert_case "skipped-default-unknown" "skipped" "-" "unknown" 0
# cancelled: needs.<job>.result can carry it (#1124's sibling-job
# binding); a superseded dispatch is not a summary failure - the
# #1114 exit vocabulary this suite's family adopted.
assert_case "cancelled-default-unknown" "cancelled" "-" "unknown" 0
assert_case "success-action-comment" "success" "comment" "comment" 0
assert_case "success-action-issue" "success" "issue" "issue" 0
assert_case "success-action-none" "success" "none" "none" 0
assert_case "failure-default-unknown" "failure" "-" "unknown" 1
assert_case "failure-action-comment" "failure" "comment" "comment" 1

# The absent-measurement polarity, stated from the unset side: no
# ALERT_ISSUE_ACTION at all must map to the literal `unknown`, never
# `none`, on every status (a gated-out job is not a measured
# did-nothing).
assert_case "skipped-no-env-unknown" "skipped" "-" "unknown" 0

# The off-vocabulary refusal: a typo'd action must refuse loudly with
# exit 1 and NO record line (a typo cannot emit a record that reads
# as a measured action). The grep pins the FULL member list (issue
# #1202): keying on the prefix alone left a widened or narrowed
# vocabulary invisible to this suite.
output=$(WORKFLOWS_DIR="$work_dir/workflows" JOB_NAME="alert-issue" JOB_STATUS="success" ALERT_ISSUE_ACTION="coment" "$SCRIPT" 2>&1)
exit_code=$?
if [ "$exit_code" -eq 1 ] && ! printf '%s' "$output" | grep -q '^ALERT_ISSUE_SUMMARY: {' && printf '%s' "$output" | grep -q "ALERT_ISSUE_ACTION must be one of comment|issue|none|unknown"; then
  echo "OK (action-vocabulary-refusal)"
else
  echo "FAIL (action-vocabulary-refusal): expected exit=1, no record line, full-member vocabulary diagnostic. Got: $output (exit=$exit_code)"
  fail_count=$((fail_count + 1))
fi

# The JOB_NAME guard: a typo'd job name must refuse rather than emit a
# record that reads as some other job's.
output=$(WORKFLOWS_DIR="$work_dir/workflows" JOB_NAME="alert-issues" JOB_STATUS="skipped" "$SCRIPT" 2>&1)
exit_code=$?
if [ "$exit_code" -eq 1 ] && printf '%s' "$output" | grep -q "JOB_NAME must be 'alert-issue'"; then
  echo "OK (job-name-refusal)"
else
  echo "FAIL (job-name-refusal): expected exit=1 with JOB_NAME diagnostic. Got: $output (exit=$exit_code)"
  fail_count=$((fail_count + 1))
fi

# The status/action coherence guard: a skipped run never reached its
# filing arm, so a filing action on a skipped status is a crossed
# binding - refused with no record line.
output=$(WORKFLOWS_DIR="$work_dir/workflows" JOB_NAME="alert-issue" JOB_STATUS="skipped" ALERT_ISSUE_ACTION="issue" "$SCRIPT" 2>&1)
exit_code=$?
if [ "$exit_code" -eq 1 ] && ! printf '%s' "$output" | grep -q '^ALERT_ISSUE_SUMMARY: {' && printf '%s' "$output" | grep -q "skipped JOB_STATUS cannot carry a filing"; then
  echo "OK (skipped-coherence-refusal)"
else
  echo "FAIL (skipped-coherence-refusal): expected exit=1, no record line, coherence diagnostic. Got: $output (exit=$exit_code)"
  fail_count=$((fail_count + 1))
fi

# The unknown status must fail (an unmeasured status never reads as a
# clean one) while still emitting the record first.
assert_case "unknown-status-fails" "unknown" "-" "unknown" 1

# The derivation guard: a watch-list edit must flow into watched_count
# with no script edit - the #810 lesson. A pasted constant would keep
# reporting the stale count here.
write_watch_fixture 5
output=$(WORKFLOWS_DIR="$work_dir/workflows" JOB_NAME="alert-issue" JOB_STATUS="skipped" "$SCRIPT" 2>&1)
exit_code=$?
if printf '%s' "$output" | grep -q '"watched_count":5' && [ "$exit_code" -eq 0 ]; then
  echo "OK (watch-list-derivation)"
else
  echo "FAIL (watch-list-derivation): expected watched_count=5, exit=0. Got: $output (exit=$exit_code)"
  fail_count=$((fail_count + 1))
fi

# A second `workflows:` key outside the workflow_run block (a future
# workflow_call block could carry one) must not be double-counted:
# only the trigger's watch list is the dispatch layer's.
{
  printf 'name: X\n'
  printf 'on:\n'
  printf '  workflow_run:\n'
  printf '    workflows:\n'
  printf '      - "A"\n'
  printf '      - "B"\n'
  printf '      - "C"\n'
  printf '    types:\n'
  printf '      - completed\n'
  printf '  workflow_call:\n'
  printf '    workflows:\n'
  printf '      - "D"\n'
  printf 'jobs:\n'
  printf '  open-issue:\n'
  printf '    steps:\n'
  printf '      - run: echo hi\n'
} > "$work_dir/workflows/scheduled-workflow-failure-issue.yml"
output=$(WORKFLOWS_DIR="$work_dir/workflows" JOB_NAME="alert-issue" JOB_STATUS="skipped" "$SCRIPT" 2>&1)
exit_code=$?
if printf '%s' "$output" | grep -q '"watched_count":3' && [ "$exit_code" -eq 0 ]; then
  echo "OK (second-workflows-key-not-counted)"
else
  echo "FAIL (second-workflows-key-not-counted): expected watched_count=3, exit=0. Got: $output (exit=$exit_code)"
  fail_count=$((fail_count + 1))
fi

# An unreadable workflow file maps to the honest 0 (the
# honest-unreadable fallback), never a refusal and never a stale
# count.
rm "$work_dir/workflows/scheduled-workflow-failure-issue.yml"
output=$(WORKFLOWS_DIR="$work_dir/workflows" JOB_NAME="alert-issue" JOB_STATUS="skipped" "$SCRIPT" 2>&1)
exit_code=$?
if printf '%s' "$output" | grep -q '"watched_count":0' && [ "$exit_code" -eq 0 ]; then
  echo "OK (unreadable-watch-list-zero)"
else
  echo "FAIL (unreadable-watch-list-zero): expected watched_count=0, exit=0. Got: $output (exit=$exit_code)"
  fail_count=$((fail_count + 1))
fi

finish "alert_issue_summary"
