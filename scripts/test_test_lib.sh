#!/usr/bin/env bash
# shellcheck disable=SC2016  # single-quoted snippets are intentionally expanded inside run_snippet sub-shells
# test_test_lib.sh — regression tests for scripts/test_lib.sh.
#
# scripts/test_lib.sh is the shared scaffolding sourced by every
# scripts/test_*.sh shell test in this repository (see the file's own
# banner). A regression in any of its helpers — e.g. assert_grep
# silently returning 0 when the haystack does not match, or
# make_fake_formulae writing a class name with a lower-cased first
# letter — would false-pass every downstream test that depends on it,
# because those tests trust the helpers to fail loudly on mismatch.
# That is the same "guard the guard" motivation .coveragerc already
# applies to scripts/coverage_gate.py: a silent regression in the
# scaffolding invalidates every gate the scaffolding is used to enforce.
#
# This test file exercises each exported helper in test_lib.sh in a
# clean sub-shell so its own $fail_count accumulator, exit path, and
# EXIT trap cannot leak into this driver. Assertions here are written
# with plain `[ ]` tests and a local counter — NOT with the helpers
# under test — so a regression in the helpers cannot silently pass
# this file.
#
# Usage: scripts/test_test_lib.sh
# Exit status: 0 if all assertions pass, 1 otherwise.

set -uo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
LIB="$SCRIPT_DIR/test_lib.sh"

if [ ! -f "$LIB" ]; then
  echo "FAIL: $LIB not found"
  exit 1
fi

driver_fail_count=0

# note <name> <message> — record a failure without using test_lib.sh.
note() {
  local name="$1" message="$2"
  echo "FAIL ($name): $message"
  driver_fail_count=$((driver_fail_count + 1))
}

# run_snippet <bash-snippet> — execute <bash-snippet> in a fresh
# sub-shell after sourcing test_lib.sh, capturing stdout+stderr in
# $out and the exit code in $rc. Uses `set +e` inside so a helper
# that legitimately returns non-zero (fail/assert_* on mismatch) does
# not abort the sub-shell before we can inspect the output.
run_snippet() {
  local snippet="$1"
  local tmp
  tmp="$(mktemp)"
  bash -c "set +e; source '$LIB'; $snippet" >"$tmp" 2>&1
  rc=$?
  out="$(cat "$tmp")"
  rm -f "$tmp"
}

# ------------------------------------------------------------------
# repo_root
# ------------------------------------------------------------------
# Called from a script inside scripts/, repo_root must resolve to the
# directory containing scripts/ (i.e. the repo root), not to scripts/
# itself. Regression here would give every downstream test a wrong
# REPO_ROOT and cause silent path miss-resolution.
expected_root="$(cd "$SCRIPT_DIR/.." && pwd)"
run_snippet 'cd "'"$SCRIPT_DIR"'" && printf "%s" "$(repo_root)"'
if [ "$rc" -ne 0 ]; then
  note "repo_root/exit" "expected 0 exit, got $rc; output: $out"
fi
if [ "$out" != "$expected_root" ]; then
  note "repo_root/value" "expected '$expected_root', got '$out'"
fi

# ------------------------------------------------------------------
# make_work_dir
# ------------------------------------------------------------------
# Must create a directory, assign it to $work_dir, and register an EXIT
# trap that removes it on shell exit.
run_snippet 'make_work_dir; [ -d "$work_dir" ] && printf "%s" "$work_dir"'
if [ "$rc" -ne 0 ]; then
  note "make_work_dir/exit" "expected 0 exit, got $rc; output: $out"
fi
if [ -z "$out" ]; then
  note "make_work_dir/set" "\$work_dir not set or directory not created"
fi
if [ -n "$out" ] && [ -d "$out" ]; then
  note "make_work_dir/cleanup" "sub-shell EXIT trap did not remove $out"
fi

# ------------------------------------------------------------------
# make_fake_formulae — class name upper-cases first letter only
# ------------------------------------------------------------------
work="$(mktemp -d)"
trap 'rm -rf "$work"' EXIT
run_snippet 'make_fake_formulae "'"$work"'" foo barBaz'
if [ "$rc" -ne 0 ]; then
  note "make_fake_formulae/exit" "expected 0 exit, got $rc; output: $out"
fi
if [ ! -f "$work/foo.rb" ]; then
  note "make_fake_formulae/foo" "foo.rb not written under $work"
elif ! grep -q '^class Foo < Formula$' "$work/foo.rb"; then
  note "make_fake_formulae/foo-class" "expected 'class Foo < Formula' in foo.rb, got: $(cat "$work/foo.rb")"
fi
if [ ! -f "$work/barBaz.rb" ]; then
  note "make_fake_formulae/barBaz" "barBaz.rb not written under $work"
elif ! grep -q '^class BarBaz < Formula$' "$work/barBaz.rb"; then
  # Regression guard for the contract "first letter upper-cased,
  # remainder preserved" — a naive `${name^}` or `tr` over the whole
  # name would corrupt camelCase formula names.
  note "make_fake_formulae/barBaz-class" "expected 'class BarBaz < Formula' in barBaz.rb, got: $(cat "$work/barBaz.rb")"
fi

# ------------------------------------------------------------------
# make_stub_brew — PATH-shim fails only for the named formula
# ------------------------------------------------------------------
# A regression here (e.g. matching the wrong $N, or always exiting 0)
# would silently pass every scripts/test_brew_audit_all*.sh case that
# relies on this shim to fail on cue.
stub_dir="$(mktemp -d)"
trap 'rm -rf "$stub_dir"' EXIT
run_snippet 'make_stub_brew "'"$stub_dir"'" beta 7 "problem report"; "'"$stub_dir"'/brew" audit --strict tap/alpha; echo "alpha_rc=$?"; "'"$stub_dir"'/brew" audit --strict tap/beta; echo "beta_rc=$?"'
if [ "$rc" -ne 0 ]; then
  note "make_stub_brew/exit" "expected 0 exit, got $rc; output: $out"
fi
case "$out" in
  *"alpha_rc=0"*) ;;
  *) note "make_stub_brew/non-failing" "expected non-failing formula to exit 0, got: $out" ;;
esac
case "$out" in
  *"problem report"*"beta_rc=7"*) ;;
  *) note "make_stub_brew/failing" "expected failing formula to print output and exit 7, got: $out" ;;
esac

# ------------------------------------------------------------------
# fail — prints FAIL line and increments $fail_count
# ------------------------------------------------------------------
run_snippet 'fail_count=0; fail case-a "boom"; printf "\nfail_count=%s" "$fail_count"'
case "$out" in
  *"FAIL (case-a): boom"*"fail_count=1"*) ;;
  *) note "fail/output" "expected FAIL line and fail_count=1, got: $out" ;;
esac

# ------------------------------------------------------------------
# assert_grep — pass path (regex match) and fail path (mismatch)
# ------------------------------------------------------------------
run_snippet 'fail_count=0; assert_grep case-a "hello world" "wor" "msg"; echo "rc=$?"; echo "fc=$fail_count"'
case "$out" in
  *"rc=0"*"fc=0"*) ;;
  *) note "assert_grep/pass" "expected rc=0 fc=0 on match, got: $out" ;;
esac
if printf '%s' "$out" | grep -q "FAIL"; then
  note "assert_grep/pass-no-fail" "assert_grep printed FAIL on a successful match: $out"
fi

run_snippet 'fail_count=0; assert_grep case-b "hello world" "zzz" "should-see-msg"; echo "rc=$?"; echo "fc=$fail_count"'
case "$out" in
  *"FAIL (case-b): should-see-msg"*"rc=1"*"fc=1"*) ;;
  *) note "assert_grep/fail" "expected FAIL line + rc=1 + fc=1 on mismatch, got: $out" ;;
esac

# ------------------------------------------------------------------
# assert_contains — literal substring match
# ------------------------------------------------------------------
# Pass path must NOT print FAIL and must return 0 without incrementing.
run_snippet 'fail_count=0; assert_contains case-a "abc.def" "c.d"; echo "rc=$?"; echo "fc=$fail_count"'
case "$out" in
  *"rc=0"*"fc=0"*) ;;
  *) note "assert_contains/pass" "expected rc=0 fc=0 on literal match, got: $out" ;;
esac
if printf '%s' "$out" | grep -q "FAIL"; then
  note "assert_contains/pass-no-fail" "assert_contains printed FAIL on a successful match: $out"
fi

# Fail path must dump the haystack between "--- output ---" fences and
# increment fail_count. Also guards that assert_contains is LITERAL:
# passing a regex-meaningful needle that is not a literal substring
# must be treated as a mismatch. A regression to `grep -q` (regex)
# would false-pass this by matching '.' as any char.
run_snippet 'fail_count=0; assert_contains case-b "abcdef" "c.d"; echo "rc=$?"; echo "fc=$fail_count"'
case "$out" in
  *"FAIL (case-b): expected output to contain: c.d"*"--- output ---"*"abcdef"*"--------------"*"rc=1"*"fc=1"*) ;;
  *) note "assert_contains/fail-literal" "expected literal-mismatch FAIL with dump on 'c.d' vs 'abcdef', got: $out" ;;
esac

# ------------------------------------------------------------------
# assert_not_contains — inverse of assert_contains
# ------------------------------------------------------------------
run_snippet 'fail_count=0; assert_not_contains case-a "abcdef" "zzz"; echo "rc=$?"; echo "fc=$fail_count"'
case "$out" in
  *"rc=0"*"fc=0"*) ;;
  *) note "assert_not_contains/pass" "expected rc=0 fc=0 when needle absent, got: $out" ;;
esac
if printf '%s' "$out" | grep -q "FAIL"; then
  note "assert_not_contains/pass-no-fail" "assert_not_contains printed FAIL when needle absent: $out"
fi

run_snippet 'fail_count=0; assert_not_contains case-b "abcdef" "cde"; echo "rc=$?"; echo "fc=$fail_count"'
case "$out" in
  *"FAIL (case-b): expected output to NOT contain: cde"*"--- output ---"*"abcdef"*"--------------"*"rc=1"*"fc=1"*) ;;
  *) note "assert_not_contains/fail" "expected FAIL with dump when needle present, got: $out" ;;
esac

# ------------------------------------------------------------------
# assert_* — the grep must not SIGPIPE the printf writer
# ------------------------------------------------------------------
# `set -o pipefail` plus `grep -q` is a race: grep -q exits as soon as
# it matches while printf is still writing, so the writer can take
# SIGPIPE (exit 141) and pipefail reports the whole pipeline failed
# even though the needle IS present. The helpers pipe to plain grep
# with stdout redirected instead, which reads all stdin and cannot
# race the writer. Hammer each helper with a large synthetic haystack
# and fail on ANY false negative. The haystack is generated, not
# selected from the tree: `ls -S scripts/*.sh | head -1` made the
# section's cost proportional to whichever test file is currently
# largest (106KB and growing at 2.8x/14 days), invisible to any CI
# budget review, while the iteration count was calibrated against a
# 38KB file that no longer exists (#1171). A generated haystack pins
# the race's preconditions at a chosen size instead:
SIGPIPE_HAY_ROWS=11000   # ~451KB; far past the 64KB pipe buffer
SIGPIPE_NEEDLE_ROW=1     # match the needle on the FIRST row
# With the needle on row 1 of a >64KB haystack, a `grep -q` regression
# fails deterministically: grep matches and exits before the writer
# finishes the first 64KB pipe write, so the writer takes SIGPIPE on
# EVERY iteration (the moving-target haystack made the same regression
# probabilistic-or-absent depending on file size). Each iteration runs
# in its own sub-shell with `set -uo pipefail` and the sourced library,
# matching how real test files use the helpers.
# The loop is bounded by wall clock as well as iterations: a slow host
# must degrade the achieved iteration count, never the suite's own
# 10-minute CI cap. 2000 iterations per helper still run well inside
# the budget on a fresh CI runner (the whole section measures in the
# tens of seconds there); the budget only ever bites on a loaded host.
SIGPIPE_ITER_PER_HELPER=2000
SIGPIPE_BUDGET_SECONDS=30
sigpipe_once() {
  local helper="$1" needle="$2"
  bash -c 'set -uo pipefail; source "$1"; fail_count=0; big="$(cat "$2")"; '"$helper"' sigpipe-race "$big" "$3" "SIGPIPE false negative"; echo "rc=$?"' _ "$LIB" "$sigpipe_tmp" "$needle"
}
sigpipe_hammer() {
  local helper="$1" needle="$2" deadline="$3"
  local fails=0 achieved=0
  for i in $(seq 1 "$SIGPIPE_ITER_PER_HELPER"); do
    out_i="$(sigpipe_once "$helper" "$needle")"
    case "$out_i" in *rc=0*) ;; *) fails=$((fails + 1));; esac
    achieved=$((achieved + 1))
    if [ "$(date +%s)" -ge "$deadline" ]; then
      break
    fi
  done
  echo "$achieved $fails"
}
# The synthetic haystack: SIGPIPE_HAY_ROWS numbered lines of ~20 bytes
# each, with the needle ('needle-then') embedded in row 1 so every
# hammer helper matches early and the writer always has >64KB left to
# write when grep exits. Rebuilding it per run keeps the section
# independent of every repository file (no growing input, no fallback
# path), at a size pinned by the constants above.
sigpipe_tmp="$(mktemp)"
{
  for i in $(seq 1 "$SIGPIPE_HAY_ROWS"); do
    printf '%05d filler-line-that-stays-fixed-width\n' "$i"
  done
  printf '%05d needle-then more-filler-after-the-needle\n' "$SIGPIPE_NEEDLE_ROW"
} >"$sigpipe_tmp"
# Move the needle row to the front (its number is the only duplicate;
# duplicate row numbers do not matter, only the needle's position).
head -n "$((SIGPIPE_HAY_ROWS - 1))" "$sigpipe_tmp" >"$sigpipe_tmp.body"
printf '%05d needle-then more-filler-after-the-needle\n' "$SIGPIPE_NEEDLE_ROW" >"$sigpipe_tmp"
cat "$sigpipe_tmp.body" >>"$sigpipe_tmp"
rm -f "$sigpipe_tmp.body"
sigpipe_fails=0
sigpipe_attempted=0
sigpipe_hammer_one() {
  # shellcheck disable=SC2034  # the verdict lands in sigpipe_fails/sigpipe_attempted via read
  read -r sigpipe_hammer_attempted sigpipe_hammer_failed <<<"$(sigpipe_hammer "$@")"
  sigpipe_attempted=$((sigpipe_attempted + sigpipe_hammer_attempted))
  sigpipe_fails=$((sigpipe_fails + sigpipe_hammer_failed))
}
sigpipe_budget_start="$(date +%s)"
sigpipe_hammer_one assert_contains 'needle-then' $((sigpipe_budget_start + SIGPIPE_BUDGET_SECONDS))
sigpipe_hammer_one assert_not_contains 'zz-definitely-absent-zz' $((sigpipe_budget_start + SIGPIPE_BUDGET_SECONDS))
sigpipe_hammer_one assert_grep 'needle-then' $((sigpipe_budget_start + SIGPIPE_BUDGET_SECONDS))
rm -f "$sigpipe_tmp"
if [ "$sigpipe_fails" -gt 0 ]; then
  note "assert_*/sigpipe-race" "$sigpipe_fails/$sigpipe_attempted iterations returned a wrong verdict (SIGPIPE race in a helper's grep pipeline)"
fi

# ------------------------------------------------------------------
# assert_exit_code — argument order is (expected, actual)
# ------------------------------------------------------------------
run_snippet 'fail_count=0; assert_exit_code case-a 0 0; echo "rc=$?"; echo "fc=$fail_count"'
case "$out" in
  *"rc=0"*"fc=0"*) ;;
  *) note "assert_exit_code/pass" "expected rc=0 fc=0 on equal codes, got: $out" ;;
esac

# Guard the (expected, actual) argument order documented in test_lib.sh:
# an accidental swap would silently invert every workflow_failure_notify
# test's exit-code contract. Passing expected=2 actual=7 must FAIL and
# the FAIL line must read "expected 2, got 7" (not the reverse).
run_snippet 'fail_count=0; assert_exit_code case-b 2 7; echo "rc=$?"; echo "fc=$fail_count"'
case "$out" in
  *"FAIL (case-b): expected exit 2, got 7"*"rc=1"*"fc=1"*) ;;
  *) note "assert_exit_code/fail-order" "expected 'expected exit 2, got 7' FAIL line, got: $out" ;;
esac

# ------------------------------------------------------------------
# assert_exit_code — optional custom message
# ------------------------------------------------------------------
run_snippet 'fail_count=0; assert_exit_code case-c 4 5 "wrong-exit"; echo "rc=$?"; echo "fc=$fail_count"'
case "$out" in
  *"FAIL (case-c): wrong-exit"*"rc=1"*"fc=1"*) ;;
  *) note "assert_exit_code/message" "expected FAIL with 'wrong-exit' message, got: $out" ;;
esac

# ------------------------------------------------------------------
# finish — exit 0 on fail_count=0, exit 1 otherwise
# ------------------------------------------------------------------
run_snippet 'fail_count=0; finish widget'
if [ "$rc" -ne 0 ]; then
  note "finish/pass-exit" "expected exit 0 when fail_count=0, got $rc"
fi
case "$out" in
  *"All widget tests passed."*) ;;
  *) note "finish/pass-line" "expected 'All widget tests passed.' line, got: $out" ;;
esac

run_snippet 'fail_count=2; finish widget'
if [ "$rc" -ne 1 ]; then
  note "finish/fail-exit" "expected exit 1 when fail_count>0, got $rc"
fi
case "$out" in
  *"2 widget test(s) failed."*) ;;
  *) note "finish/fail-line" "expected '2 widget test(s) failed.' line, got: $out" ;;
esac

# ------------------------------------------------------------------
# summary
# ------------------------------------------------------------------
if [ "$driver_fail_count" -eq 0 ]; then
  echo "All test_lib.sh tests passed."
  exit 0
else
  echo "$driver_fail_count test_lib.sh test(s) failed."
  exit 1
fi
