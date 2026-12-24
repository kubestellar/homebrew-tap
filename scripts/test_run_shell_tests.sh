#!/usr/bin/env bash
# test_run_shell_tests.sh — regression guard for scripts/run_shell_tests.sh.
#
# Locks the five contracts the runner must honor for the CI wire-up
# (validate-formulae.yml invokes it as a single line) to be safe:
#
#   1. exit 0 when every discovered test passes
#   2. exit 1 when any single test fails, and replay that test's output
#   3. exit 1 when nothing was discovered (empty scripts dir), so a
#      renamed/moved test directory is not silently a green build
#   4. skip the runner itself if a copy sits next to the pattern (i.e.
#      the runner won't recursively invoke itself)
#   5. every exit path also emits a grep-able RUN_SHELL_TESTS_SUMMARY:
#      JSON line (status/pass/fail/total) via scripts/lib_emit_summary.sh,
#      matching the *_SUMMARY: contract of every other CI-observability
#      helper in this repo (brew_ci_summary.sh, fuzz_summary.sh,
#      unittest_summary.sh) instead of only a free-text summary line.
#
# Style matches the sibling scripts/test_*.sh files.

set -uo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
RUNNER="$REPO_ROOT/scripts/run_shell_tests.sh"

fail_count=0
work_dir="$(mktemp -d)"
trap 'rm -rf "$work_dir"' EXIT

# ---------- case 1: all-pass discovery ----------
mkdir -p "$work_dir/all_pass"
cat > "$work_dir/all_pass/test_alpha.sh" <<'EOF'
#!/usr/bin/env bash
echo "alpha ok"
exit 0
EOF
cat > "$work_dir/all_pass/test_beta.sh" <<'EOF'
#!/usr/bin/env bash
echo "beta ok"
exit 0
EOF
chmod +x "$work_dir/all_pass"/*.sh

output=$("$RUNNER" "$work_dir/all_pass" 2>&1)
rc=$?
if [ "$rc" -ne 0 ]; then
  echo "FAIL (all-pass): expected exit 0, got $rc"
  echo "$output"
  fail_count=$((fail_count + 1))
elif ! printf '%s' "$output" | grep -q 'PASS test_alpha.sh'; then
  echo "FAIL (all-pass): missing PASS line for test_alpha.sh"
  fail_count=$((fail_count + 1))
elif ! printf '%s' "$output" | grep -q 'PASS test_beta.sh'; then
  echo "FAIL (all-pass): missing PASS line for test_beta.sh"
  fail_count=$((fail_count + 1))
elif ! printf '%s' "$output" | grep -q 'summary: 2 passed, 0 failed, 2 total'; then
  echo "FAIL (all-pass): wrong summary line: $output"
  fail_count=$((fail_count + 1))
elif ! printf '%s' "$output" | grep -qE '^RUN_SHELL_TESTS_SUMMARY: \{"status":"pass","pass":2,"fail":0,"total":2\}$'; then
  echo "FAIL (all-pass): missing/wrong RUN_SHELL_TESTS_SUMMARY: line. Got: $output"
  fail_count=$((fail_count + 1))
else
  echo "OK (all-pass)"
fi

# ---------- case 2: mixed-pass / fail (with output replay) ----------
mkdir -p "$work_dir/mixed"
cat > "$work_dir/mixed/test_ok.sh" <<'EOF'
#!/usr/bin/env bash
exit 0
EOF
cat > "$work_dir/mixed/test_broken.sh" <<'EOF'
#!/usr/bin/env bash
echo "assertion X tripped: expected 3, got 4"
exit 7
EOF
chmod +x "$work_dir/mixed"/*.sh

output=$("$RUNNER" "$work_dir/mixed" 2>&1)
rc=$?
if [ "$rc" -ne 1 ]; then
  echo "FAIL (mixed): expected exit 1 on failure, got $rc"
  echo "$output"
  fail_count=$((fail_count + 1))
elif ! printf '%s' "$output" | grep -q 'FAIL test_broken.sh (exit 7)'; then
  echo "FAIL (mixed): missing 'FAIL test_broken.sh (exit 7)'. Got: $output"
  fail_count=$((fail_count + 1))
elif ! printf '%s' "$output" | grep -q 'assertion X tripped: expected 3, got 4'; then
  echo "FAIL (mixed): failing test's stdout was not replayed. Got: $output"
  fail_count=$((fail_count + 1))
elif ! printf '%s' "$output" | grep -q 'summary: 1 passed, 1 failed, 2 total'; then
  echo "FAIL (mixed): wrong summary line: $output"
  fail_count=$((fail_count + 1))
elif ! printf '%s' "$output" | grep -qE '^RUN_SHELL_TESTS_SUMMARY: \{"status":"fail","pass":1,"fail":1,"total":2\}$'; then
  echo "FAIL (mixed): missing/wrong RUN_SHELL_TESTS_SUMMARY: line. Got: $output"
  fail_count=$((fail_count + 1))
else
  echo "OK (mixed)"
fi

# ---------- case 3: empty discovery ----------
mkdir -p "$work_dir/empty"
# No test_*.sh files in the dir.
output=$("$RUNNER" "$work_dir/empty" 2>&1)
rc=$?
if [ "$rc" -ne 1 ]; then
  echo "FAIL (empty): expected exit 1 for empty suite, got $rc"
  echo "$output"
  fail_count=$((fail_count + 1))
elif ! printf '%s' "$output" | grep -q 'no tests matched'; then
  echo "FAIL (empty): missing 'no tests matched' error. Got: $output"
  fail_count=$((fail_count + 1))
elif ! printf '%s' "$output" | grep -qE '^RUN_SHELL_TESTS_SUMMARY: \{"status":"error","pass":0,"fail":0,"total":0\}$'; then
  echo "FAIL (empty): missing/wrong RUN_SHELL_TESTS_SUMMARY: line. Got: $output"
  fail_count=$((fail_count + 1))
else
  echo "OK (empty)"
fi

# ---------- case 4: runner does not include itself in discovery ----------
# Put a copy of the runner into a test dir and confirm the runner
# skips it (rather than trying to execute it as a test). Otherwise a
# workflow that dumps run_shell_tests.sh into scripts/ would recurse.
mkdir -p "$work_dir/self"
cp "$RUNNER" "$work_dir/self/run_shell_tests.sh"
# The runner sources scripts/lib_emit_summary.sh relative to its own
# location (../scripts/lib_emit_summary.sh, i.e. a sibling of the
# directory containing the runner, matching this repo's real
# <repo_root>/scripts/ layout), so the copy needs that path present too.
mkdir -p "$work_dir/scripts"
cp "$REPO_ROOT/scripts/lib_emit_summary.sh" "$work_dir/scripts/lib_emit_summary.sh"
chmod +x "$work_dir/self/run_shell_tests.sh"
cat > "$work_dir/self/test_sentinel.sh" <<'EOF'
#!/usr/bin/env bash
exit 0
EOF
chmod +x "$work_dir/self/test_sentinel.sh"

# Invoke the copy so BASH_SOURCE[0]'s basename matches the runner name.
output=$(timeout 10s "$work_dir/self/run_shell_tests.sh" "$work_dir/self" 2>&1)
rc=$?
if [ "$rc" -eq 124 ]; then
  echo "FAIL (self-skip): runner appears to have recursed (timed out)"
  fail_count=$((fail_count + 1))
elif [ "$rc" -ne 0 ]; then
  echo "FAIL (self-skip): expected exit 0, got $rc"
  echo "$output"
  fail_count=$((fail_count + 1))
elif printf '%s' "$output" | grep -qE '(PASS|FAIL) run_shell_tests.sh'; then
  echo "FAIL (self-skip): runner tried to execute itself. Got: $output"
  fail_count=$((fail_count + 1))
elif ! printf '%s' "$output" | grep -q 'PASS test_sentinel.sh'; then
  echo "FAIL (self-skip): sentinel test was not run. Got: $output"
  fail_count=$((fail_count + 1))
elif ! printf '%s' "$output" | grep -q 'summary: 1 passed, 0 failed, 1 total'; then
  echo "FAIL (self-skip): expected 1/0/1 summary (runner excluded). Got: $output"
  fail_count=$((fail_count + 1))
elif ! printf '%s' "$output" | grep -qE '^RUN_SHELL_TESTS_SUMMARY: \{"status":"pass","pass":1,"fail":0,"total":1\}$'; then
  echo "FAIL (self-skip): missing/wrong RUN_SHELL_TESTS_SUMMARY: line. Got: $output"
  fail_count=$((fail_count + 1))
else
  echo "OK (self-skip)"
fi

# ---------- case 5: SHELL_TEST_QUIET suppresses PASS lines ----------
output=$(SHELL_TEST_QUIET=1 "$RUNNER" "$work_dir/all_pass" 2>&1)
rc=$?
if [ "$rc" -ne 0 ]; then
  echo "FAIL (quiet): expected exit 0, got $rc"
  echo "$output"
  fail_count=$((fail_count + 1))
elif printf '%s' "$output" | grep -q '^PASS '; then
  echo "FAIL (quiet): PASS line leaked through despite SHELL_TEST_QUIET=1. Got: $output"
  fail_count=$((fail_count + 1))
elif ! printf '%s' "$output" | grep -q 'summary: 2 passed, 0 failed, 2 total'; then
  echo "FAIL (quiet): summary line missing/wrong. Got: $output"
  fail_count=$((fail_count + 1))
elif ! printf '%s' "$output" | grep -qE '^RUN_SHELL_TESTS_SUMMARY: \{"status":"pass","pass":2,"fail":0,"total":2\}$'; then
  echo "FAIL (quiet): missing/wrong RUN_SHELL_TESTS_SUMMARY: line. Got: $output"
  fail_count=$((fail_count + 1))
else
  echo "OK (quiet)"
fi

# ---------- case 6: search dir does not exist ----------
# A nonexistent search dir must exit 1 with the explicit diagnostic and
# an error-status summary line, not an unset-variable crash under
# `set -u` or a silent empty pass. This arm was never executed under
# the kcov coverage gate before this case.
output=$("$RUNNER" "$work_dir/does-not-exist" 2>&1)
rc=$?
if [ "$rc" -ne 1 ]; then
  echo "FAIL (missing-dir): expected exit 1 for nonexistent search dir, got $rc"
  echo "$output"
  fail_count=$((fail_count + 1))
elif ! printf '%s' "$output" | grep -q "search dir does not exist: $work_dir/does-not-exist"; then
  echo "FAIL (missing-dir): missing explicit diagnostic. Got: $output"
  fail_count=$((fail_count + 1))
elif ! printf '%s' "$output" | grep -qE '^RUN_SHELL_TESTS_SUMMARY: \{"status":"error","pass":0,"fail":0,"total":0\}$'; then
  echo "FAIL (missing-dir): missing/wrong RUN_SHELL_TESTS_SUMMARY: line. Got: $output"
  fail_count=$((fail_count + 1))
else
  echo "OK (missing-dir)"
fi

# ---------- case 7: a failing file-size ratchet fails the runner ----------
# The runner wires scripts/check_file_size_ratchet.sh after the suites
# (issue #1213): a ratchet failure must fail the runner with the
# fail-status summary, not pass green. The arm drives the REAL runner
# (so kcov instruments it, the same reason case 5 runs the real one)
# with FILE_SIZE_RATCHET_MANIFEST pointed at a scratch manifest whose
# row names a file that does not exist relative to the real repo root
# (the gate resolves its own repo root when the runner passes none),
# a manifest defect the gate reports as exit 1; discovery still runs
# against the scratch all_pass dir from case 1, so the only difference
# from the case-1 invocation is the ratchet's verdict.
cat > "$work_dir/ratchet-fail-manifest.txt" <<'EOF'
scripts/no-such-hot-file.sh 10
EOF
output=$(FILE_SIZE_RATCHET_MANIFEST="$work_dir/ratchet-fail-manifest.txt" \
  "$RUNNER" "$work_dir/all_pass" 2>&1)
rc=$?
if [ "$rc" -ne 1 ]; then
  echo "FAIL (ratchet-fail): expected exit 1 on a failing ratchet manifest, got $rc"
  echo "$output"
  fail_count=$((fail_count + 1))
elif ! printf '%s' "$output" | grep -q 'manifest row names a missing file'; then
  echo "FAIL (ratchet-fail): missing the gate's manifest-defect diagnostic. Got: $output"
  fail_count=$((fail_count + 1))
elif ! printf '%s' "$output" | grep -qE '^RUN_SHELL_TESTS_SUMMARY: \{"status":"fail","pass":2,"fail":0,"total":2\}$'; then
  echo "FAIL (ratchet-fail): missing/wrong fail-status summary line. Got: $output"
  fail_count=$((fail_count + 1))
else
  echo "OK (ratchet-fail)"
fi

# ---------- case 8: test_lib.sh is excluded from discovery ----------
# The runner must skip scripts/test_lib.sh (the shared scaffolding
# library, not a test) when it matches the discovery pattern. The arm
# drives the REAL runner with SHELL_TEST_PATTERN widened to match a
# scratch dir that contains a test_lib.sh, so the skip branch runs
# under kcov (the same reason case 7 drives the real runner).
mkdir -p "$work_dir/lib_skip"
cat > "$work_dir/lib_skip/test_delta.sh" <<'EOF'
#!/usr/bin/env bash
exit 0
EOF
cat > "$work_dir/lib_skip/test_lib.sh" <<'EOF'
#!/usr/bin/env bash
echo "test_lib.sh must not run as a test"
exit 1
EOF
chmod +x "$work_dir/lib_skip"/*.sh
output=$(SHELL_TEST_PATTERN='test_*.sh' "$RUNNER" "$work_dir/lib_skip" 2>&1)
rc=$?
if [ "$rc" -ne 0 ]; then
  echo "FAIL (lib-skip): expected exit 0, got $rc"
  echo "$output"
  fail_count=$((fail_count + 1))
elif printf '%s' "$output" | grep -q 'test_lib.sh must not run as a test'; then
  echo "FAIL (lib-skip): runner executed test_lib.sh as a test. Got: $output"
  fail_count=$((fail_count + 1))
elif ! printf '%s' "$output" | grep -q 'PASS test_delta.sh'; then
  echo "FAIL (lib-skip): test_delta.sh was not run. Got: $output"
  fail_count=$((fail_count + 1))
else
  echo "OK (lib-skip)"
fi

# ---------- summary ----------
if [ "$fail_count" -eq 0 ]; then
  echo "All run_shell_tests.sh regression tests passed."
  exit 0
else
  echo "$fail_count run_shell_tests.sh test(s) failed."
  exit 1
fi
