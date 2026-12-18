#!/usr/bin/env bash
# test_fuzz_summary.sh — regression tests for scripts/fuzz_summary.sh.
#
# Guards against the summary line silently losing its stdout-only,
# always-emitted contract: success and failure job statuses must each still
# produce exactly one FUZZ_SUMMARY: JSON line with the correct formula
# count, and the script's own exit status must reflect JOB_STATUS so a
# future edit can't reintroduce a "no structured record on failure" gap.
#
# Usage: scripts/test_fuzz_summary.sh
# Exit status: 0 if all assertions pass, 1 otherwise.

set -uo pipefail

# shellcheck source=scripts/test_lib.sh
source "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/test_lib.sh"

REPO_ROOT="$(repo_root)"
SCRIPT="$REPO_ROOT/scripts/fuzz_summary.sh"

make_work_dir
make_fake_formulae "$work_dir/Formula" foo bar

assert_case() {
  local name="$1" job_status="$2" expected_exit="$3"
  local output exit_code

  output=$(FORMULA_DIR="$work_dir/Formula" JOB_STATUS="$job_status" "$SCRIPT" 2>&1)
  exit_code=$?

  assert_grep "$name" "$output" '^FUZZ_SUMMARY: {' "missing FUZZ_SUMMARY: line. Got: $output" || return
  assert_grep "$name" "$output" "\"status\":\"$job_status\"" "expected status=$job_status. Got: $output" || return
  assert_grep "$name" "$output" '"formula_count":2' "expected formula_count=2. Got: $output" || return
  assert_exit_code "$name" "$expected_exit" "$exit_code" "expected exit=$expected_exit, got exit=$exit_code" || return
  echo "OK ($name)"
}

assert_case "success" "success" 0
assert_case "failure" "failure" 1

# The by-design non-failure statuses (#1114): a cancelled run is the
# concurrency gate superseding the head, a skipped run the Formula
# path filter excluding the job. The record still emits (status
# verbatim) and the exit is 0 so the if:always() summary step stays
# green - the status leg is the observable, not the step conclusion.
assert_case "cancelled" "cancelled" 0
assert_case "skipped" "skipped" 0

# FORMULA_DIR pointing at a nonexistent path must not error under
# `set -uo pipefail`; formula_count should fall back to 0.
output=$(FORMULA_DIR="$work_dir/does-not-exist" JOB_STATUS="success" "$SCRIPT" 2>&1)
exit_code=$?
if printf '%s' "$output" | grep -q '"formula_count":0' && [ "$exit_code" -eq 0 ]; then
  echo "OK (missing-formula-dir)"
else
  echo "FAIL (missing-formula-dir): expected formula_count=0, exit=0. Got: $output (exit=$exit_code)"
  fail_count=$((fail_count + 1))
fi

# The summary line must still appear, with its own distinct "unknown"
# fallback, when JOB_STATUS is unset (never silently omitted).
output=$(FORMULA_DIR="$work_dir/Formula" "$SCRIPT" 2>&1)
exit_code=$?
if printf '%s' "$output" | grep -q '"status":"unknown"' && [ "$exit_code" -eq 1 ]; then
  echo "OK (defaults-when-unset)"
else
  echo "FAIL (defaults-when-unset): expected status=unknown, exit=1. Got: $output (exit=$exit_code)"
  fail_count=$((fail_count + 1))
fi

finish "fuzz_summary.sh"
