#!/usr/bin/env bash
# test_unittest_summary.sh — regression tests for scripts/unittest_summary.sh.
#
# Guards against the summary line silently losing its stdout-only,
# always-emitted contract: passing, failing, erroring, and empty test
# suites must each still produce exactly one UNITTEST_SUMMARY: JSON line
# with the correct status/counts, the underlying unittest verbose output
# must still appear unmodified, and the script's own exit status must
# reflect the summary status (0 only for "pass") so a future edit can't
# reintroduce a silent no-tests-ran gap like #268.
#
# Usage: scripts/test_unittest_summary.sh
# Exit status: 0 if all assertions pass, 1 otherwise.

set -uo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SCRIPT="$REPO_ROOT/scripts/unittest_summary.sh"

# shellcheck source=scripts/test_lib.sh
. "$REPO_ROOT/scripts/test_lib.sh"

# fail_count and assert_contains are provided by test_lib.sh so this file
# and test_unittest_summary_edge_cases.sh share one implementation.

work_dir="$(mktemp -d)"
trap 'rm -rf "$work_dir"' EXIT

write_case_dir() {
  local dir="$1"
  mkdir -p "$dir"
}

# --- Case 1: a single passing test ---
pass_dir="$work_dir/pass"
write_case_dir "$pass_dir"
cat > "$pass_dir/test_ok.py" <<'EOF'
import unittest

class OkTest(unittest.TestCase):
    def test_true(self):
        self.assertTrue(True)

if __name__ == "__main__":
    unittest.main()
EOF
output=$(SCRIPTS_DIR="$pass_dir" "$SCRIPT" 2>&1)
exit_code=$?
assert_contains "pass-summary-line" "$output" 'UNITTEST_SUMMARY: {"status":"pass"'
assert_contains "pass-tests-run" "$output" '"tests_run":1'
assert_contains "pass-failures" "$output" '"failures":0'
assert_contains "pass-verbose-preserved" "$output" "test_true"
assert_exit_code "pass-exit" 0 "$exit_code"

# --- Case 2: a failing test ---
fail_dir="$work_dir/fail"
write_case_dir "$fail_dir"
cat > "$fail_dir/test_bad.py" <<'EOF'
import unittest

class BadTest(unittest.TestCase):
    def test_false(self):
        self.assertTrue(False)

if __name__ == "__main__":
    unittest.main()
EOF
output=$(SCRIPTS_DIR="$fail_dir" "$SCRIPT" 2>&1)
exit_code=$?
assert_contains "fail-summary-line" "$output" 'UNITTEST_SUMMARY: {"status":"fail"'
assert_contains "fail-tests-run" "$output" '"tests_run":1'
assert_contains "fail-failures" "$output" '"failures":1'
assert_exit_code "fail-exit" 1 "$exit_code"

# --- Case 3: an erroring test ---
error_dir="$work_dir/error"
write_case_dir "$error_dir"
cat > "$error_dir/test_error.py" <<'EOF'
import unittest

class ErrorTest(unittest.TestCase):
    def test_raises(self):
        raise ValueError("boom")

if __name__ == "__main__":
    unittest.main()
EOF
output=$(SCRIPTS_DIR="$error_dir" "$SCRIPT" 2>&1)
exit_code=$?
assert_contains "error-summary-line" "$output" 'UNITTEST_SUMMARY: {"status":"fail"'
assert_contains "error-errors" "$output" '"errors":1'
assert_exit_code "error-exit" 1 "$exit_code"

# --- Case 4: no matching test_*.py files at all ---
empty_dir="$work_dir/empty"
write_case_dir "$empty_dir"
output=$(SCRIPTS_DIR="$empty_dir" "$SCRIPT" 2>&1)
exit_code=$?
assert_contains "no-tests-summary-line" "$output" 'UNITTEST_SUMMARY: {"status":"no_tests"'
assert_contains "no-tests-run-zero" "$output" '"tests_run":0'
assert_exit_code "no-tests-exit" 1 "$exit_code"

# --- Case 5: COVERAGE_SOURCE set -> the discovery runs under ---
# --- `coverage run --source=...` and the summary contract holds ---
# --- unchanged. validate-formulae.yml's "Run all scripts/test_*.py ---
# --- unit tests" step sets COVERAGE_SOURCE=scripts on every push and ---
# --- pull request, but no case in this suite ever set it, so the arm ---
# --- (line 58) had zero executions under the suite while running in ---
# --- every CI job: a regression there (a dropped PIPESTATUS read, ---
# --- a summary that stops emitting under coverage) would only surface ---
# --- as a red required check, not a failing regression test. The ---
# --- case runs against a stub `coverage` on PATH that records its ---
# --- argv and replays a real unittest discovery run, so the assertion ---
# --- pins both the invocation shape and the unchanged summary line. ---
cov_stub_dir="$work_dir/cov-stub"
mkdir -p "$cov_stub_dir"
cat > "$cov_stub_dir/coverage" <<STUB
#!/usr/bin/env bash
printf '%s\n' "\$*" >> "$cov_stub_dir/coverage.argv.log"
# The real coverage CLI is: coverage run --source=X -m unittest discover ...
# (\$1=run \$2=--source=X \$3=-m \$4=unittest), so the replay re-inserts -m
# and hands everything from \$4 on to python3 unchanged.
shift 3
exec python3 -u -m "\$@"
STUB
chmod +x "$cov_stub_dir/coverage"
cov_dir="$work_dir/cov-case"
write_case_dir "$cov_dir"
cat > "$cov_dir/test_ok.py" <<'EOF'
import unittest

class OkTest(unittest.TestCase):
    def test_ok(self):
        self.assertTrue(True)

if __name__ == "__main__":
    unittest.main()
EOF
output=$(PATH="$cov_stub_dir:$PATH" SCRIPTS_DIR="$cov_dir" COVERAGE_SOURCE="$cov_dir" "$SCRIPT" 2>&1)
exit_code=$?
assert_contains "cov-summary-line" "$output" 'UNITTEST_SUMMARY: {"status":"pass"'
assert_contains "cov-tests-run" "$output" '"tests_run":1'
assert_exit_code "cov-exit" 0 "$exit_code"
cov_argv="$(cat "$cov_stub_dir/coverage.argv.log")"
assert_contains "cov-invocation-runs-under-coverage" "$cov_argv" "run --source=$cov_dir"
assert_contains "cov-invocation-discovers" "$cov_argv" "unittest discover"

if [ "$fail_count" -eq 0 ]; then
  echo "All unittest_summary.sh tests passed."
  exit 0
else
  echo "$fail_count unittest_summary.sh test(s) failed."
  exit 1
fi
