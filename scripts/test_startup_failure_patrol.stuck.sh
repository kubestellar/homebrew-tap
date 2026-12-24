#!/usr/bin/env bash
# test_startup_failure_patrol.stuck.sh - the stuck family's slice
# of the startup-failure-patrol regression suite (issue #1213 split
# from the former single-file scripts/test_startup_failure_patrol.sh,
# check-for-check identical; the mcp #1806 shape). The stuck-queued-count mode (the run-that-never-starts class), s1-s10.
#
# Usage: scripts/test_startup_failure_patrol.stuck.sh
# Exit status: 0 if all assertions pass, 1 otherwise.

# shellcheck source=scripts/startup_failure_patrol-helpers.sh
source "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/startup_failure_patrol-helpers.sh"

# --- stuck-queued-count: the run-that-never-starts class (the port ---
# --- of kubestellar-mcp #1552 / docs #7905; s1-s10 above)          ---

# --- s1: the query shape: repo-wide runs endpoint, status=queued,
# server-side closed window, per_page=1 ---
stub_stuck="$work_dir/stub_stuck"
make_stub_gh "$stub_stuck" "1" 0
output=$(GH="$stub_stuck/gh" REPOSITORY="kubestellar/homebrew-tap" \
  "$SCRIPT" stuck-queued-count 2>&1)
code=$?
assert_exit_code "stuck-queued base exit" 0 "$code"
assert_contains "stuck-queued prints the run_count line" "$output" "run_count=1"
argv="$(cat "$stub_stuck/gh.argv")"
assert_contains "stuck-queued argv targets the repository-wide runs endpoint" "$argv" \
  "repos/kubestellar/homebrew-tap/actions/runs?"
assert_contains "stuck-queued argv filters on queued status" "$argv" "status=queued"
assert_contains "stuck-queued argv server-side closed window" "$argv" "created=*.."
assert_contains "stuck-queued argv page size" "$argv" "per_page=1"
stuck_line_count="$(printf '%s\n' "$output" | grep -c . || true)"
if [ "$stuck_line_count" -ne 1 ]; then
  fail "stuck-queued single-line contract" "expected exactly one output line, got $stuck_line_count"
fi

# --- s3: a non-zero count is the detected state, not a failure:
# exit 0 (the alarm branch belongs to the caller). Asserted
# explicitly on the base case above so the contract has its own
# named line in the suite output. ---
assert_exit_code "stuck-queued non-zero count is not a failure" 0 "$code"

# --- s4: a zero count is a clean queue: exit 0, run_count=0 ---
stub_stuck_clean="$work_dir/stub_stuck_clean"
make_stub_gh "$stub_stuck_clean" "0" 0
output=$(GH="$stub_stuck_clean/gh" REPOSITORY="kubestellar/homebrew-tap" \
  "$SCRIPT" stuck-queued-count 2>&1)
code=$?
assert_exit_code "stuck-queued zero-count exit" 0 "$code"
assert_contains "stuck-queued zero-count line" "$output" "run_count=0"

# --- s5: a failed query is fatal, prints NO count line, and the
# diagnostic names the repo and the window ---
stub_stuck_dead="$work_dir/stub_stuck_dead"
make_stub_gh "$stub_stuck_dead" "gh: authentication failed" 1
output=$(GH="$stub_stuck_dead/gh" REPOSITORY="kubestellar/homebrew-tap" \
  "$SCRIPT" stuck-queued-count 2>&1)
code=$?
assert_exit_code "stuck-queued failed-query exit" 1 "$code"
assert_contains "stuck-queued failed-query diagnostic names the repo" "$output" \
  "repo=kubestellar/homebrew-tap"
assert_contains "stuck-queued failed-query diagnostic names the status filter" "$output" \
  "status=queued"
assert_not_contains "stuck-queued failed-query prints no count line" "$output" "run_count="

# --- s6: an unparsable total_count must not print as a count ---
stub_stuck_badjson="$work_dir/stub_stuck_badjson"
make_stub_gh "$stub_stuck_badjson" "null" 0
output=$(GH="$stub_stuck_badjson/gh" REPOSITORY="kubestellar/homebrew-tap" \
  "$SCRIPT" stuck-queued-count 2>&1)
code=$?
assert_exit_code "stuck-queued unparsable-total exit" 1 "$code"
assert_contains "stuck-queued unparsable-total diagnostic" "$output" "unparsable total_count"
assert_not_contains "stuck-queued unparsable-total prints no count line" "$output" "run_count="

# --- s7: a non-numeric threshold fails loudly (the LOOKBACK_HOURS
# refusal shape): a broken window computation must not read as a
# clean queue ---
output=$(GH="$stub_stuck/gh" REPOSITORY="kubestellar/homebrew-tap" \
  STUCK_THRESHOLD_HOURS="six" "$SCRIPT" stuck-queued-count 2>&1)
code=$?
assert_exit_code "stuck-queued non-numeric-threshold exit" 1 "$code"
assert_contains "stuck-queued non-numeric-threshold message" "$output" \
  "STUCK_THRESHOLD_HOURS must be a positive integer"
assert_not_contains "stuck-queued non-numeric-threshold prints no count line" "$output" "run_count="

# --- s7b: a zero threshold is refused the same way (the #1164
# contract): STUCK_THRESHOLD_HOURS=0 sends the query out as
# created=*..now with no lower bound, counting every queued run ever
# as stuck - a clean-looking number over an unmeasured window ---
output=$(GH="$stub_stuck/gh" REPOSITORY="kubestellar/homebrew-tap" \
  STUCK_THRESHOLD_HOURS=0 "$SCRIPT" stuck-queued-count 2>&1)
code=$?
assert_exit_code "stuck-queued zero-threshold exit" 1 "$code"
assert_contains "stuck-queued zero-threshold message" "$output" \
  "STUCK_THRESHOLD_HOURS must be a positive integer"
assert_not_contains "stuck-queued zero-threshold prints no count line" "$output" "run_count="

# --- s8: missing REPOSITORY is the required-env-var refusal ---
output=$(GH="$stub_stuck/gh" "$SCRIPT" stuck-queued-count 2>&1)
code=$?
assert_exit_code "stuck-queued missing-env exit" 1 "$code"
assert_contains "stuck-queued missing-env message" "$output" \
  "missing required env var REPOSITORY"

# --- s9: the threshold override reaches the query (the default is
# 6h); a threshold of 48h must move the created= window earlier ---
stub_stuck_win="$work_dir/stub_stuck_win"
make_stub_gh "$stub_stuck_win" "0" 0
output=$(GH="$stub_stuck_win/gh" REPOSITORY="kubestellar/homebrew-tap" \
  STUCK_THRESHOLD_HOURS=48 "$SCRIPT" stuck-queued-count 2>&1)
code=$?
assert_exit_code "stuck-queued threshold-override exit" 0 "$code"
assert_contains "stuck-queued threshold override reaches the query" \
  "$(cat "$stub_stuck_win/gh.argv")" "created=*.."
win_default="$(sed -n 's/.*created=\*\.\.\([^ ]*\).*/\1/p' "$stub_stuck/gh.argv")"
win_overridden="$(sed -n 's/.*created=\*\.\.\([^ ]*\).*/\1/p' "$stub_stuck_win/gh.argv")"
if [ -z "$win_default" ] || [ -z "$win_overridden" ] || [ "$win_default" = "$win_overridden" ]; then
  fail "stuck-queued threshold override changes the window" \
    "STUCK_THRESHOLD_HOURS=48 must move the created=*.. window (default 6h); read default=$win_default overridden=$win_overridden"
fi

# --- s10: a gh that succeeds while warning on stderr keeps the
# single-line stdout contract (the #1538 review shape): the count line
# stays exactly one line on stdout and the warning passes through to
# stderr, so a capture that merged the streams cannot read the
# multi-line value as an unparsable total and red a healthy queue. ---
stub_stuck_warn="$work_dir/stub_stuck_warn"
mkdir -p "$stub_stuck_warn"
cat > "$stub_stuck_warn/gh" <<STUB
#!/usr/bin/env bash
printf '%s\n' "\$*" > "$stub_stuck_warn/gh.argv"
if [ "\$1" != "api" ]; then
  echo "unexpected gh invocation: \$*" >&2
  exit 99
fi
echo "gh: warning: rate limit approaching" >&2
printf '%s' "2"
exit 0
STUB
chmod +x "$stub_stuck_warn/gh"
output=$(GH="$stub_stuck_warn/gh" REPOSITORY="kubestellar/homebrew-tap" \
  "$SCRIPT" stuck-queued-count 2>&1)
code=$?
assert_exit_code "stuck-queued warn-on-stderr exit" 0 "$code"
assert_contains "stuck-queued warn-on-stderr count line" "$output" "run_count=2"
assert_contains "stuck-queued warn-on-stderr warning passes through" "$output" \
  "gh: warning: rate limit approaching"
assert_not_contains "stuck-queued warn-on-stderr no unparsable diagnostic" "$output" \
  "unparsable total_count"
stdout_only=$(GH="$stub_stuck_warn/gh" REPOSITORY="kubestellar/homebrew-tap" \
  "$SCRIPT" stuck-queued-count 2>/dev/null)
code=$?
assert_exit_code "stuck-queued warn-on-stderr stdout-only exit" 0 "$code"
if [ "$stdout_only" != "run_count=2" ]; then
  fail "stuck-queued warn-on-stderr stdout is exactly the count line" \
    "expected 'run_count=2' on stdout alone, got '$stdout_only'"
fi

finish "stuck"
