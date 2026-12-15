#!/usr/bin/env bash
# test_brew_test_installed.sh — regression tests for
# scripts/brew_test_installed.sh.
#
# Guards the "skip formulae that were never installed" contract: a
# formula absent from the installed list must be skipped with an
# `::notice::` and exit 0 rather than failing, while an installed
# formula's `brew test` failure must propagate its exit code and stop
# before any later formula. Uses INSTALLED_FORMULAE directly (as
# scripts/test_brew_ci_summary.sh does) rather than a `brew list` stub,
# since that is the script's own test-injection seam.
#
# Usage: scripts/test_brew_test_installed.sh
# Exit status: 0 if all assertions pass, 1 otherwise.

set -uo pipefail

# shellcheck source=scripts/test_lib.sh
source "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/test_lib.sh"

REPO_ROOT="$(repo_root)"
SCRIPT="$REPO_ROOT/scripts/brew_test_installed.sh"

make_work_dir

# make_stub_brew <dir> <test_fail_formula_or_empty> <exit_code>
make_stub_brew() {
  local dir="$1" fail_formula="$2" exit_code="$3"
  mkdir -p "$dir"
  cat > "$dir/brew" <<STUB
#!/usr/bin/env bash
if [ "\$1" = "test" ]; then
  name="\${2##*/}"
  if [ "\$name" = "$fail_formula" ]; then
    exit $exit_code
  fi
  exit 0
fi
exit 0
STUB
  chmod +x "$dir/brew"
}

formula_dir="$work_dir/Formula"
make_fake_formulae "$formula_dir" alpha beta gamma

stub="$work_dir/stub"

# --- Case 1: none installed -> every formula skipped, exit 0 ---
make_stub_brew "$stub" "" 0
output=$(env -i PATH="$stub:/usr/bin:/bin" FORMULA_DIR="$formula_dir" INSTALLED_FORMULAE="" \
  "${SHELL_COVERAGE_BASH:-bash}" "$SCRIPT" 2>&1)
code=$?
assert_exit_code "none-installed exit" 0 "$code"
assert_contains "none-installed skips alpha" "$output" "::notice title=Skipping test::kubestellar/tap/alpha was not installed"
assert_contains "none-installed skips beta" "$output" "::notice title=Skipping test::kubestellar/tap/beta was not installed"
assert_contains "none-installed skips gamma" "$output" "::notice title=Skipping test::kubestellar/tap/gamma was not installed"
assert_contains "none-installed summary counts" "$output" "BREW_TEST_INSTALLED_SUMMARY: {\"status\":\"success\",\"formula_count\":3,\"tested_count\":0,\"skipped_count\":3}"

# --- Case 2: all installed, all pass -> exit 0, one group per formula ---
output=$(env -i PATH="$stub:/usr/bin:/bin" FORMULA_DIR="$formula_dir" \
  INSTALLED_FORMULAE="$(printf 'alpha\nbeta\ngamma')" "${SHELL_COVERAGE_BASH:-bash}" "$SCRIPT" 2>&1)
code=$?
assert_exit_code "all-installed-pass exit" 0 "$code"
group_count=$(printf '%s\n' "$output" | grep -c '^::group::brew test')
assert_exit_code "all-installed-pass group count" 3 "$group_count"
assert_contains "all-installed-pass summary counts" "$output" "BREW_TEST_INSTALLED_SUMMARY: {\"status\":\"success\",\"formula_count\":3,\"tested_count\":3,\"skipped_count\":0}"

# --- Case 3: beta installed but its test fails -> propagate exit code, stop before gamma ---
make_stub_brew "$stub" "beta" 9
output=$(env -i PATH="$stub:/usr/bin:/bin" FORMULA_DIR="$formula_dir" \
  INSTALLED_FORMULAE="$(printf 'alpha\nbeta\ngamma')" "${SHELL_COVERAGE_BASH:-bash}" "$SCRIPT" 2>&1)
code=$?
assert_exit_code "beta-test-fails propagates exit code" 9 "$code"
assert_not_contains "beta-test-fails does not reach gamma" "$output" "brew test kubestellar/tap/gamma"
assert_contains "beta-test-fails summary status" "$output" "BREW_TEST_INSTALLED_SUMMARY: {\"status\":\"failed\",\"formula_count\":2,\"tested_count\":1,\"skipped_count\":0}"

# --- Case 4: only alpha installed -> beta/gamma skipped, alpha tested ---
make_stub_brew "$stub" "" 0
output=$(env -i PATH="$stub:/usr/bin:/bin" FORMULA_DIR="$formula_dir" \
  INSTALLED_FORMULAE="alpha" "${SHELL_COVERAGE_BASH:-bash}" "$SCRIPT" 2>&1)
code=$?
assert_exit_code "only-alpha-installed exit" 0 "$code"
assert_contains "only-alpha-installed tests alpha" "$output" "::group::brew test kubestellar/tap/alpha"
assert_contains "only-alpha-installed skips beta" "$output" "::notice title=Skipping test::kubestellar/tap/beta was not installed"
assert_contains "only-alpha-installed summary counts" "$output" "BREW_TEST_INSTALLED_SUMMARY: {\"status\":\"success\",\"formula_count\":3,\"tested_count\":1,\"skipped_count\":2}"

# --- Case 5: INSTALLED_FORMULAE unset -> the script derives the list ---
# --- from `brew list --formula` (the arm brew-ci.yml's job runs when ---
# --- the workflow does not pass the env var). Every case above sets   ---
# --- INSTALLED_FORMULAE explicitly, so the `brew list` fallback arm   ---
# --- had zero executions under this suite (the kcov gate's merged     ---
# --- report on main listed line 43 as never-covered): a stub `brew`   ---
# --- that answers `list --formula` with the three names must produce  ---
# --- the same all-installed pass shape as Case 2.                     ---
# make_stub_brew_list <dir> - a brew stub whose `list --formula` prints
# the three fixture formula names and whose `test` subcommand succeeds.
make_stub_brew_list() {
  local dir="$1"
  mkdir -p "$dir"
  cat > "$dir/brew" <<STUB
#!/usr/bin/env bash
case "\$1 \$2" in
  "list --formula")
    printf 'alpha\nbeta\ngamma\n'
    exit 0
    ;;
esac
exit 0
STUB
  chmod +x "$dir/brew"
}
stub_list="$work_dir/stub_list"
make_stub_brew_list "$stub_list"
# env -i WITHOUT INSTALLED_FORMULAE (neither set nor set-empty): the
# arm's condition is `[ -z "${INSTALLED_FORMULAE+x}" ]`, so only a fully
# unset variable reaches the `brew list` substitution.
output=$(env -i PATH="$stub_list:/usr/bin:/bin" FORMULA_DIR="$formula_dir" \
  "${SHELL_COVERAGE_BASH:-bash}" "$SCRIPT" 2>&1)
code=$?
assert_exit_code "unset-installed-list exit" 0 "$code"
group_count=$(printf '%s\n' "$output" | grep -c '^::group::brew test')
assert_exit_code "unset-installed-list group count" 3 "$group_count"
assert_contains "unset-installed-list summary counts" "$output" "BREW_TEST_INSTALLED_SUMMARY: {\"status\":\"success\",\"formula_count\":3,\"tested_count\":3,\"skipped_count\":0}"

# --- Case 6: a brew test child that reads stdin must not truncate the loop ---
# The live 2026-10-08 regression (PR #681's while-read over a process
# substitution): the real Ruby `brew test` child drains the loop's stdin
# on some platforms, so after the FIRST installed formula the read
# returns EOF and the loop exits green having tested 1 of 3. Every CI
# run since 2026-10-08 shows formula_count:1 on both matrix legs. The
# stubs above never read stdin, which is why the suite stayed green
# through the regression. This stub drains stdin the way the real child
# does, so the regression shape is reachable from the suite.
make_stdin_draining_stub_brew() {
  local dir="$1"
  mkdir -p "$dir"
  cat > "$dir/brew" <<STUB
#!/usr/bin/env bash
# Reads stdin like the real Ruby brew child does on affected platforms.
cat > /dev/null 2>/dev/null || true
exit 0
STUB
  chmod +x "$dir/brew"
}
stub_drain="$work_dir/stub_drain"
make_stdin_draining_stub_brew "$stub_drain"
output=$(env -i PATH="$stub_drain:/usr/bin:/bin" FORMULA_DIR="$formula_dir" \
  INSTALLED_FORMULAE="$(printf 'alpha\nbeta\ngamma')" \
  "${SHELL_COVERAGE_BASH:-bash}" "$SCRIPT" 2>&1)
code=$?
assert_exit_code "stdin-draining brew test exit" 0 "$code"
group_count=$(printf '%s\n' "$output" | grep -c '^::group::brew test')
assert_exit_code "stdin-draining brew test group count" 3 "$group_count"
assert_contains "stdin-draining brew test summary counts" "$output" "BREW_TEST_INSTALLED_SUMMARY: {\"status\":\"success\",\"formula_count\":3,\"tested_count\":3,\"skipped_count\":0}"

if [ "$fail_count" -gt 0 ]; then
  echo "$fail_count assertion(s) failed"
  exit 1
fi
echo "All brew_test_installed.sh assertions passed"
