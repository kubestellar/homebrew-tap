#!/usr/bin/env bash
# test_workflow_failure_notify_canary_summary.sh — regression tests for the
# `canary-summary` mode of scripts/workflow_failure_notify.sh.
#
# .github/workflows/alert-canary.yml is the watchdog for
# scheduled-workflow-failure-issue.yml (itself the alert for eight watched
# workflows), so a green canary run is the *normal* case: ~365 runs a
# year, each one leaving behind only the Actions step name and a free-text
# `echo "Alert workflow runs since ...: $COUNT"` line. The canary is also
# the last scheduled workflow in this repository that runs repo scripts
# but emits no structured `*_SUMMARY:` record: brew-ci.yml emits
# BREW_CI_SUMMARY/BREW_TAP_SETUP_SUMMARY/BREW_UNTAP_SELF_SUMMARY/
# BREW_INSTALL_SMOKE_SUMMARY/BREW_TEST_INSTALLED_SUMMARY, fuzz.yml emits
# FUZZ_SUMMARY, validate-formulae.yml emits VALIDATE_FORMULAE_SUMMARY/
# UNITTEST_SUMMARY/COVERAGE_GATE_SUMMARY/RUN_SHELL_TESTS_SUMMARY/
# SHELL_COVERAGE_SUMMARY/JSCPD_RATCHET_SUMMARY, actionlint.yml emits
# ACTIONLINT_SUMMARY, and startup-failure-patrol.yml gained its
# PATROL_SUMMARY record (#839 script half, #855 wiring). This mode is the
# script half of the canary's matching record, the same two-half shape
# the patrol's record took.
#
# The record distinguishes the three outcomes the canary's job log alone
# cannot tell apart:
#   1. `pass` — query succeeded, the alert workflow ran in the window
#      (the ~daily normal case; today the only trace is the free-text
#      echo);
#   2. `stale` — query succeeded, zero runs: the canary's alarm
#      condition, i.e. the detected state, not a canary failure (the
#      patrol's `burst` status carries the same detected-not-failed
#      meaning);
#   3. `query_error` — the canary-run-count query itself failed (exit 1
#      from that mode); run_count is the literal `unknown`, never a
#      clean zero, and this mode exits 1 so an `if: always()` step
#      surfaces the failure through the job conclusion.
#
# Guards:
#   1. a clean window prints exactly one `CANARY_SUMMARY:` line with the
#      fixed key order (status,run_count,window_hours,action) — the
#      grep-marker contract every sibling `*_SUMMARY:` line keeps;
#   2. the detected (stale) outcome records run_count 0 and the alarm
#      action, still exit 0 (detected, not failed);
#   3. query_error records run_count `unknown` and exits 1 — a dead
#      query must not read as a clean window;
#   4. an unexpected status value also exits 1 (same guard the mode's
#      exit contract documents);
#   5. the WINDOW_HOURS override is carried through (the workflow passes
#      the window it measured, so the record states its own window);
#   6. the $GITHUB_STEP_SUMMARY table is appended when that variable is
#      set (the shared lib_emit_summary.sh behaviour every sibling
#      record relies on), and nothing is written when it is unset;
#   7. missing REPOSITORY, ALERT_FILE, CANARY_STATUS or RUN_COUNT fails
#      fast with exit 1 and a "missing required env var" message;
#   8. the other modes' stdout never gains a `CANARY_SUMMARY:` line
#      (canary-run-count must stay exactly one `run_count=<N>` line —
#      the workflow captures it in a command substitution — and
#      canary-body must stay the single-line alarm body);
#   9. the unknown-mode error message now lists canary-summary.
#
# Usage: scripts/test_workflow_failure_notify_canary_summary.sh
# Exit status: 0 if all assertions pass, 1 otherwise.
# shellcheck disable=SC2016  # literal backtick/markdown strings in single quotes

set -uo pipefail

# shellcheck source=scripts/test_lib.sh
source "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/test_lib.sh"

REPO_ROOT="$(repo_root)"
SCRIPT="$REPO_ROOT/scripts/workflow_failure_notify.sh"

make_work_dir

BASE_ENV=(
  REPOSITORY="kubestellar/homebrew-tap"
  ALERT_FILE="scheduled-workflow-failure-issue.yml"
)

# --- Case 1: clean window — one CANARY_SUMMARY line, exit 0 ---
output=$(env "${BASE_ENV[@]}" \
  CANARY_STATUS="pass" RUN_COUNT="100" CANARY_ACTION="none" \
  "$SCRIPT" canary-summary 2>&1)
code=$?
assert_exit_code "canary-summary clean exit" 0 "$code"
assert_contains "canary-summary clean line" "$output" \
  'CANARY_SUMMARY: {"status":"pass","run_count":"100","window_hours":24,"action":"none"}'
line_count=$(printf '%s\n' "$output" | wc -l | tr -d ' ')
if [ "$line_count" = "1" ]; then
  echo "OK (canary-summary clean single line)"
else
  echo "FAIL (canary-summary clean single line): got $line_count lines: $output"
  fail_count=$((fail_count + 1))
fi

# --- Case 2: stale window — run_count 0, alarm action, still exit 0 ---
# "stale" is the canary's detected state, not a failure of the canary
# itself: the record's point is that the detection is grep-able, while
# the job stays green exactly as the workflow's `exit 0`-on-alarm path
# already behaves (the alarm is the issue/comment it filed, not a red
# job; a red canary job means the canary itself broke).
output=$(env "${BASE_ENV[@]}" \
  CANARY_STATUS="stale" RUN_COUNT="0" CANARY_ACTION="issue" \
  "$SCRIPT" canary-summary 2>&1)
code=$?
assert_exit_code "canary-summary stale exit" 0 "$code"
assert_contains "canary-summary stale line" "$output" \
  'CANARY_SUMMARY: {"status":"stale","run_count":"0","window_hours":24,"action":"issue"}'

output=$(env "${BASE_ENV[@]}" \
  CANARY_STATUS="stale" RUN_COUNT="0" CANARY_ACTION="comment" \
  "$SCRIPT" canary-summary 2>&1)
code=$?
assert_exit_code "canary-summary stale-comment exit" 0 "$code"
assert_contains "canary-summary stale-comment line" "$output" \
  '"action":"comment"'

# --- Case 3: query_error — run_count unknown, exit 1 ---
output=$(env "${BASE_ENV[@]}" \
  CANARY_STATUS="query_error" RUN_COUNT="unknown" CANARY_ACTION="skipped" \
  "$SCRIPT" canary-summary 2>&1)
code=$?
assert_exit_code "canary-summary query-error exit" 1 "$code"
assert_contains "canary-summary query-error line" "$output" \
  'CANARY_SUMMARY: {"status":"query_error","run_count":"unknown","window_hours":24,"action":"skipped"}'

# --- Case 4: unexpected status value — exit 1 ---
output=$(env "${BASE_ENV[@]}" \
  CANARY_STATUS="bogus" RUN_COUNT="1" \
  "$SCRIPT" canary-summary 2>&1)
code=$?
assert_exit_code "canary-summary bogus-status exit" 1 "$code"
assert_contains "canary-summary bogus-status line" "$output" \
  'CANARY_SUMMARY: {"status":"bogus"'

# --- Case 5: WINDOW_HOURS override carried through ---
output=$(env "${BASE_ENV[@]}" \
  CANARY_STATUS="pass" RUN_COUNT="5" WINDOW_HOURS="48" \
  "$SCRIPT" canary-summary 2>&1)
code=$?
assert_exit_code "canary-summary window-override exit" 0 "$code"
assert_contains "canary-summary window carried" "$output" \
  '"window_hours":48'

# --- Case 6: $GITHUB_STEP_SUMMARY table appended when set ---
summary_file="$work_dir/step-summary.md"
: > "$summary_file"
env "${BASE_ENV[@]}" \
  CANARY_STATUS="pass" RUN_COUNT="100" CANARY_ACTION="none" \
  GITHUB_STEP_SUMMARY="$summary_file" \
  "$SCRIPT" canary-summary > /dev/null 2>&1
code=$?
assert_exit_code "canary-summary step-summary exit" 0 "$code"
step_summary="$(cat "$summary_file")"
assert_contains "canary-summary step-summary heading" "$step_summary" \
  "### Canary summary"
assert_contains "canary-summary step-summary status cell" "$step_summary" \
  "✅ pass"
assert_contains "canary-summary step-summary keys row" "$step_summary" \
  "| Status | Run count | Window hours | Action |"
# A failing status gets the ❌ icon, matching the shared table contract.
: > "$summary_file"
env "${BASE_ENV[@]}" \
  CANARY_STATUS="query_error" RUN_COUNT="unknown" CANARY_ACTION="skipped" \
  GITHUB_STEP_SUMMARY="$summary_file" \
  "$SCRIPT" canary-summary > /dev/null 2>&1
step_summary="$(cat "$summary_file")"
assert_contains "canary-summary step-summary error icon" "$step_summary" \
  "❌ query_error"

# --- Case 7: missing required env vars ---
for missing in REPOSITORY ALERT_FILE CANARY_STATUS RUN_COUNT; do
  env_args=()
  for pair in "${BASE_ENV[@]}" \
    CANARY_STATUS="pass" RUN_COUNT="0"; do
    key="${pair%%=*}"
    if [ "$key" = "$missing" ]; then
      continue
    fi
    env_args+=("$pair")
  done
  output=$(env "${env_args[@]}" "$SCRIPT" canary-summary 2>&1)
  code=$?
  assert_exit_code "missing $missing exit" 1 "$code"
  assert_contains "missing $missing message" "$output" \
    "missing required env var $missing"
done

# --- Case 8: no-leak guard — the other modes' stdout never gains a
# CANARY_SUMMARY line ---
# canary-run-count's stdout is captured by the workflow in a command
# substitution, and canary-body's stdout becomes the alarm issue body;
# a stray summary line in either would corrupt both consumers.
stub="$work_dir/stub-gh"
mkdir -p "$stub"
cat > "$stub/gh" <<STUB
#!/usr/bin/env bash
if [ "\$1" = "run" ] && [ "\$2" = "list" ]; then
  printf '3'
  exit 0
fi
echo "unexpected gh invocation: \$*" >&2
exit 99
STUB
chmod +x "$stub/gh"

output=$(env GH="$stub/gh" "${BASE_ENV[@]}" \
  WINDOW_HOURS="24" "$SCRIPT" canary-run-count 2>/dev/null)
code=$?
assert_exit_code "no-leak canary-run-count exit" 0 "$code"
assert_not_contains "no-leak canary-run-count" "$output" "CANARY_SUMMARY"

output=$(env ALERT_FILE="scheduled-workflow-failure-issue.yml" \
  REPOSITORY="kubestellar/homebrew-tap" \
  GITHUB_SERVER_URL="https://github.com" \
  GITHUB_RUN_ID="123456789" \
  "$SCRIPT" canary-body 2>/dev/null)
code=$?
assert_exit_code "no-leak canary-body exit" 0 "$code"
assert_not_contains "no-leak canary-body" "$output" "CANARY_SUMMARY"

# --- Case 9: unknown-mode error message lists canary-summary ---
output=$("$SCRIPT" not-a-real-mode 2>&1)
code=$?
assert_exit_code "unknown mode still exits 1" 1 "$code"
assert_contains "unknown mode message lists canary-summary" "$output" \
  'canary-summary'

if [ "$fail_count" -gt 0 ]; then
  echo "$fail_count assertion(s) failed"
  exit 1
fi
echo "All workflow_failure_notify.sh canary-summary assertions passed"
