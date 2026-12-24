#!/usr/bin/env bash
# run_shell_tests.sh — discover-and-run wrapper for scripts/test_*.sh.
#
# The growing set of shell test files in scripts/ cover the
# CI-observability helpers (brew_ci_summary, fuzz_summary,
# unittest_summary, verify_release_health, workflow_failure_notify, and
# others). They were originally runnable standalone only, with no
# workflow enumerating them (kubestellar/homebrew-tap#411); that gap is
# now closed — validate-formulae.yml's "Run scripts/test_*.sh shell
# regression tests" step invokes this wrapper directly (see
# kubestellar/homebrew-tap#390 and #465), so a regression here fails CI.
#
# This wrapper mirrors what validate-formulae.yml already does for the
# Python side (`python3 -m unittest discover -s scripts -p 'test_*.py'`):
# it discovers `scripts/test_*.sh`, executes each, and reports a
# summary.
#
# Unlike its Python-side counterpart (scripts/unittest_summary.sh, which
# emits a UNITTEST_SUMMARY: line), this runner's only outcome record was
# its own free-text "run_shell_tests.sh summary: N passed, M failed, T
# total" line — not the grep-able, fixed-shape `*_SUMMARY:` JSON record
# every other CI-observability helper in this repo emits via
# scripts/lib_emit_summary.sh (brew_ci_summary.sh, fuzz_summary.sh,
# unittest_summary.sh, verify_release_health.sh). This runner now emits a
# matching `RUN_SHELL_TESTS_SUMMARY:` line (status/pass/fail/total) in
# addition to the existing free-text line, which is left unchanged for
# backward compatibility with any existing log greps.
#
# Exit status: 0 if every discovered test exits 0, 1 otherwise (or if
# no tests are discovered — the empty-suite case is treated as a
# regression, since it would mean the scripts/ dir was inadvertently
# wiped or renamed).
#
# Usage:
#   scripts/run_shell_tests.sh                 # discover under scripts/
#   scripts/run_shell_tests.sh path/to/dir     # discover under that dir
#
# Env vars:
#   SHELL_TEST_PATTERN  glob for discovery, default 'test_*.sh'
#   SHELL_TEST_QUIET    if set to '1', suppress per-test PASS lines
#                       (failing tests always print their stdout+stderr)
#   FILE_SIZE_RATCHET_MANIFEST  override the file-size ratchet's manifest
#                       path (default .github/file-size-ratchet.txt at
#                       the repo root); the regression suite drives the
#                       ratchet-fail branch through it without touching
#                       the committed tree (the same env-override shape
#                       as SHELL_TEST_PATTERN)

set -uo pipefail

repo_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

# shellcheck source=scripts/lib_emit_summary.sh
. "$repo_root/scripts/lib_emit_summary.sh"

search_dir="${1:-$repo_root/scripts}"
pattern="${SHELL_TEST_PATTERN:-test_*.sh}"
quiet="${SHELL_TEST_QUIET:-0}"

self_basename="$(basename "${BASH_SOURCE[0]}")"

if [ ! -d "$search_dir" ]; then
  echo "run_shell_tests.sh: search dir does not exist: $search_dir" >&2
  emit_ci_summary RUN_SHELL_TESTS_SUMMARY \
    status="error" pass=0 fail=0 total=0
  exit 1
fi

# Discover. Use find (not a glob) so an empty directory doesn't leave
# the literal pattern in the list under `set -u` + no-nullglob defaults.
# -maxdepth 1 keeps discovery non-recursive to match the Python
# `unittest discover -s scripts` behavior wired in validate-formulae.yml.
mapfile -d '' -t test_files < <(
  find "$search_dir" -maxdepth 1 -type f -name "$pattern" -print0 | sort -z
)

# Guard against a runner accidentally executing itself if someone
# renames it to match the discovery pattern (e.g. test_runner.sh), and
# against executing scripts/test_lib.sh — the shared scaffolding library
# sourced by the other test_*.sh files, not a test in its own right.
filtered=()
for f in "${test_files[@]}"; do
  fbasename="$(basename "$f")"
  if [ "$fbasename" = "$self_basename" ] || [ "$fbasename" = "test_lib.sh" ]; then
    continue
  fi
  filtered+=("$f")
done
test_files=("${filtered[@]}")

total="${#test_files[@]}"
if [ "$total" -eq 0 ]; then
  echo "run_shell_tests.sh: no tests matched '$pattern' under $search_dir" >&2
  emit_ci_summary RUN_SHELL_TESTS_SUMMARY \
    status="error" pass=0 fail=0 total=0
  exit 1
fi

pass=0
fail=0
failed_names=()

for tfile in "${test_files[@]}"; do
  tname="$(basename "$tfile")"
  # Capture stdout+stderr — we replay it on failure so the caller can
  # see which assertion tripped without re-running by hand.
  output="$(bash "$tfile" 2>&1)"
  rc=$?
  if [ "$rc" -eq 0 ]; then
    pass=$((pass + 1))
    if [ "$quiet" != "1" ]; then
      echo "PASS $tname"
    fi
  else
    fail=$((fail + 1))
    failed_names+=("$tname")
    echo "FAIL $tname (exit $rc)"
    # Indent replay so it doesn't get confused with the runner's own
    # top-level PASS/FAIL/summary lines.
    printf '%s\n' "$output" | sed 's/^/    /'
  fi
done

# File-size ratchet (issue #1213, the kubestellar-mcp #1800 port): the
# battery's hot-file ceiling, run after the suites so a PR that pushes a
# watched file past its seed fails the same check the landing runs.
# Strict mode fails an over-800-line file whose manifest row was deleted
# (the un-watch-by-deletion hole). FILE_SIZE_RATCHET_MANIFEST overrides
# the manifest path for the regression suite's fail-branch arm.
ratchet_manifest="${FILE_SIZE_RATCHET_MANIFEST:-$repo_root/.github/file-size-ratchet.txt}"
if [ -f "$ratchet_manifest" ]; then
  if ! bash "$repo_root/scripts/check_file_size_ratchet.sh" \
      "$ratchet_manifest" --strict; then
    emit_ci_summary RUN_SHELL_TESTS_SUMMARY \
      status="fail" pass="$pass" fail="$fail" total="$total"
    exit 1
  fi
fi

echo
echo "run_shell_tests.sh summary: $pass passed, $fail failed, $total total"
if [ "$fail" -ne 0 ]; then
  echo "Failed tests:"
  for n in "${failed_names[@]}"; do
    echo "  - $n"
  done
  emit_ci_summary RUN_SHELL_TESTS_SUMMARY \
    status="fail" pass="$pass" fail="$fail" total="$total"
  exit 1
fi
emit_ci_summary RUN_SHELL_TESTS_SUMMARY \
  status="pass" pass="$pass" fail="$fail" total="$total"
exit 0
