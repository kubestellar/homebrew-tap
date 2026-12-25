#!/usr/bin/env bash
# test_verify_release_health.sh — regression guard for scripts/verify_release_health.sh.
#
# The production script had no companion test: every other script under
# scripts/ (brew_ci_summary.sh, fuzz_summary.sh, validate_formulae.py) has
# at least one test_*.sh or test_*.py, but verify_release_health.sh did
# not. That left the following branches unprotected against regression:
#
#   1. `brew` missing on PATH → exit 2, error message.
#   2. Successful fetch path → per-formula "fetch: OK" + summary status=pass.
#   3. Failed fetch path → per-formula "fetch: FAILED" + summary status=fail
#      + failed_count reflecting the count.
#   4. Explicit CLI argument for a formula whose Formula/<name>.rb file
#      does not exist → SKIP branch, failed_count increments, exit 1.
#   5. Auto-discovery loop over Formula/*.rb populates the formulae list
#      when no CLI arguments are given.
#   6. VERIFY_RELEASE_HEALTH_SUMMARY: single-line JSON summary shape —
#      status/formula_count/failed_count — matches the documented
#      "bounded integer counts" contract inside the script header.
#   7. Name-form fetch contract (issue #1218's code side): every brew
#      fetch runs through the tap-qualified name, never a filesystem
#      path, and the script registers the checkout as the local tap
#      before fetching. The stub brew refuses `.rb` path arguments
#      exactly like a current Homebrew, so a revert to the path form
#      reddens case 7a (the brew.log assertion) AND case 2 (the fetch
#      itself fails against the refusing stub).
#   8. Tap-registration preflight: a brew whose `tap` registration fails
#      AND whose `tap-info` confirms no tap of that name is registered
#      exits 2 with the registration diagnostic, without fetching any
#      formula or reporting a formula as broken.
#
# Cases 2/3/5 need a stub `brew` on PATH (real Homebrew is not installed
# in CI containers and reaching out to the network is banned anyway), and
# a temp git repo so `git -C ... log` returns a real "last commit" line.
#
# Usage: scripts/test_verify_release_health.sh
# Exit status: 0 if all assertions pass, 1 otherwise.

set -uo pipefail

# shellcheck source=scripts/test_lib.sh
source "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/test_lib.sh"

REPO_ROOT="$(repo_root)"
SCRIPT_SOURCE="$REPO_ROOT/scripts/verify_release_health.sh"
# The script sources scripts/lib_emit_summary.sh and scripts/lib_formula_iter.sh
# relative to its own location, so every fixture copies both libraries
# alongside it (_make_fixture copies lib_formula_iter.sh unconditionally).
LIB_SOURCE="$REPO_ROOT/scripts/lib_emit_summary.sh"

if [ ! -f "$SCRIPT_SOURCE" ]; then
  echo "FAIL (setup): script not found at $SCRIPT_SOURCE"
  exit 1
fi

make_work_dir
work_root="$work_dir"

# _make_fixture is now shared via test_lib.sh (sourced above).

# ---------------------------------------------------------------------------
# Helper: write a stub `brew` executable to $1/bin/brew with the exit
# code from $2 (default 0). The stub records its argv into $1/bin/brew.log
# so cases can assert on it if useful.
#
# The stub refuses path-formula arguments the way a current Homebrew
# does (its Formulary has rejected path arguments since the "Require
# explicit private package source loading" change of 2026-11-09: a
# `.rb` path prints "Loading formulae from paths or URLs is not
# supported; use a formula name." and exits 1). Before issue #1218's
# fix this stub was path-blind, so the production script's path-form
# `brew fetch --formula <path>.rb` invocation passed CI while failing
# on every real Homebrew - the exact "CI cannot see this" gap the
# issue's code-side note records. The stub also accepts the two-argument
# `brew tap <name> <dir>` registration and `brew tap-info` probes the
# script performs before fetching.
# ---------------------------------------------------------------------------
_stub_brew() {
  local dir="$1"; local exit_code="${2:-0}"
  mkdir -p "$dir/bin"
  cat > "$dir/bin/brew" <<EOF
#!/usr/bin/env bash
printf '%s ' "\$@" >> "$dir/bin/brew.log"
printf '\n' >> "$dir/bin/brew.log"
for arg in "\$@"; do
  case "\$arg" in
    *.rb)
      echo "Loading formulae from paths or URLs is not supported; use a formula name."
      exit 1
      ;;
  esac
done
case "\$1" in
  tap|tap-info) exit 0 ;;
  fetch) exit $exit_code ;;
esac
exit $exit_code
EOF
  chmod +x "$dir/bin/brew"
}

# ---------------------------------------------------------------------------
# Case 1: brew is not on PATH → exit 2, error to stderr.
# ---------------------------------------------------------------------------
case_dir="$work_root/case1"
_make_fixture "$case_dir" foo
# Restrict PATH to /usr/bin:/bin (no brew) — mktemp, cp, chmod etc. are
# there; git already ran during fixture setup so the subshell doesn't
# need git on PATH.
output=$(PATH="/usr/bin:/bin" "$case_dir/scripts/verify_release_health.sh" 2>&1)
exit_code=$?
if [ "$exit_code" -ne 2 ]; then
  echo "FAIL (no-brew): expected exit=2, got exit=$exit_code. Output: $output"
  fail_count=$((fail_count + 1))
elif ! printf '%s' "$output" | grep -q "'brew' is not on PATH"; then
  echo "FAIL (no-brew): expected 'brew is not on PATH' diagnostic. Got: $output"
  fail_count=$((fail_count + 1))
else
  echo "OK (no-brew)"
fi

# ---------------------------------------------------------------------------
# Case 2: successful fetch (stubbed brew, one formula, explicit arg).
# ---------------------------------------------------------------------------
case_dir="$work_root/case2"
_make_fixture "$case_dir" foo
_stub_brew "$case_dir" 0
output=$(PATH="$case_dir/bin:/usr/bin:/bin" \
  "$case_dir/scripts/verify_release_health.sh" foo 2>&1)
exit_code=$?
if [ "$exit_code" -ne 0 ]; then
  echo "FAIL (success): expected exit=0, got exit=$exit_code. Output: $output"
  fail_count=$((fail_count + 1))
elif ! printf '%s' "$output" | grep -q "fetch: OK"; then
  echo "FAIL (success): expected 'fetch: OK'. Got: $output"
  fail_count=$((fail_count + 1))
elif ! printf '%s' "$output" | grep -q '"status":"pass"'; then
  echo "FAIL (success): expected status=pass. Got: $output"
  fail_count=$((fail_count + 1))
elif ! printf '%s' "$output" | grep -q '"formula_count":1'; then
  echo "FAIL (success): expected formula_count=1. Got: $output"
  fail_count=$((fail_count + 1))
elif ! printf '%s' "$output" | grep -q '"failed_count":0'; then
  echo "FAIL (success): expected failed_count=0. Got: $output"
  fail_count=$((fail_count + 1))
else
  echo "OK (success)"
fi

# ---------------------------------------------------------------------------
# Case 3: failed fetch (stubbed brew returns 1).
# ---------------------------------------------------------------------------
case_dir="$work_root/case3"
_make_fixture "$case_dir" foo
_stub_brew "$case_dir" 1
output=$(PATH="$case_dir/bin:/usr/bin:/bin" \
  "$case_dir/scripts/verify_release_health.sh" foo 2>&1)
exit_code=$?
if [ "$exit_code" -ne 1 ]; then
  echo "FAIL (fetch-fail): expected exit=1, got exit=$exit_code. Output: $output"
  fail_count=$((fail_count + 1))
elif ! printf '%s' "$output" | grep -q "fetch: FAILED"; then
  echo "FAIL (fetch-fail): expected 'fetch: FAILED'. Got: $output"
  fail_count=$((fail_count + 1))
elif ! printf '%s' "$output" | grep -q '"status":"fail"'; then
  echo "FAIL (fetch-fail): expected status=fail. Got: $output"
  fail_count=$((fail_count + 1))
elif ! printf '%s' "$output" | grep -q '"failed_count":1'; then
  echo "FAIL (fetch-fail): expected failed_count=1. Got: $output"
  fail_count=$((fail_count + 1))
else
  echo "OK (fetch-fail)"
fi

# ---------------------------------------------------------------------------
# Case 4: explicit CLI arg for a formula whose file does not exist →
# SKIP branch, failed_count=1, exit 1. No formula FETCH may run (the
# only permitted brew calls are the preflight registration probes,
# which happen before any formula is visited; asserted by requiring
# every brew.log line to lack a fetch).
# ---------------------------------------------------------------------------
case_dir="$work_root/case4"
_make_fixture "$case_dir" foo   # only foo.rb exists
_stub_brew "$case_dir" 0
output=$(PATH="$case_dir/bin:/usr/bin:/bin" \
  "$case_dir/scripts/verify_release_health.sh" ghost 2>&1)
exit_code=$?
brew_calls="$(cat "$case_dir/bin/brew.log" 2>/dev/null || true)"
if [ "$exit_code" -ne 1 ]; then
  echo "FAIL (missing-formula): expected exit=1, got exit=$exit_code. Output: $output"
  fail_count=$((fail_count + 1))
elif ! printf '%s' "$output" | grep -q "SKIP: no such formula file"; then
  echo "FAIL (missing-formula): expected SKIP diagnostic. Got: $output"
  fail_count=$((fail_count + 1))
elif ! printf '%s' "$output" | grep -q '"failed_count":1'; then
  echo "FAIL (missing-formula): expected failed_count=1. Got: $output"
  fail_count=$((fail_count + 1))
elif printf '%s' "$brew_calls" | grep -q "fetch"; then
  echo "FAIL (missing-formula): brew fetch ran for a formula whose file does not exist, but the SKIP branch should short-circuit before it. Got: $brew_calls"
  fail_count=$((fail_count + 1))
else
  echo "OK (missing-formula)"
fi

# ---------------------------------------------------------------------------
# Case 5: auto-discovery — no CLI args, multiple Formula/*.rb files,
# mixed brew fetch results (via a stub whose exit code depends on argv).
# Locks: (a) both formulae are visited, (b) failed_count reflects the
# single failure, (c) status=fail because failed_count > 0.
# ---------------------------------------------------------------------------
case_dir="$work_root/case5"
_make_fixture "$case_dir" alpha beta
# Custom stub: succeed for alpha, fail for beta. The last fetch argv is
# the tap-qualified formula name (kubestellar/tap/<name>, issue #1218's
# name-form contract); route on its tail, and accept the registration
# probes (tap/tap-info) the preflight performs.
mkdir -p "$case_dir/bin"
cat > "$case_dir/bin/brew" <<'EOF'
#!/usr/bin/env bash
case "$1" in
  tap|tap-info) exit 0 ;;
esac
last="${!#}"
case "$last" in
  */beta) exit 1 ;;
  *)      exit 0 ;;
esac
EOF
chmod +x "$case_dir/bin/brew"
output=$(PATH="$case_dir/bin:/usr/bin:/bin" \
  "$case_dir/scripts/verify_release_health.sh" 2>&1)
exit_code=$?
if [ "$exit_code" -ne 1 ]; then
  echo "FAIL (auto-mixed): expected exit=1, got exit=$exit_code. Output: $output"
  fail_count=$((fail_count + 1))
elif ! printf '%s' "$output" | grep -q '"formula_count":2'; then
  echo "FAIL (auto-mixed): expected formula_count=2 (auto-discovery). Got: $output"
  fail_count=$((fail_count + 1))
elif ! printf '%s' "$output" | grep -q '"failed_count":1'; then
  echo "FAIL (auto-mixed): expected failed_count=1. Got: $output"
  fail_count=$((fail_count + 1))
elif ! printf '%s' "$output" | grep -q '"status":"fail"'; then
  echo "FAIL (auto-mixed): expected status=fail. Got: $output"
  fail_count=$((fail_count + 1))
elif ! printf '%s' "$output" | grep -q "^== alpha ==$"; then
  echo "FAIL (auto-mixed): missing '== alpha ==' header. Got: $output"
  fail_count=$((fail_count + 1))
elif ! printf '%s' "$output" | grep -q "^== beta ==$"; then
  echo "FAIL (auto-mixed): missing '== beta ==' header. Got: $output"
  fail_count=$((fail_count + 1))
else
  echo "OK (auto-mixed)"
fi

# ---------------------------------------------------------------------------
# Case 6: VERIFY_RELEASE_HEALTH_SUMMARY: JSON shape — bounded integer
# fields + status enum. Guards the contract documented in the script
# header ("bounded integer counts, safe to grep").
# ---------------------------------------------------------------------------
case_dir="$work_root/case6"
_make_fixture "$case_dir" foo
_stub_brew "$case_dir" 0
output=$(PATH="$case_dir/bin:/usr/bin:/bin" \
  "$case_dir/scripts/verify_release_health.sh" foo 2>&1)
summary_line=$(printf '%s\n' "$output" | grep '^VERIFY_RELEASE_HEALTH_SUMMARY: ' || true)
if [ -z "$summary_line" ]; then
  echo "FAIL (summary-shape): missing VERIFY_RELEASE_HEALTH_SUMMARY: line. Got: $output"
  fail_count=$((fail_count + 1))
elif ! printf '%s' "$summary_line" \
      | grep -Eq '^VERIFY_RELEASE_HEALTH_SUMMARY: \{"status":"(pass|fail)","formula_count":[0-9]+,"failed_count":[0-9]+\}$'; then
  echo "FAIL (summary-shape): line does not match expected JSON shape."
  echo "Got: $summary_line"
  fail_count=$((fail_count + 1))
else
  echo "OK (summary-shape)"
fi

# ---------------------------------------------------------------------------
# Case 7: name-form fetch contract (issue #1218's code side). The stub
# brew (see _stub_brew) refuses .rb path arguments the way a current
# Homebrew does, so this case locks BOTH halves of the contract: the
# fetch line in brew.log carries the tap-qualified name
# (kubestellar/tap/foo, never a path), and the registration call
# precedes it. A revert to the path form fails here on the brew.log
# assertion and in case 2 on the refused fetch itself.
# ---------------------------------------------------------------------------
case_dir="$work_root/case7"
_make_fixture "$case_dir" foo
_stub_brew "$case_dir" 0
output=$(PATH="$case_dir/bin:/usr/bin:/bin" \
  "$case_dir/scripts/verify_release_health.sh" foo 2>&1)
exit_code=$?
brew_calls="$(cat "$case_dir/bin/brew.log" 2>/dev/null || true)"
if [ "$exit_code" -ne 0 ]; then
  echo "FAIL (name-form): expected exit=0, got exit=$exit_code. Output: $output"
  fail_count=$((fail_count + 1))
elif ! printf '%s' "$brew_calls" | grep -q "fetch --formula kubestellar/tap/foo"; then
  echo "FAIL (name-form): expected a 'fetch --formula kubestellar/tap/foo' call in brew.log. Got: $brew_calls"
  fail_count=$((fail_count + 1))
elif printf '%s' "$brew_calls" | grep -q "\.rb"; then
  echo "FAIL (name-form): brew was invoked with a .rb path argument (Homebrew's Formulary refuses path arguments since 2026-11-09, issue #1218). Got: $brew_calls"
  fail_count=$((fail_count + 1))
elif ! printf '%s' "$brew_calls" | grep -q "tap kubestellar/tap "; then
  echo "FAIL (name-form): expected a 'tap kubestellar/tap <dir>' registration call before the fetch. Got: $brew_calls"
  fail_count=$((fail_count + 1))
else
  echo "OK (name-form)"
fi

# ---------------------------------------------------------------------------
# Case 8: tap-registration preflight hard-fails closed. A stub whose
# `brew tap` registration fails and whose `tap-info` confirms no tap of
# that name is registered must exit 2 with the diagnostic, fetch no
# formula (brew.log holds neither a fetch nor a formula name), and emit
# no VERIFY_RELEASE_HEALTH_SUMMARY record - the script must not report
# a formula as broken (or healthy) when its own setup failed.
# ---------------------------------------------------------------------------
case_dir="$work_root/case8"
_make_fixture "$case_dir" foo
mkdir -p "$case_dir/bin"
cat > "$case_dir/bin/brew" <<'EOF'
#!/usr/bin/env bash
printf '%s ' "$@" >> "$(dirname "$0")/brew.log"
printf '\n' >> "$(dirname "$0")/brew.log"
case "$1" in
  tap) exit 1 ;;
  tap-info) exit 1 ;;
esac
exit 0
EOF
chmod +x "$case_dir/bin/brew"
output=$(PATH="$case_dir/bin:/usr/bin:/bin" \
  "$case_dir/scripts/verify_release_health.sh" foo 2>&1)
exit_code=$?
brew_calls="$(cat "$case_dir/bin/brew.log" 2>/dev/null || true)"
if [ "$exit_code" -ne 2 ]; then
  echo "FAIL (tap-fail): expected exit=2 on failed registration with no registered tap, got exit=$exit_code. Output: $output"
  fail_count=$((fail_count + 1))
elif ! printf '%s' "$output" | grep -q "could not register 'kubestellar/tap'"; then
  echo "FAIL (tap-fail): expected the registration diagnostic. Got: $output"
  fail_count=$((fail_count + 1))
elif printf '%s' "$brew_calls" | grep -q "fetch"; then
  echo "FAIL (tap-fail): brew fetch ran despite the failed registration. Got: $brew_calls"
  fail_count=$((fail_count + 1))
elif printf '%s' "$output" | grep -q "VERIFY_RELEASE_HEALTH_SUMMARY"; then
  echo "FAIL (tap-fail): a summary record was emitted despite the failed registration. Got: $output"
  fail_count=$((fail_count + 1))
else
  echo "OK (tap-fail)"
fi

finish "verify_release_health.sh"
