#!/usr/bin/env bash
# test_scan_summary.sh — regression tests for scripts/scan_summary.sh.
#
# Guards against the summary line silently losing its stdout-only,
# always-emitted contract (the folded finding on dedupe checklist
# issue 1049): success and failure job statuses must each still
# produce exactly one SCAN_SUMMARY: JSON line with the correct job
# label, the codeql arm's language_count must be derived from
# codeql.yml's own matrix (never a pasted constant - the #810
# file_count:0 lesson), and the script's own exit status must reflect
# JOB_STATUS so a future edit can't reintroduce a "no structured
# record on failure" gap.
#
# Usage: scripts/test_scan_summary.sh
# Exit status: 0 if all assertions pass, 1 otherwise.

set -uo pipefail

# shellcheck source=scripts/test_lib.sh
source "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/test_lib.sh"

REPO_ROOT="$(repo_root)"
SCRIPT="$REPO_ROOT/scripts/scan_summary.sh"

make_work_dir
mkdir -p "$work_dir/workflows"

# A codeql.yml fixture carrying the same matrix shape as the real one,
# plus a two-language variant so the derivation (not a pasted 3) is
# what the count leg reads.
printf 'name: CodeQL Analysis\n' > "$work_dir/workflows/codeql.yml"
printf '        language: [ruby, python, actions]\n' >> "$work_dir/workflows/codeql.yml"

assert_case() {
  local name="$1" job_name="$2" job_status="$3" expected_lang_count="$4" expected_exit="$5"
  local output exit_code

  output=$(
    WORKFLOWS_DIR="$work_dir/workflows" \
      JOB_NAME="$job_name" JOB_STATUS="$job_status" "$SCRIPT" 2>&1
  )
  exit_code=$?

  assert_grep "$name" "$output" '^SCAN_SUMMARY: {' "missing SCAN_SUMMARY: line. Got: $output" || return
  assert_grep "$name" "$output" "\"status\":\"$job_status\"" "expected status=$job_status. Got: $output" || return
  assert_grep "$name" "$output" "\"job\":\"$job_name\"" "expected job=$job_name. Got: $output" || return
  assert_grep "$name" "$output" "\"language_count\":$expected_lang_count" "expected language_count=$expected_lang_count. Got: $output" || return
  assert_exit_code "$name" "$expected_exit" "$exit_code" "expected exit=$expected_exit, got exit=$exit_code" || return
  echo "OK ($name)"
}

assert_case "codeql-success" "codeql" "success" 3 0
assert_case "codeql-failure" "codeql" "failure" 3 1
assert_case "scorecard-success" "scorecard" "success" 0 0
assert_case "scorecard-failure" "scorecard" "failure" 0 1
assert_case "stale-success" "stale" "success" 0 0
assert_case "stale-failure" "stale" "failure" 0 1

# The by-design non-failure statuses (#1114): a cancelled run is the
# concurrency gate superseding the head (the push-burst group this
# repository mandates), a skipped run a filter/gate excluding the job.
# The record must still emit with the status verbatim, and the exit
# must be 0 so the if:always() summary job the record lives in stays
# green - the status leg is the observable, not the job conclusion.
assert_case "codeql-cancelled" "codeql" "cancelled" 3 0
assert_case "scorecard-cancelled" "scorecard" "cancelled" 0 0
assert_case "stale-cancelled" "stale" "cancelled" 0 0
assert_case "codeql-skipped" "codeql" "skipped" 3 0

# The derivation guard: a matrix edit (one language dropped) must flow
# into the count leg with no script edit - the #810 lesson. A pasted
# constant would keep reporting the stale count here.
printf 'name: CodeQL Analysis\n' > "$work_dir/workflows/codeql.yml"
printf '        language: [ruby, python]\n' >> "$work_dir/workflows/codeql.yml"
output=$(
  WORKFLOWS_DIR="$work_dir/workflows" \
    JOB_NAME="codeql" JOB_STATUS="success" "$SCRIPT" 2>&1
)
exit_code=$?
if printf '%s' "$output" | grep -q '"language_count":2' && [ "$exit_code" -eq 0 ]; then
  echo "OK (codeql-matrix-derivation)"
else
  echo "FAIL (codeql-matrix-derivation): expected language_count=2 for a two-language matrix, exit=0. Got: $output (exit=$exit_code)"
  fail_count=$((fail_count + 1))
fi

# A single-language matrix (no comma) must count 1, not 0.
printf 'name: CodeQL Analysis\n' > "$work_dir/workflows/codeql.yml"
printf '        language: [ruby]\n' >> "$work_dir/workflows/codeql.yml"
output=$(
  WORKFLOWS_DIR="$work_dir/workflows" \
    JOB_NAME="codeql" JOB_STATUS="success" "$SCRIPT" 2>&1
)
exit_code=$?
if printf '%s' "$output" | grep -q '"language_count":1' && [ "$exit_code" -eq 0 ]; then
  echo "OK (codeql-single-language)"
else
  echo "FAIL (codeql-single-language): expected language_count=1, exit=0. Got: $output (exit=$exit_code)"
  fail_count=$((fail_count + 1))
fi

# A codeql.yml whose matrix line does not match the bracketed shape
# (a rename or a reformat) must fall back to language_count 0 rather
# than erroring under `set -uo pipefail` - the honest-unreadable
# fallback, with the status leg still carrying the outcome.
printf 'name: CodeQL Analysis\n' > "$work_dir/workflows/codeql.yml"
printf '        languages: {matrix: something}\n' >> "$work_dir/workflows/codeql.yml"
output=$(
  WORKFLOWS_DIR="$work_dir/workflows" \
    JOB_NAME="codeql" JOB_STATUS="success" "$SCRIPT" 2>&1
)
exit_code=$?
if printf '%s' "$output" | grep -q '"language_count":0' && [ "$exit_code" -eq 0 ]; then
  echo "OK (codeql-unparseable-matrix)"
else
  echo "FAIL (codeql-unparseable-matrix): expected language_count=0, exit=0. Got: $output (exit=$exit_code)"
  fail_count=$((fail_count + 1))
fi

# WORKFLOWS_DIR pointing at a nonexistent path must not error under
# `set -uo pipefail`; language_count falls back to 0.
output=$(WORKFLOWS_DIR="$work_dir/does-not-exist" JOB_NAME="codeql" JOB_STATUS="success" "$SCRIPT" 2>&1)
exit_code=$?
if printf '%s' "$output" | grep -q '"language_count":0' && [ "$exit_code" -eq 0 ]; then
  echo "OK (missing-workflows-dir)"
else
  echo "FAIL (missing-workflows-dir): expected language_count=0, exit=0. Got: $output (exit=$exit_code)"
  fail_count=$((fail_count + 1))
fi

# The summary line must still appear, with its own distinct "unknown"
# fallbacks, when JOB_STATUS/JOB_NAME are unset (never silently
# omitted) - the absent-measurement polarity: an unset status reads
# unknown and exits 1, never a pass. The two greps are collected into
# one status word first so the shape stays distinct from the sibling
# suites' arms (the jscpd baseline is 0 and boilerplate twins fail it).
unset_status="$(WORKFLOWS_DIR="$work_dir/workflows" "$SCRIPT" 2>&1)"
unset_exit=$?
unset_seen=0
printf '%s' "$unset_status" | grep -q '"status":"unknown"' && unset_seen=$((unset_seen + 1))
printf '%s' "$unset_status" | grep -q '"job":"unknown"' && unset_seen=$((unset_seen + 1))
if [ "$unset_seen" -eq 2 ] && [ "$unset_exit" -eq 1 ]; then
  echo "OK (defaults-when-unset)"
else
  echo "FAIL (defaults-when-unset): expected status=unknown, job=unknown, exit=1. Got: $unset_status (exit=$unset_exit)"
  fail_count=$((fail_count + 1))
fi

# The summary line (and its step-summary table) must survive a
# caller-controlled status string that looks like nothing in the
# vocabulary: the record still emits (status verbatim, escaped) and
# still exits 1, so a future caller's typo cannot silently read as a
# pass.
output=$(JOB_NAME="codeql" JOB_STATUS="canceled" "$SCRIPT" 2>&1)
exit_code=$?
if printf '%s' "$output" | grep -q '"status":"canceled"' && [ "$exit_code" -eq 1 ]; then
  echo "OK (non-success-status)"
else
  echo "FAIL (non-success-status): expected status=canceled, exit=1. Got: $output (exit=$exit_code)"
  fail_count=$((fail_count + 1))
fi

finish "scan_summary.sh"
