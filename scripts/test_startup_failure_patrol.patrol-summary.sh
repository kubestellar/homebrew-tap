#!/usr/bin/env bash
# test_startup_failure_patrol.patrol-summary.sh - the patrol-summary family's slice
# of the startup-failure-patrol regression suite (issue #1213 split
# from the former single-file scripts/test_startup_failure_patrol.sh,
# check-for-check identical; the mcp #1806 shape). The patrol's own outcome record and its no-leak contract over the stdout-only modes.
#
# Usage: scripts/test_startup_failure_patrol.patrol-summary.sh
# Exit status: 0 if all assertions pass, 1 otherwise.

# shellcheck source=scripts/startup_failure_patrol-helpers.sh
source "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/startup_failure_patrol-helpers.sh"

# --- patrol-summary: clean window record ---
# The patrol's own outcome record (the every-sibling-emits-one
# convention of fuzz_summary.sh / brew_ci_summary.sh /
# unittest_summary.sh / jscpd-ratchet.mjs). A green patrol run with no
# record is the exact blind spot this mode closes: nothing else in the
# job log states the window was queried and found clean.
output=$(REPOSITORY="kubestellar/homebrew-tap" \
  PATROL_STATUS="pass" RUN_COUNT="0" PATROL_ACTION="none" \
  "$SCRIPT" patrol-summary 2>&1)
code=$?
assert_exit_code "patrol-summary clean exit" 0 "$code"
assert_contains "patrol-summary clean line" "$output" \
  'PATROL_SUMMARY: {"status":"pass","run_count":"0","lookback_hours":26,"action":"none"}'
line_count=$(printf '%s\n' "$output" | grep -c .)
if [ "$line_count" != "1" ]; then
  echo "FAIL: patrol-summary clean single line (got $line_count lines)"
  fail_count=$((fail_count + 1))
fi

# --- patrol-summary: burst record keeps the detected count and action ---
output=$(REPOSITORY="kubestellar/homebrew-tap" \
  PATROL_STATUS="burst" RUN_COUNT="3" PATROL_ACTION="comment" \
  LOOKBACK_HOURS="26" "$SCRIPT" patrol-summary 2>&1)
code=$?
assert_exit_code "patrol-summary burst exit" 0 "$code"
assert_contains "patrol-summary burst line" "$output" \
  'PATROL_SUMMARY: {"status":"burst","run_count":"3","lookback_hours":26,"action":"comment"}'

# --- patrol-summary: lookback window override is carried through ---
output=$(REPOSITORY="kubestellar/homebrew-tap" \
  PATROL_STATUS="pass" RUN_COUNT="0" LOOKBACK_HOURS="52" \
  "$SCRIPT" patrol-summary 2>&1)
code=$?
assert_exit_code "patrol-summary lookback exit" 0 "$code"
assert_contains "patrol-summary lookback carried" "$output" \
  '"lookback_hours":52'

# --- patrol-summary: query error is exit 1, run_count never a clean zero ---
# A failed Actions-API query must not read as a clean window: the
# record still appears (grep-able) but carries run_count "unknown" and
# the step exits 1 so the job conclusion surfaces the failure.
output=$(REPOSITORY="kubestellar/homebrew-tap" \
  PATROL_STATUS="query_error" RUN_COUNT="unknown" \
  PATROL_ACTION="skipped" "$SCRIPT" patrol-summary 2>&1)
code=$?
assert_exit_code "patrol-summary query-error exit" 1 "$code"
assert_contains "patrol-summary query-error line" "$output" \
  'PATROL_SUMMARY: {"status":"query_error","run_count":"unknown","lookback_hours":26,"action":"skipped"}'

# --- patrol-summary: an unexpected status value is exit 1 ---
output=$(REPOSITORY="kubestellar/homebrew-tap" \
  PATROL_STATUS="bogus" RUN_COUNT="1" "$SCRIPT" patrol-summary 2>&1)
code=$?
assert_exit_code "patrol-summary bogus-status exit" 1 "$code"
assert_contains "patrol-summary bogus-status line" "$output" \
  'PATROL_SUMMARY: {"status":"bogus"'

# --- patrol-summary: the run-wide action leg's guards (issue #1031,
# the same caller-bug class the canary's STUCK_ACTION / CANARY_ACTION
# guards refuse; the kb sibling's #4238 vocabulary is the reference) ---
# 18a: the vocabulary refusal, no record emitted. A typo'd binding
# must fail the step instead of emitting a record that reads as a run
# that happened.
output=$(REPOSITORY="kubestellar/homebrew-tap" \
  PATROL_STATUS="pass" RUN_COUNT="0" PATROL_ACTION="coment" \
  "$SCRIPT" patrol-summary 2>&1)
code=$?
assert_exit_code "patrol-summary action-bogus exit" 1 "$code"
assert_contains "patrol-summary action-bogus message" "$output" \
  "PATROL_ACTION must be one of none|issue|comment|clean_window|skipped|unknown (got 'coment')"
assert_not_contains "patrol-summary action-bogus no record" "$output" \
  'PATROL_SUMMARY: {'

# 18b: status/action coherence, the broken-hand-off class. The burst
# steps are gated on run_count != '0' and the clean-window resolution
# step on run_count == '0', both behind the list step's success, so a
# pass window never reaches a filing arm and a burst window always
# does. A pass status with a filing action is a wiring bug.
output=$(REPOSITORY="kubestellar/homebrew-tap" \
  PATROL_STATUS="pass" RUN_COUNT="0" PATROL_ACTION="issue" \
  "$SCRIPT" patrol-summary 2>&1)
code=$?
assert_exit_code "patrol-summary pass-issue exit" 1 "$code"
assert_contains "patrol-summary pass-issue message" "$output" \
  "a pass PATROL_STATUS requires PATROL_ACTION none or clean_window (got 'issue')"
assert_not_contains "patrol-summary pass-issue no record" "$output" \
  'PATROL_SUMMARY: {'

# A burst status with a did-nothing action is the invisible-filing
# shape this leg exists to prevent: a run that opened a tracker
# reading as an idle run in the one grep-able line. Refused.
output=$(REPOSITORY="kubestellar/homebrew-tap" \
  PATROL_STATUS="burst" RUN_COUNT="3" PATROL_ACTION="none" \
  "$SCRIPT" patrol-summary 2>&1)
code=$?
assert_exit_code "patrol-summary burst-none exit" 1 "$code"
assert_contains "patrol-summary burst-none message" "$output" \
  "a burst PATROL_STATUS requires a filing PATROL_ACTION, not none (got 'none')"
assert_not_contains "patrol-summary burst-none no record" "$output" \
  'PATROL_SUMMARY: {'

# burst/clean_window is the other crossed binding (the clean-window
# resolution step only runs on a clean window).
output=$(REPOSITORY="kubestellar/homebrew-tap" \
  PATROL_STATUS="burst" RUN_COUNT="3" PATROL_ACTION="clean_window" \
  "$SCRIPT" patrol-summary 2>&1)
code=$?
assert_exit_code "patrol-summary burst-clean-window exit" 1 "$code"
assert_contains "patrol-summary burst-clean-window message" "$output" \
  "a burst PATROL_STATUS requires a filing PATROL_ACTION, not none (got 'clean_window')"

# A dead query never reached a filing branch: only unknown (the
# absent binding) or skipped (the word the workflow's expression
# writes on that arm) describe it.
output=$(REPOSITORY="kubestellar/homebrew-tap" \
  PATROL_STATUS="query_error" RUN_COUNT="unknown" PATROL_ACTION="comment" \
  "$SCRIPT" patrol-summary 2>&1)
code=$?
assert_exit_code "patrol-summary query-error-comment exit" 1 "$code"
assert_contains "patrol-summary query-error-comment message" "$output" \
  "a query_error PATROL_STATUS requires PATROL_ACTION unknown or skipped (got 'comment')"

# 18c: every pair the workflow's expression can actually produce
# still emits (the guards accept the wired vocabulary exactly): none
# and clean_window on a pass, issue and comment on a burst, skipped on
# a query_error, and the absent-binding unknown on any status.
output=$(REPOSITORY="kubestellar/homebrew-tap" \
  PATROL_STATUS="pass" RUN_COUNT="0" PATROL_ACTION="clean_window" \
  "$SCRIPT" patrol-summary 2>&1)
code=$?
assert_exit_code "patrol-summary pass-clean-window exit" 0 "$code"
assert_contains "patrol-summary pass-clean-window line" "$output" \
  'PATROL_SUMMARY: {"status":"pass","run_count":"0","lookback_hours":26,"action":"clean_window"}'

# An unknown action keeps every status (the unbound-measurement case,
# the one-sided rule: a caller that binds no PATROL_ACTION is
# unmeasured, not wrong).
output=$(REPOSITORY="kubestellar/homebrew-tap" \
  PATROL_STATUS="burst" RUN_COUNT="3" "$SCRIPT" patrol-summary 2>&1)
code=$?
assert_exit_code "patrol-summary burst-unknown exit" 0 "$code"
assert_contains "patrol-summary burst-unknown line" "$output" \
  'PATROL_SUMMARY: {"status":"burst","run_count":"3","lookback_hours":26,"action":"unknown"}'

# The query_error+skipped pair the workflow's dead-query arm writes:
# the record still emits (grep-able) and the pre-existing query_error
# exit rule - not a guard - carries the failure to the job conclusion.
output=$(REPOSITORY="kubestellar/homebrew-tap" \
  PATROL_STATUS="query_error" RUN_COUNT="unknown" PATROL_ACTION="skipped" \
  "$SCRIPT" patrol-summary 2>&1)
code=$?
assert_exit_code "patrol-summary query-error-skipped exit" 1 "$code"
assert_contains "patrol-summary query-error-skipped line" "$output" \
  'PATROL_SUMMARY: {"status":"query_error","run_count":"unknown","lookback_hours":26,"action":"skipped"}'

# --- patrol-summary: missing required env vars ---
output=$(REPOSITORY="kubestellar/homebrew-tap" RUN_COUNT="0" \
  "$SCRIPT" patrol-summary 2>&1)
code=$?
assert_exit_code "patrol-summary missing status exit" 1 "$code"
assert_contains "patrol-summary missing status message" "$output" \
  'missing required env var PATROL_STATUS'

output=$(REPOSITORY="kubestellar/homebrew-tap" PATROL_STATUS="pass" \
  "$SCRIPT" patrol-summary 2>&1)
code=$?
assert_exit_code "patrol-summary missing count exit" 1 "$code"
assert_contains "patrol-summary missing count message" "$output" \
  'missing required env var RUN_COUNT'

# --- patrol-summary: $GITHUB_STEP_SUMMARY table appended when set ---
summary_file="$work_dir/step-summary.md"
: > "$summary_file"
output=$(REPOSITORY="kubestellar/homebrew-tap" \
  PATROL_STATUS="pass" RUN_COUNT="0" PATROL_ACTION="none" \
  GITHUB_STEP_SUMMARY="$summary_file" \
  "$SCRIPT" patrol-summary 2>&1)
code=$?
assert_exit_code "patrol-summary step-table exit" 0 "$code"
step_table="$(cat "$summary_file")"
assert_contains "patrol-summary step-table heading" "$step_table" \
  '### Patrol summary'
assert_contains "patrol-summary step-table status cell" "$step_table" \
  '| ✅ pass | 0 | 26 | none |'

# --- patrol-summary: list-runs/patrol-body stay stdout-only unchanged ---
# The summary mode must not leak into the other modes' stdout: the
# workflow captures list-runs output in a command substitution and
# greps it for the run count, so an extra line there would corrupt
# run_count and the TSV fed to patrol-body.
stub_clean="$work_dir/stub_clean"
make_stub_gh "$stub_clean" "" 0
output=$(GH="$stub_clean/gh" REPOSITORY="kubestellar/homebrew-tap" \
  "$SCRIPT" list-runs 2>&1)
code=$?
assert_exit_code "list-runs no-summary-leak exit" 0 "$code"
assert_not_contains "list-runs no-summary-leak" "$output" "PATROL_SUMMARY"

output=$(printf '' | REPOSITORY="kubestellar/homebrew-tap" \
  "$SCRIPT" patrol-body 2>&1)
code=$?
assert_exit_code "patrol-body no-summary-leak exit" 0 "$code"
assert_not_contains "patrol-body no-summary-leak" "$output" "PATROL_SUMMARY"

finish "patrol-summary"
