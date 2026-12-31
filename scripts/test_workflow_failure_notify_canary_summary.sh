#!/usr/bin/env bash
# test_workflow_failure_notify_canary_summary.sh — regression tests for the
# `canary-summary` mode of scripts/workflow_failure_notify.sh.
#
# .github/workflows/alert-canary.yml is the watchdog for
# scheduled-workflow-failure-issue.yml (itself the alert for nine watched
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
#   4. an unexpected status value also exits 1, refused by the
#      vocabulary guard BEFORE any record is emitted (issue #1220:
#      the same fail-fast contract every per-window status leg
#      carries; the exit-contract line below the emission stays as
#      the second line of defense);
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
#   9. the unknown-mode error message now lists canary-summary;
#  10. the run-wide window's own guards (issue #1220): RUN_COUNT is
#      a non-negative integer or the literal unknown, and the
#      status/count pair is coherent (pass requires a non-zero
#      count, stale exactly 0, query_error unknown) - the three
#      guard classes every per-window family already carried, which
#      the run-wide pair was the only one of the seven windows to
#      lack.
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
  'CANARY_SUMMARY: {"status":"pass","run_count":"100","patrol_liveness":"unknown","patrol_liveness_action":"unknown","weekly_fresh":"unknown","weekly_stale":"unknown","weekly_error":"unknown","alert_failure_status":"unknown","alert_failure_count":"unknown","alert_failure_startup_count":"unknown","alert_failure_action":"unknown","stuck_status":"unknown","stuck_run_count":"unknown","stuck_action":"unknown","event_caller_status":"unknown","event_caller_run_count":"unknown","event_caller_action":"unknown","stranded_check_status":"unknown","stranded_check_run_count":"unknown","stranded_check_action":"unknown","stuck_inprogress_status":"unknown","stuck_inprogress_run_count":"unknown","stuck_inprogress_action":"unknown","cancelled_failure_status":"unknown","cancelled_failure_run_count":"unknown","cancelled_failure_action":"unknown","push_dispatch_status":"unknown","push_dispatch_run_count":"unknown","push_dispatch_action":"unknown","window_hours":24,"action":"none"}'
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
  'CANARY_SUMMARY: {"status":"stale","run_count":"0","patrol_liveness":"unknown","patrol_liveness_action":"unknown","weekly_fresh":"unknown","weekly_stale":"unknown","weekly_error":"unknown","alert_failure_status":"unknown","alert_failure_count":"unknown","alert_failure_startup_count":"unknown","alert_failure_action":"unknown","stuck_status":"unknown","stuck_run_count":"unknown","stuck_action":"unknown","event_caller_status":"unknown","event_caller_run_count":"unknown","event_caller_action":"unknown","stranded_check_status":"unknown","stranded_check_run_count":"unknown","stranded_check_action":"unknown","stuck_inprogress_status":"unknown","stuck_inprogress_run_count":"unknown","stuck_inprogress_action":"unknown","cancelled_failure_status":"unknown","cancelled_failure_run_count":"unknown","cancelled_failure_action":"unknown","push_dispatch_status":"unknown","push_dispatch_run_count":"unknown","push_dispatch_action":"unknown","window_hours":24,"action":"issue"}'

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
  'CANARY_SUMMARY: {"status":"query_error","run_count":"unknown","patrol_liveness":"unknown","patrol_liveness_action":"unknown","weekly_fresh":"unknown","weekly_stale":"unknown","weekly_error":"unknown","alert_failure_status":"unknown","alert_failure_count":"unknown","alert_failure_startup_count":"unknown","alert_failure_action":"unknown","stuck_status":"unknown","stuck_run_count":"unknown","stuck_action":"unknown","event_caller_status":"unknown","event_caller_run_count":"unknown","event_caller_action":"unknown","stranded_check_status":"unknown","stranded_check_run_count":"unknown","stranded_check_action":"unknown","stuck_inprogress_status":"unknown","stuck_inprogress_run_count":"unknown","stuck_inprogress_action":"unknown","cancelled_failure_status":"unknown","cancelled_failure_run_count":"unknown","cancelled_failure_action":"unknown","push_dispatch_status":"unknown","push_dispatch_run_count":"unknown","push_dispatch_action":"unknown","window_hours":24,"action":"skipped"}'

# --- Case 4: unexpected status value — exit 1, no record (issue #1220) ---
# The vocabulary guard lands before the emission, so a bogus status
# is refused fail-fast like every per-window status leg; the record
# this case used to pin (a CANARY_SUMMARY line carrying
# "status":"bogus") was the emit-then-exit shape the guard replaces,
# and the exit-contract line below the emission keeps the same exit
# code for any status that passes the vocabulary but is neither
# pass nor stale.
output=$(env "${BASE_ENV[@]}" \
  CANARY_STATUS="bogus" RUN_COUNT="1" \
  "$SCRIPT" canary-summary 2>&1)
code=$?
assert_exit_code "canary-summary bogus-status exit" 1 "$code"
assert_contains "canary-summary bogus-status message" "$output" \
  "CANARY_STATUS 'bogus' is not in the canary vocabulary (pass|stale|query_error)"
assert_not_contains "canary-summary bogus-status no record" "$output" \
  "CANARY_SUMMARY: {"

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
  "| Status | Run count | Patrol liveness | Patrol liveness action | Weekly fresh | Weekly stale | Weekly error | Alert failure status | Alert failure count | Alert failure startup count | Alert failure action | Stuck status | Stuck run count | Stuck action | Event caller status | Event caller run count | Event caller action | Stranded check status | Stranded check run count | Stranded check action | Stuck inprogress status | Stuck inprogress run count | Stuck inprogress action | Cancelled failure status | Cancelled failure run count | Cancelled failure action | Push dispatch status | Push dispatch run count | Push dispatch action | Window hours | Action |"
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
if [ "\$1" = "api" ]; then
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

# --- Case 10 (#978): the other three detector windows' legs default to
# the literal "unknown" — never a clean-looking value — when unbound ---
# The absent-measurement polarity the console #25737 stuck legs landed:
# an unbound leg must not read as a measured clean window, so a future
# workflow edit that drops a binding turns the record visibly unknown
# instead of silently all-clear. The pre-#978 record had NO legs for
# these windows at all; this case pins the additive default shape.
output=$(env "${BASE_ENV[@]}" \
  CANARY_STATUS="pass" RUN_COUNT="100" CANARY_ACTION="none" \
  "$SCRIPT" canary-summary 2>&1)
code=$?
assert_exit_code "canary-summary unbound-legs exit" 0 "$code"
assert_contains "canary-summary unbound-legs line" "$output" \
  'CANARY_SUMMARY: {"status":"pass","run_count":"100","patrol_liveness":"unknown","patrol_liveness_action":"unknown","weekly_fresh":"unknown","weekly_stale":"unknown","weekly_error":"unknown","alert_failure_status":"unknown","alert_failure_count":"unknown","alert_failure_startup_count":"unknown","alert_failure_action":"unknown","stuck_status":"unknown","stuck_run_count":"unknown","stuck_action":"unknown","event_caller_status":"unknown","event_caller_run_count":"unknown","event_caller_action":"unknown","stranded_check_status":"unknown","stranded_check_run_count":"unknown","stranded_check_action":"unknown","stuck_inprogress_status":"unknown","stuck_inprogress_run_count":"unknown","stuck_inprogress_action":"unknown","cancelled_failure_status":"unknown","cancelled_failure_run_count":"unknown","cancelled_failure_action":"unknown","push_dispatch_status":"unknown","push_dispatch_run_count":"unknown","push_dispatch_action":"unknown","window_hours":24,"action":"none"}'

# --- Case 11 (#978): PATROL_LIVENESS is read — the dead hand-off
# regression ---
# alert-canary.yml's summary step has bound PATROL_LIVENESS since #972
# landed; before #978 the mode never read it (verified live: the record
# was identical with and without it). This case fails if the binding
# ever becomes a dead hand-off again.
output=$(env "${BASE_ENV[@]}" \
  CANARY_STATUS="pass" RUN_COUNT="100" PATROL_LIVENESS="success" \
  "$SCRIPT" canary-summary 2>&1)
code=$?
assert_exit_code "canary-summary patrol-liveness read exit" 0 "$code"
assert_contains "canary-summary patrol-liveness carried" "$output" \
  '"patrol_liveness":"success"'
# A failed patrol-liveness step is that step's detected state (the alarm
# it filed), not a canary-record error: the record carries it and exits 0.
output=$(env "${BASE_ENV[@]}" \
  CANARY_STATUS="pass" RUN_COUNT="100" PATROL_LIVENESS="failure" \
  "$SCRIPT" canary-summary 2>&1)
code=$?
assert_exit_code "canary-summary patrol-liveness failure exit" 0 "$code"
assert_contains "canary-summary patrol-liveness failure carried" "$output" \
  '"patrol_liveness":"failure"'
# An out-of-vocabulary value fails fast instead of emitting a plausible
# line (the require-style guard contract).
output=$(env "${BASE_ENV[@]}" \
  CANARY_STATUS="pass" RUN_COUNT="100" PATROL_LIVENESS="bogus" \
  "$SCRIPT" canary-summary 2>&1)
code=$?
assert_exit_code "canary-summary patrol-liveness bogus exit" 1 "$code"
assert_contains "canary-summary patrol-liveness bogus message" "$output" \
  "PATROL_LIVENESS 'bogus' is not in the step-outcome vocabulary"

# --- Case 12 (#978): the weekly tallies carry, and a dead weekly query
# reds the record ---
# The weekly-liveness step's loop resolves four verdicts; the record
# carries the tallies. WEEKLY_ERROR non-zero is the loop's dead-query
# count: the summary step must not wash the weekly step's red out (the
# if: always() rule the CANARY_STATUS query_error arm already carries).
output=$(env "${BASE_ENV[@]}" \
  CANARY_STATUS="pass" RUN_COUNT="100" \
  WEEKLY_FRESH="4" WEEKLY_STALE="0" WEEKLY_ERROR="0" \
  "$SCRIPT" canary-summary 2>&1)
code=$?
assert_exit_code "canary-summary weekly clean exit" 0 "$code"
assert_contains "canary-summary weekly clean line" "$output" \
  '"weekly_fresh":"4","weekly_stale":"0","weekly_error":"0"'
# A detected stale verdict is the alarm state (the step filed it); the
# record marks it at info level and exits 0, the detected-not-failed
# polarity.
output=$(env "${BASE_ENV[@]}" \
  CANARY_STATUS="pass" RUN_COUNT="100" \
  WEEKLY_FRESH="3" WEEKLY_STALE="1" WEEKLY_ERROR="0" \
  "$SCRIPT" canary-summary 2>&1)
code=$?
assert_exit_code "canary-summary weekly stale-detected exit" 0 "$code"
assert_contains "canary-summary weekly stale-detected line" "$output" \
  '"weekly_stale":"1"'
# A dead weekly query reds the record's step.
output=$(env "${BASE_ENV[@]}" \
  CANARY_STATUS="pass" RUN_COUNT="100" \
  WEEKLY_FRESH="2" WEEKLY_STALE="1" WEEKLY_ERROR="1" \
  "$SCRIPT" canary-summary 2>&1)
code=$?
assert_exit_code "canary-summary weekly dead-query exit" 1 "$code"
assert_contains "canary-summary weekly dead-query line" "$output" \
  '"weekly_error":"1"'
# A non-integer tally fails fast instead of emitting a record that
# parses as a number.
output=$(env "${BASE_ENV[@]}" \
  CANARY_STATUS="pass" RUN_COUNT="100" WEEKLY_FRESH="abc" \
  "$SCRIPT" canary-summary 2>&1)
code=$?
assert_exit_code "canary-summary weekly bogus tally exit" 1 "$code"
assert_contains "canary-summary weekly bogus tally message" "$output" \
  "WEEKLY_FRESH must be a non-negative integer or 'unknown'"

# --- Case 13 (#978): the stuck legs carry, the console #25737 shape ---
output=$(env "${BASE_ENV[@]}" \
  CANARY_STATUS="pass" RUN_COUNT="100" \
  STUCK_STATUS="clean" STUCK_RUN_COUNT="0" \
  "$SCRIPT" canary-summary 2>&1)
code=$?
assert_exit_code "canary-summary stuck clean exit" 0 "$code"
assert_contains "canary-summary stuck clean line" "$output" \
  '"stuck_status":"clean","stuck_run_count":"0"'
# A detected stuck window is the alarm state (the stuck step filed it
# and exits 1 itself); the record marks it at info level and exits 0.
output=$(env "${BASE_ENV[@]}" \
  CANARY_STATUS="pass" RUN_COUNT="100" \
  STUCK_STATUS="stuck" STUCK_RUN_COUNT="35" \
  "$SCRIPT" canary-summary 2>&1)
code=$?
assert_exit_code "canary-summary stuck detected exit" 0 "$code"
assert_contains "canary-summary stuck detected line" "$output" \
  '"stuck_status":"stuck","stuck_run_count":"35"'
# A dead stuck query reds the record's step.
output=$(env "${BASE_ENV[@]}" \
  CANARY_STATUS="pass" RUN_COUNT="100" \
  STUCK_STATUS="query_error" STUCK_RUN_COUNT="unknown" \
  "$SCRIPT" canary-summary 2>&1)
code=$?
assert_exit_code "canary-summary stuck dead-query exit" 1 "$code"
assert_contains "canary-summary stuck dead-query line" "$output" \
  '"stuck_status":"query_error"'
# Incoherent bindings fail fast: clean-with-a-count and stuck-with-zero
# must not emit a record a parser could act on.
output=$(env "${BASE_ENV[@]}" \
  CANARY_STATUS="pass" RUN_COUNT="100" \
  STUCK_STATUS="clean" STUCK_RUN_COUNT="5" \
  "$SCRIPT" canary-summary 2>&1)
code=$?
assert_exit_code "canary-summary stuck incoherent clean exit" 1 "$code"
assert_contains "canary-summary stuck incoherent clean message" "$output" \
  "STUCK_STATUS 'clean' with STUCK_RUN_COUNT '5'"
output=$(env "${BASE_ENV[@]}" \
  CANARY_STATUS="pass" RUN_COUNT="100" \
  STUCK_STATUS="stuck" STUCK_RUN_COUNT="0" \
  "$SCRIPT" canary-summary 2>&1)
code=$?
assert_exit_code "canary-summary stuck incoherent stuck exit" 1 "$code"
assert_contains "canary-summary stuck incoherent stuck message" "$output" \
  "STUCK_STATUS 'stuck' with STUCK_RUN_COUNT '0'"
# An out-of-vocabulary stuck status fails fast.
output=$(env "${BASE_ENV[@]}" \
  CANARY_STATUS="pass" RUN_COUNT="100" STUCK_STATUS="bogus" \
  "$SCRIPT" canary-summary 2>&1)
code=$?
assert_exit_code "canary-summary stuck bogus exit" 1 "$code"
assert_contains "canary-summary stuck bogus message" "$output" \
  "STUCK_STATUS 'bogus' is not in the stuck vocabulary"

# --- Case 14 (#978): the fully-bound record, all four windows ---
# The record's point: one line carries every window the run measured,
# in the order the workflow's steps measure them (alert-liveness,
# patrol-liveness, weekly, stuck), so a detected window on any leg is
# grep-able in the one line a log pipeline can find.
output=$(env "${BASE_ENV[@]}" \
  CANARY_STATUS="pass" RUN_COUNT="153" CANARY_ACTION="none" \
  PATROL_LIVENESS="success" \
  WEEKLY_FRESH="4" WEEKLY_STALE="0" WEEKLY_ERROR="0" \
  STUCK_STATUS="clean" STUCK_RUN_COUNT="0" \
  "$SCRIPT" canary-summary 2>&1)
code=$?
assert_exit_code "canary-summary all-legs exit" 0 "$code"
assert_contains "canary-summary all-legs line" "$output" \
  'CANARY_SUMMARY: {"status":"pass","run_count":"153","patrol_liveness":"success","patrol_liveness_action":"unknown","weekly_fresh":"4","weekly_stale":"0","weekly_error":"0","alert_failure_status":"unknown","alert_failure_count":"unknown","alert_failure_startup_count":"unknown","alert_failure_action":"unknown","stuck_status":"clean","stuck_run_count":"0","stuck_action":"unknown","event_caller_status":"unknown","event_caller_run_count":"unknown","event_caller_action":"unknown","stranded_check_status":"unknown","stranded_check_run_count":"unknown","stranded_check_action":"unknown","stuck_inprogress_status":"unknown","stuck_inprogress_run_count":"unknown","stuck_inprogress_action":"unknown","cancelled_failure_status":"unknown","cancelled_failure_run_count":"unknown","cancelled_failure_action":"unknown","push_dispatch_status":"unknown","push_dispatch_run_count":"unknown","push_dispatch_action":"unknown","window_hours":24,"action":"none"}'

# --- Case 15 (#978): the step-summary table gains the new rows ---
summary_file="$work_dir/step-summary-legs.md"
: > "$summary_file"
env "${BASE_ENV[@]}" \
  CANARY_STATUS="pass" RUN_COUNT="100" CANARY_ACTION="none" \
  PATROL_LIVENESS="success" \
  WEEKLY_FRESH="4" WEEKLY_STALE="0" WEEKLY_ERROR="0" \
  STUCK_STATUS="clean" STUCK_RUN_COUNT="0" \
  GITHUB_STEP_SUMMARY="$summary_file" \
  "$SCRIPT" canary-summary > /dev/null 2>&1
code=$?
assert_exit_code "canary-summary step-summary legs exit" 0 "$code"
step_summary="$(cat "$summary_file")"
assert_contains "canary-summary step-summary legs keys row" "$step_summary" \
  "| Status | Run count | Patrol liveness | Patrol liveness action | Weekly fresh | Weekly stale | Weekly error | Alert failure status | Alert failure count | Alert failure startup count | Alert failure action | Stuck status | Stuck run count | Stuck action | Event caller status | Event caller run count | Event caller action | Stranded check status | Stranded check run count | Stranded check action | Stuck inprogress status | Stuck inprogress run count | Stuck inprogress action | Cancelled failure status | Cancelled failure run count | Cancelled failure action | Push dispatch status | Push dispatch run count | Push dispatch action | Window hours | Action |"
assert_contains "canary-summary step-summary legs patrol cell" "$step_summary" \
  "| success | unknown |"
assert_contains "canary-summary step-summary legs stuck cell" "$step_summary" \
  "| clean | 0 | unknown | unknown | unknown | unknown | unknown | unknown | unknown | unknown | unknown | unknown | unknown | unknown | unknown | unknown | unknown | unknown | 24 | none |"

# --- Case 16 (the stuck action leg, the console #25766 class): the
# record says what the stuck arm DID, not only what it measured ---
# The run-wide CANARY_ACTION cannot carry this: no workflow expression
# derives it from the stuck step's filing branches, so a stuck run that
# comments on its tracker records action "unknown" today. The new leg
# defaults to the literal "unknown" - never "none" - so the absent
# binding surfaces, the same polarity every measurement leg carries.
# --- 16a: the absent binding reads unknown, never none ---
output=$(env "${BASE_ENV[@]}" \
  CANARY_STATUS="pass" RUN_COUNT="100" \
  "$SCRIPT" canary-summary 2>&1)
code=$?
assert_exit_code "canary-summary stuck-action absent exit" 0 "$code"
assert_contains "canary-summary stuck-action absent line" "$output" \
  '"stuck_run_count":"unknown","stuck_action":"unknown"'
# --- 16b: a measured clean window records the did-nothing ---
output=$(env "${BASE_ENV[@]}" \
  CANARY_STATUS="pass" RUN_COUNT="100" \
  STUCK_STATUS="clean" STUCK_RUN_COUNT="0" STUCK_ACTION="none" \
  "$SCRIPT" canary-summary 2>&1)
code=$?
assert_exit_code "canary-summary stuck-action clean exit" 0 "$code"
assert_contains "canary-summary stuck-action clean line" "$output" \
  '"stuck_status":"clean","stuck_run_count":"0","stuck_action":"none"'
# --- 16c: the filing arms record their action ---
output=$(env "${BASE_ENV[@]}" \
  CANARY_STATUS="pass" RUN_COUNT="100" \
  STUCK_STATUS="stuck" STUCK_RUN_COUNT="35" STUCK_ACTION="comment" \
  "$SCRIPT" canary-summary 2>&1)
code=$?
assert_exit_code "canary-summary stuck-action comment exit" 0 "$code"
assert_contains "canary-summary stuck-action comment line" "$output" \
  '"stuck_status":"stuck","stuck_run_count":"35","stuck_action":"comment"'
output=$(env "${BASE_ENV[@]}" \
  CANARY_STATUS="pass" RUN_COUNT="100" \
  STUCK_STATUS="stuck" STUCK_RUN_COUNT="35" STUCK_ACTION="issue" \
  "$SCRIPT" canary-summary 2>&1)
code=$?
assert_exit_code "canary-summary stuck-action issue exit" 0 "$code"
assert_contains "canary-summary stuck-action issue line" "$output" \
  '"stuck_action":"issue"'
# --- 16d: an out-of-vocabulary value fails fast, no record emitted ---
output=$(env "${BASE_ENV[@]}" \
  CANARY_STATUS="pass" RUN_COUNT="100" STUCK_ACTION="cancel_clean" \
  "$SCRIPT" canary-summary 2>&1)
code=$?
assert_exit_code "canary-summary stuck-action bogus exit" 1 "$code"
assert_contains "canary-summary stuck-action bogus message" "$output" \
  "STUCK_ACTION must be one of none|issue|comment|unknown (got 'cancel_clean')"
assert_not_contains "canary-summary stuck-action bogus no record" "$output" \
  "CANARY_SUMMARY: {"
# --- 16e: status/action coherence, the broken-hand-off class ---
# A clean status with a filing action is a wiring bug: the workflow
# writes stuck_action on the exit path the measurement selected.
output=$(env "${BASE_ENV[@]}" \
  CANARY_STATUS="pass" RUN_COUNT="100" \
  STUCK_STATUS="clean" STUCK_RUN_COUNT="0" STUCK_ACTION="issue" \
  "$SCRIPT" canary-summary 2>&1)
code=$?
assert_exit_code "canary-summary stuck-action clean-issue exit" 1 "$code"
assert_contains "canary-summary stuck-action clean-issue message" "$output" \
  "a clean STUCK_STATUS requires STUCK_ACTION none (got 'issue')"
# A stuck status with a did-nothing action is the invisible-action
# shape this leg exists to prevent: refused, not recorded.
output=$(env "${BASE_ENV[@]}" \
  CANARY_STATUS="pass" RUN_COUNT="100" \
  STUCK_STATUS="stuck" STUCK_RUN_COUNT="35" STUCK_ACTION="none" \
  "$SCRIPT" canary-summary 2>&1)
code=$?
assert_exit_code "canary-summary stuck-action stuck-none exit" 1 "$code"
assert_contains "canary-summary stuck-action stuck-none message" "$output" \
  "a stuck STUCK_STATUS requires a filing STUCK_ACTION, not none (got 'none')"
# A dead query never reached a filing branch: only unknown describes it.
output=$(env "${BASE_ENV[@]}" \
  CANARY_STATUS="pass" RUN_COUNT="100" \
  STUCK_STATUS="query_error" STUCK_RUN_COUNT="unknown" STUCK_ACTION="comment" \
  "$SCRIPT" canary-summary 2>&1)
code=$?
assert_exit_code "canary-summary stuck-action query-error-comment exit" 1 "$code"
assert_contains "canary-summary stuck-action query-error-comment message" "$output" \
  "a query_error STUCK_STATUS requires the STUCK_ACTION literal unknown (got 'comment')"
# An unknown status keeps any action (the unbound-measurement case).
output=$(env "${BASE_ENV[@]}" \
  CANARY_STATUS="pass" RUN_COUNT="100" STUCK_ACTION="comment" \
  "$SCRIPT" canary-summary 2>&1)
code=$?
assert_exit_code "canary-summary stuck-action unknown-status exit" 0 "$code"
assert_contains "canary-summary stuck-action unknown-status line" "$output" \
  '"stuck_status":"unknown","stuck_run_count":"unknown","stuck_action":"comment"'
# --- 16f: the fully-bound record, all four windows plus the action ---
output=$(env "${BASE_ENV[@]}" \
  CANARY_STATUS="pass" RUN_COUNT="153" CANARY_ACTION="none" \
  PATROL_LIVENESS="success" \
  WEEKLY_FRESH="4" WEEKLY_STALE="0" WEEKLY_ERROR="0" \
  STUCK_STATUS="stuck" STUCK_RUN_COUNT="2" STUCK_ACTION="comment" \
  "$SCRIPT" canary-summary 2>&1)
code=$?
assert_exit_code "canary-summary all-legs-plus-action exit" 0 "$code"
assert_contains "canary-summary all-legs-plus-action line" "$output" \
  'CANARY_SUMMARY: {"status":"pass","run_count":"153","patrol_liveness":"success","patrol_liveness_action":"unknown","weekly_fresh":"4","weekly_stale":"0","weekly_error":"0","alert_failure_status":"unknown","alert_failure_count":"unknown","alert_failure_startup_count":"unknown","alert_failure_action":"unknown","stuck_status":"stuck","stuck_run_count":"2","stuck_action":"comment","event_caller_status":"unknown","event_caller_run_count":"unknown","event_caller_action":"unknown","stranded_check_status":"unknown","stranded_check_run_count":"unknown","stranded_check_action":"unknown","stuck_inprogress_status":"unknown","stuck_inprogress_run_count":"unknown","stuck_inprogress_action":"unknown","cancelled_failure_status":"unknown","cancelled_failure_run_count":"unknown","cancelled_failure_action":"unknown","push_dispatch_status":"unknown","push_dispatch_run_count":"unknown","push_dispatch_action":"unknown","window_hours":24,"action":"none"}'

# --- Case 17 (the run-wide action leg's guards, issue #1028, the #1019
# remainder): the CANARY_ACTION env has been in the mode's contract
# since #839 but carried no vocabulary guard and no status/action
# coherence check - a typo'd or incoherent binding would be emitted
# verbatim into the record as a plausible-looking value, exactly the
# caller-bug class the STUCK_ACTION guard (case 16d) refuses. The
# workflow half (the summary step's CANARY_ACTION binding plus the
# alert-liveness step's action= writes) is specced in issue #1028 for a
# workflows-capable lane; these guards land first so the binding that
# half will supply is already held to the vocabulary.
# --- 17a: the vocabulary refusal, no record emitted ---
output=$(env "${BASE_ENV[@]}" \
  CANARY_STATUS="pass" RUN_COUNT="100" CANARY_ACTION="coment" \
  "$SCRIPT" canary-summary 2>&1)
code=$?
assert_exit_code "canary-summary runwide-action bogus exit" 1 "$code"
assert_contains "canary-summary runwide-action bogus message" "$output" \
  "CANARY_ACTION must be one of none|issue|comment|skipped|unknown (got 'coment')"
assert_not_contains "canary-summary runwide-action bogus no record" "$output" \
  'CANARY_SUMMARY:'
# --- 17b: status/action coherence, the broken-hand-off class ---
# A pass status with a filing action is a wiring bug: the alert-liveness
# step writes the action on the exit path its window selected, and a
# pass window never reaches a filing branch.
output=$(env "${BASE_ENV[@]}" \
  CANARY_STATUS="pass" RUN_COUNT="100" CANARY_ACTION="issue" \
  "$SCRIPT" canary-summary 2>&1)
code=$?
assert_exit_code "canary-summary runwide-action pass-issue exit" 1 "$code"
assert_contains "canary-summary runwide-action pass-issue message" "$output" \
  "a pass CANARY_STATUS requires CANARY_ACTION none or skipped (got 'issue')"
# A stale status with a did-nothing action is the invisible-action shape:
# the canary that measured a dead alert window and filed nothing is what
# the leg exists to make visible. Refused, not recorded.
output=$(env "${BASE_ENV[@]}" \
  CANARY_STATUS="stale" RUN_COUNT="0" CANARY_ACTION="none" \
  "$SCRIPT" canary-summary 2>&1)
code=$?
assert_exit_code "canary-summary runwide-action stale-none exit" 1 "$code"
assert_contains "canary-summary runwide-action stale-none message" "$output" \
  "a stale CANARY_STATUS requires a filing CANARY_ACTION, not none (got 'none')"
# A query_error status never reached a filing branch: only none/skipped/
# unknown describe it (the alarm steps were skipped or never ran).
output=$(env "${BASE_ENV[@]}" \
  CANARY_STATUS="query_error" RUN_COUNT="unknown" CANARY_ACTION="comment" \
  "$SCRIPT" canary-summary 2>&1)
code=$?
assert_exit_code "canary-summary runwide-action query-error-comment exit" 1 "$code"
assert_contains "canary-summary runwide-action query-error-comment message" "$output" \
  "a query_error CANARY_STATUS requires CANARY_ACTION none, skipped or unknown (got 'comment')"
# The measured pass arms the workflow half will write: none and skipped
# both record (skipped is the alarm-steps-skipped-after-query-error
# state the mode's contract documents - one member wider than the stuck
# vocabulary, which has no skipped because the stuck arm has no
# query-then-skip shape).
output=$(env "${BASE_ENV[@]}" \
  CANARY_STATUS="pass" RUN_COUNT="100" CANARY_ACTION="skipped" \
  "$SCRIPT" canary-summary 2>&1)
code=$?
assert_exit_code "canary-summary runwide-action pass-skipped exit" 0 "$code"
assert_contains "canary-summary runwide-action pass-skipped line" "$output" \
  '"window_hours":24,"action":"skipped"'
# An unknown action keeps every status (the unbound state is not a
# measured did-nothing): today's every-run state, safe until the
# workflow half lands.
output=$(env "${BASE_ENV[@]}" \
  CANARY_STATUS="stale" RUN_COUNT="0" \
  "$SCRIPT" canary-summary 2>&1)
code=$?
assert_exit_code "canary-summary runwide-action unknown exit" 0 "$code"
assert_contains "canary-summary runwide-action unknown line" "$output" \
  '"window_hours":24,"action":"unknown"'

# --- Case 17b (issue #1220): the run-wide window's own vocabulary,
# count and status/count coherence guards - the same three guard
# classes every per-window leg family carries, which the run-wide
# pair (CANARY_STATUS/RUN_COUNT) was the only one of the seven
# windows to lack. The wired pairs stay coherent on every path
# (pass/N, stale/0, query_error/unknown), so these cases pin the
# refused shapes only: a typo'd status, a count that is neither an
# integer nor unknown, and the three crossed pairs.
# --- 17b-a: a non-integer count fails fast ---
output=$(env "${BASE_ENV[@]}" \
  CANARY_STATUS="pass" RUN_COUNT="banana" CANARY_ACTION="none" \
  "$SCRIPT" canary-summary 2>&1)
code=$?
assert_exit_code "canary-summary runwide-count non-integer exit" 1 "$code"
assert_contains "canary-summary runwide-count non-integer message" "$output" \
  "RUN_COUNT must be a non-negative integer or 'unknown', got 'banana'"
assert_not_contains "canary-summary runwide-count non-integer no record" "$output" \
  "CANARY_SUMMARY: {"
# --- 17b-b: an empty count (a dropped || 'unknown' fallback in the
# workflow binding) is not a count either ---
output=$(env "${BASE_ENV[@]}" \
  CANARY_STATUS="pass" RUN_COUNT="" CANARY_ACTION="none" \
  "$SCRIPT" canary-summary 2>&1)
code=$?
assert_exit_code "canary-summary runwide-count empty exit" 1 "$code"
assert_contains "canary-summary runwide-count empty message" "$output" \
  "missing required env var RUN_COUNT"
# --- 17b-c: a stale window with a non-zero count is a crossed pair ---
output=$(env "${BASE_ENV[@]}" \
  CANARY_STATUS="stale" RUN_COUNT="42" CANARY_ACTION="issue" \
  "$SCRIPT" canary-summary 2>&1)
code=$?
assert_exit_code "canary-summary runwide-coherence stale-count exit" 1 "$code"
assert_contains "canary-summary runwide-coherence stale-count message" "$output" \
  "a stale CANARY_STATUS with RUN_COUNT '42' (expected 0) would emit an incoherent record"
assert_not_contains "canary-summary runwide-coherence stale-count no record" "$output" \
  "CANARY_SUMMARY: {"
# --- 17b-d: a pass window with a zero count is the same class ---
output=$(env "${BASE_ENV[@]}" \
  CANARY_STATUS="pass" RUN_COUNT="0" CANARY_ACTION="none" \
  "$SCRIPT" canary-summary 2>&1)
code=$?
assert_exit_code "canary-summary runwide-coherence pass-zero exit" 1 "$code"
assert_contains "canary-summary runwide-coherence pass-zero message" "$output" \
  "a pass CANARY_STATUS with RUN_COUNT '0' would emit an incoherent record (pass requires a non-zero run_count)"
# --- 17b-e: a pass window with an unknown count reads an unmeasured
# window as the healthy one - the reverse direction ---
output=$(env "${BASE_ENV[@]}" \
  CANARY_STATUS="pass" RUN_COUNT="unknown" CANARY_ACTION="none" \
  "$SCRIPT" canary-summary 2>&1)
code=$?
assert_exit_code "canary-summary runwide-coherence pass-unknown exit" 1 "$code"
assert_contains "canary-summary runwide-coherence pass-unknown message" "$output" \
  "a pass CANARY_STATUS with RUN_COUNT 'unknown' would emit an incoherent record (pass is a measured window; its count cannot be unknown)"
# --- 17b-f: a query_error status with a numeric count is a crossed
# pair (the query died before any count existed, so only unknown
# describes it) ---
output=$(env "${BASE_ENV[@]}" \
  CANARY_STATUS="query_error" RUN_COUNT="0" CANARY_ACTION="none" \
  "$SCRIPT" canary-summary 2>&1)
code=$?
assert_exit_code "canary-summary runwide-coherence query-error-count exit" 1 "$code"
assert_contains "canary-summary runwide-coherence query-error-count message" "$output" \
  "a query_error CANARY_STATUS with RUN_COUNT '0' (expected unknown) would emit an incoherent record"
assert_not_contains "canary-summary runwide-coherence query-error-count no record" "$output" \
  "CANARY_SUMMARY: {"
# --- 17b-g: the wired pairs still emit (the coherence guard must not
# refuse the shapes the workflow actually produces on every path) ---
output=$(env "${BASE_ENV[@]}" \
  CANARY_STATUS="pass" RUN_COUNT="100" CANARY_ACTION="none" \
  "$SCRIPT" canary-summary 2>&1)
code=$?
assert_exit_code "canary-summary runwide-wired pass exit" 0 "$code"
assert_contains "canary-summary runwide-wired pass line" "$output" \
  '"status":"pass","run_count":"100"'
output=$(env "${BASE_ENV[@]}" \
  CANARY_STATUS="stale" RUN_COUNT="0" CANARY_ACTION="issue" \
  "$SCRIPT" canary-summary 2>&1)
code=$?
assert_exit_code "canary-summary runwide-wired stale exit" 0 "$code"
assert_contains "canary-summary runwide-wired stale line" "$output" \
  '"status":"stale","run_count":"0"'
output=$(env "${BASE_ENV[@]}" \
  CANARY_STATUS="query_error" RUN_COUNT="unknown" CANARY_ACTION="skipped" \
  "$SCRIPT" canary-summary 2>&1)
code=$?
assert_exit_code "canary-summary runwide-wired query-error exit" 1 "$code"
assert_contains "canary-summary runwide-wired query-error line" "$output" \
  '"status":"query_error","run_count":"unknown"'

# --- Case 18 (the patrol-liveness action leg, the #1019 family's
# patrol-liveness member): the patrol-liveness step files its dead-
# patrol alarm inline (comment on the existing tracker, or a new
# issue), and the record's patrol_liveness leg carries only the
# step outcome - a "failure" cannot say whether the alarm filed, and
# the run-wide CANARY_ACTION cannot carry it (no expression derives
# it from the patrol-liveness step's filing branches, the same shape
# that made STUCK_ACTION its own leg). The new leg defaults to the
# literal "unknown" - never "none" - so the absent binding surfaces
# as unmeasured, the same polarity every action leg carries.
# --- 18a: the absent binding reads unknown, never none ---
output=$(env "${BASE_ENV[@]}" \
  CANARY_STATUS="pass" RUN_COUNT="100" PATROL_LIVENESS="failure" \
  "$SCRIPT" canary-summary 2>&1)
code=$?
assert_exit_code "canary-summary patrol-action absent exit" 0 "$code"
assert_contains "canary-summary patrol-action absent line" "$output" \
  '"patrol_liveness":"failure","patrol_liveness_action":"unknown"'
# --- 18b: the filing arms record their action ---
output=$(env "${BASE_ENV[@]}" \
  CANARY_STATUS="pass" RUN_COUNT="100" PATROL_LIVENESS="failure" \
  PATROL_LIVENESS_ACTION="comment" \
  "$SCRIPT" canary-summary 2>&1)
code=$?
assert_exit_code "canary-summary patrol-action comment exit" 0 "$code"
assert_contains "canary-summary patrol-action comment line" "$output" \
  '"patrol_liveness":"failure","patrol_liveness_action":"comment"'
output=$(env "${BASE_ENV[@]}" \
  CANARY_STATUS="pass" RUN_COUNT="100" PATROL_LIVENESS="failure" \
  PATROL_LIVENESS_ACTION="issue" \
  "$SCRIPT" canary-summary 2>&1)
code=$?
assert_exit_code "canary-summary patrol-action issue exit" 0 "$code"
assert_contains "canary-summary patrol-action issue line" "$output" \
  '"patrol_liveness_action":"issue"'
# A healthy patrol window the arm filed nothing about records the
# measured did-nothing (the step's exit 0 path).
output=$(env "${BASE_ENV[@]}" \
  CANARY_STATUS="pass" RUN_COUNT="100" PATROL_LIVENESS="success" \
  PATROL_LIVENESS_ACTION="none" \
  "$SCRIPT" canary-summary 2>&1)
code=$?
assert_exit_code "canary-summary patrol-action none exit" 0 "$code"
assert_contains "canary-summary patrol-action none line" "$output" \
  '"patrol_liveness":"success","patrol_liveness_action":"none"'
# --- 18c: an out-of-vocabulary value fails fast, no record emitted ---
output=$(env "${BASE_ENV[@]}" \
  CANARY_STATUS="pass" RUN_COUNT="100" PATROL_LIVENESS_ACTION="coment" \
  "$SCRIPT" canary-summary 2>&1)
code=$?
assert_exit_code "canary-summary patrol-action bogus exit" 1 "$code"
assert_contains "canary-summary patrol-action bogus message" "$output" \
  "PATROL_LIVENESS_ACTION must be one of none|issue|comment|unknown (got 'coment')"
assert_not_contains "canary-summary patrol-action bogus no record" "$output" \
  'CANARY_SUMMARY:'
# --- 18d: status/action coherence, the broken-hand-off class ---
# A success outcome with a filing action is a wiring bug: the step
# writes the action on the exit path its measurement selected, and a
# patrol-healthy window (exit 0) never reaches a filing branch.
output=$(env "${BASE_ENV[@]}" \
  CANARY_STATUS="pass" RUN_COUNT="100" PATROL_LIVENESS="success" \
  PATROL_LIVENESS_ACTION="issue" \
  "$SCRIPT" canary-summary 2>&1)
code=$?
assert_exit_code "canary-summary patrol-action success-issue exit" 1 "$code"
assert_contains "canary-summary patrol-action success-issue message" "$output" \
  "a success PATROL_LIVENESS requires PATROL_LIVENESS_ACTION none (got 'issue')"
# A failure outcome with the did-nothing action is the invisible-
# filing shape this leg exists to prevent: the step that measured a
# dead patrol and did nothing about it. Refused, not recorded.
output=$(env "${BASE_ENV[@]}" \
  CANARY_STATUS="pass" RUN_COUNT="100" PATROL_LIVENESS="failure" \
  PATROL_LIVENESS_ACTION="none" \
  "$SCRIPT" canary-summary 2>&1)
code=$?
assert_exit_code "canary-summary patrol-action failure-none exit" 1 "$code"
assert_contains "canary-summary patrol-action failure-none message" "$output" \
  "a failure PATROL_LIVENESS requires a filing PATROL_LIVENESS_ACTION, not none (got 'none')"
# A dead query never reached a filing branch: only unknown describes it.
output=$(env "${BASE_ENV[@]}" \
  CANARY_STATUS="pass" RUN_COUNT="100" PATROL_LIVENESS="unknown" \
  PATROL_LIVENESS_ACTION="comment" \
  "$SCRIPT" canary-summary 2>&1)
code=$?
assert_exit_code "canary-summary patrol-action unknown-status-comment exit" 1 "$code"
assert_contains "canary-summary patrol-action unknown-status-comment message" "$output" \
  "an unknown PATROL_LIVENESS requires the PATROL_LIVENESS_ACTION literal unknown (got 'comment')"
# An unknown action keeps every status (the unbound state is not a
# measured did-nothing): today's every-run state until the workflow
# half lands.
output=$(env "${BASE_ENV[@]}" \
  CANARY_STATUS="pass" RUN_COUNT="100" PATROL_LIVENESS="failure" \
  "$SCRIPT" canary-summary 2>&1)
code=$?
assert_exit_code "canary-summary patrol-action unbound exit" 0 "$code"
assert_contains "canary-summary patrol-action unbound line" "$output" \
  '"patrol_liveness":"failure","patrol_liveness_action":"unknown"'
# --- 18e: the fully-bound record, all four windows plus three action
# legs (stuck, run-wide, patrol-liveness) ---
output=$(env "${BASE_ENV[@]}" \
  CANARY_STATUS="pass" RUN_COUNT="153" CANARY_ACTION="none" \
  PATROL_LIVENESS="failure" PATROL_LIVENESS_ACTION="comment" \
  WEEKLY_FRESH="4" WEEKLY_STALE="0" WEEKLY_ERROR="0" \
  STUCK_STATUS="clean" STUCK_RUN_COUNT="0" STUCK_ACTION="none" \
  "$SCRIPT" canary-summary 2>&1)
code=$?
assert_exit_code "canary-summary all-legs-plus-patrol-action exit" 0 "$code"
assert_contains "canary-summary all-legs-plus-patrol-action line" "$output" \
  'CANARY_SUMMARY: {"status":"pass","run_count":"153","patrol_liveness":"failure","patrol_liveness_action":"comment","weekly_fresh":"4","weekly_stale":"0","weekly_error":"0","alert_failure_status":"unknown","alert_failure_count":"unknown","alert_failure_startup_count":"unknown","alert_failure_action":"unknown","stuck_status":"clean","stuck_run_count":"0","stuck_action":"none","event_caller_status":"unknown","event_caller_run_count":"unknown","event_caller_action":"unknown","stranded_check_status":"unknown","stranded_check_run_count":"unknown","stranded_check_action":"unknown","stuck_inprogress_status":"unknown","stuck_inprogress_run_count":"unknown","stuck_inprogress_action":"unknown","cancelled_failure_status":"unknown","cancelled_failure_run_count":"unknown","cancelled_failure_action":"unknown","push_dispatch_status":"unknown","push_dispatch_run_count":"unknown","push_dispatch_action":"unknown","window_hours":24,"action":"none"}'
# --- 18f: the step-summary table gains the new column ---
summary_file="$work_dir/step-summary-patrol-action.md"
: > "$summary_file"
env "${BASE_ENV[@]}" \
  CANARY_STATUS="pass" RUN_COUNT="100" CANARY_ACTION="none" \
  PATROL_LIVENESS="failure" PATROL_LIVENESS_ACTION="comment" \
  GITHUB_STEP_SUMMARY="$summary_file" \
  "$SCRIPT" canary-summary > /dev/null 2>&1
code=$?
assert_exit_code "canary-summary step-summary patrol-action exit" 0 "$code"
step_summary="$(cat "$summary_file")"
assert_contains "canary-summary step-summary patrol-action keys row" "$step_summary" \
  "| Status | Run count | Patrol liveness | Patrol liveness action | Weekly fresh |"
assert_contains "canary-summary step-summary patrol-action cell" "$step_summary" \
  "| failure | comment |"

# --- Case 19 (the alert-failure legs, the #1019 family's alert-health
# member, the record half of #1063's health step): the canary's health
# step ('Check the alert workflow's runs are succeeding') measures the
# alert workflow's own failing runs and writes its status, counts and
# action to $GITHUB_OUTPUT on every exit path, but the summary step
# binds nothing from it - so the record's one grep-able line carries
# no leg for the window that is the alert layer's own health, the
# exact dead hand-off shape the #1019 family exists to prevent (the
# write-ahead convention the step's comments promise: 'the outputs
# must still reach the summary step'). The legs land script-side
# first, defaulting to the literal "unknown", and the workflow half's
# binding is specced in issue form for a workflows-capable lane.
# --- 19a: the absent binding reads unknown, never clean ---
output=$(env "${BASE_ENV[@]}" \
  CANARY_STATUS="pass" RUN_COUNT="100" \
  "$SCRIPT" canary-summary 2>&1)
code=$?
assert_exit_code "canary-summary alert-failure absent exit" 0 "$code"
assert_contains "canary-summary alert-failure absent line" "$output" \
  '"alert_failure_status":"unknown","alert_failure_count":"unknown","alert_failure_startup_count":"unknown","alert_failure_action":"unknown"'
# --- 19b: a measured clean window records both zero counts and the
# did-nothing ---
output=$(env "${BASE_ENV[@]}" \
  CANARY_STATUS="pass" RUN_COUNT="100" \
  ALERT_FAILURE_STATUS="clean" ALERT_FAILURE_COUNT="0" \
  ALERT_FAILURE_STARTUP_COUNT="0" ALERT_FAILURE_ACTION="none" \
  "$SCRIPT" canary-summary 2>&1)
code=$?
assert_exit_code "canary-summary alert-failure clean exit" 0 "$code"
assert_contains "canary-summary alert-failure clean line" "$output" \
  '"alert_failure_status":"clean","alert_failure_count":"0","alert_failure_startup_count":"0","alert_failure_action":"none"'
# --- 19c: a detected failing window is the alarm state (the health
# step filed it and exits 1 itself); the record marks it at info level
# and exits 0, the same polarity a detected stuck window carries ---
output=$(env "${BASE_ENV[@]}" \
  CANARY_STATUS="pass" RUN_COUNT="100" \
  ALERT_FAILURE_STATUS="failing" ALERT_FAILURE_COUNT="2" \
  ALERT_FAILURE_STARTUP_COUNT="1" ALERT_FAILURE_ACTION="comment" \
  "$SCRIPT" canary-summary 2>&1)
code=$?
assert_exit_code "canary-summary alert-failure detected exit" 0 "$code"
assert_contains "canary-summary alert-failure detected line" "$output" \
  '"alert_failure_status":"failing","alert_failure_count":"2","alert_failure_startup_count":"1","alert_failure_action":"comment"'
output=$(env "${BASE_ENV[@]}" \
  CANARY_STATUS="pass" RUN_COUNT="100" \
  ALERT_FAILURE_STATUS="failing" ALERT_FAILURE_COUNT="2" \
  ALERT_FAILURE_STARTUP_COUNT="1" ALERT_FAILURE_ACTION="issue" \
  "$SCRIPT" canary-summary 2>&1)
code=$?
assert_exit_code "canary-summary alert-failure issue exit" 0 "$code"
assert_contains "canary-summary alert-failure issue line" "$output" \
  '"alert_failure_action":"issue"'
# --- 19d: a dead health query reds the record's step, the same
# polarity a dead stuck query carries ---
output=$(env "${BASE_ENV[@]}" \
  CANARY_STATUS="pass" RUN_COUNT="100" \
  ALERT_FAILURE_STATUS="query_error" ALERT_FAILURE_COUNT="unknown" \
  ALERT_FAILURE_STARTUP_COUNT="unknown" ALERT_FAILURE_ACTION="unknown" \
  "$SCRIPT" canary-summary 2>&1)
code=$?
assert_exit_code "canary-summary alert-failure dead-query exit" 1 "$code"
assert_contains "canary-summary alert-failure dead-query line" "$output" \
  '"alert_failure_status":"query_error"'
# --- 19e: an out-of-vocabulary value fails fast, no record emitted ---
output=$(env "${BASE_ENV[@]}" \
  CANARY_STATUS="pass" RUN_COUNT="100" ALERT_FAILURE_STATUS="bogus" \
  "$SCRIPT" canary-summary 2>&1)
code=$?
assert_exit_code "canary-summary alert-failure bogus-status exit" 1 "$code"
assert_contains "canary-summary alert-failure bogus-status message" "$output" \
  "ALERT_FAILURE_STATUS 'bogus' is not in the alert-health vocabulary (clean|failing|query_error) or 'unknown'"
assert_not_contains "canary-summary alert-failure bogus-status no record" "$output" \
  'CANARY_SUMMARY:'
output=$(env "${BASE_ENV[@]}" \
  CANARY_STATUS="pass" RUN_COUNT="100" ALERT_FAILURE_ACTION="coment" \
  "$SCRIPT" canary-summary 2>&1)
code=$?
assert_exit_code "canary-summary alert-failure bogus-action exit" 1 "$code"
assert_contains "canary-summary alert-failure bogus-action message" "$output" \
  "ALERT_FAILURE_ACTION must be one of none|issue|comment|unknown (got 'coment')"
assert_not_contains "canary-summary alert-failure bogus-action no record" "$output" \
  'CANARY_SUMMARY:'
# --- 19f: a non-integer count fails fast instead of emitting a record
# that parses as a number ---
output=$(env "${BASE_ENV[@]}" \
  CANARY_STATUS="pass" RUN_COUNT="100" ALERT_FAILURE_COUNT="abc" \
  "$SCRIPT" canary-summary 2>&1)
code=$?
assert_exit_code "canary-summary alert-failure bogus-count exit" 1 "$code"
assert_contains "canary-summary alert-failure bogus-count message" "$output" \
  "ALERT_FAILURE_COUNT must be a non-negative integer or 'unknown', got 'abc'"
# --- 19g: status/count coherence - clean-with-a-count and
# failing-with-zero must not emit a record a parser could act on ---
output=$(env "${BASE_ENV[@]}" \
  CANARY_STATUS="pass" RUN_COUNT="100" \
  ALERT_FAILURE_STATUS="clean" ALERT_FAILURE_COUNT="2" \
  ALERT_FAILURE_STARTUP_COUNT="0" \
  "$SCRIPT" canary-summary 2>&1)
code=$?
assert_exit_code "canary-summary alert-failure clean-count exit" 1 "$code"
assert_contains "canary-summary alert-failure clean-count message" "$output" \
  "ALERT_FAILURE_STATUS 'clean' with ALERT_FAILURE_COUNT '2'"
output=$(env "${BASE_ENV[@]}" \
  CANARY_STATUS="pass" RUN_COUNT="100" \
  ALERT_FAILURE_STATUS="failing" ALERT_FAILURE_COUNT="0" \
  ALERT_FAILURE_STARTUP_COUNT="0" \
  "$SCRIPT" canary-summary 2>&1)
code=$?
assert_exit_code "canary-summary alert-failure failing-zero exit" 1 "$code"
assert_contains "canary-summary alert-failure failing-zero message" "$output" \
  "ALERT_FAILURE_STATUS 'failing' with both counts '0'"
output=$(env "${BASE_ENV[@]}" \
  CANARY_STATUS="pass" RUN_COUNT="100" \
  ALERT_FAILURE_STATUS="query_error" ALERT_FAILURE_COUNT="0" \
  ALERT_FAILURE_STARTUP_COUNT="unknown" \
  "$SCRIPT" canary-summary 2>&1)
code=$?
assert_exit_code "canary-summary alert-failure query-error-count exit" 1 "$code"
assert_contains "canary-summary alert-failure query-error-count message" "$output" \
  "ALERT_FAILURE_STATUS 'query_error' with counts '0'/'unknown' (expected unknown/unknown)"
# --- 19h: status/action coherence, the broken-hand-off class ---
# A clean status with a filing action is a wiring bug: the health step
# writes the action on the exit path its measurement selected.
output=$(env "${BASE_ENV[@]}" \
  CANARY_STATUS="pass" RUN_COUNT="100" \
  ALERT_FAILURE_STATUS="clean" ALERT_FAILURE_COUNT="0" \
  ALERT_FAILURE_STARTUP_COUNT="0" ALERT_FAILURE_ACTION="issue" \
  "$SCRIPT" canary-summary 2>&1)
code=$?
assert_exit_code "canary-summary alert-failure clean-issue exit" 1 "$code"
assert_contains "canary-summary alert-failure clean-issue message" "$output" \
  "a clean ALERT_FAILURE_STATUS requires ALERT_FAILURE_ACTION none (got 'issue')"
# A failing status with the did-nothing action is the invisible-action
# shape this leg exists to prevent. Refused, not recorded.
output=$(env "${BASE_ENV[@]}" \
  CANARY_STATUS="pass" RUN_COUNT="100" \
  ALERT_FAILURE_STATUS="failing" ALERT_FAILURE_COUNT="2" \
  ALERT_FAILURE_STARTUP_COUNT="1" ALERT_FAILURE_ACTION="none" \
  "$SCRIPT" canary-summary 2>&1)
code=$?
assert_exit_code "canary-summary alert-failure failing-none exit" 1 "$code"
assert_contains "canary-summary alert-failure failing-none message" "$output" \
  "a failing ALERT_FAILURE_STATUS requires a filing ALERT_FAILURE_ACTION, not none (got 'none')"
# A dead query never reached a filing branch: only unknown describes it.
output=$(env "${BASE_ENV[@]}" \
  CANARY_STATUS="pass" RUN_COUNT="100" \
  ALERT_FAILURE_STATUS="query_error" ALERT_FAILURE_COUNT="unknown" \
  ALERT_FAILURE_STARTUP_COUNT="unknown" ALERT_FAILURE_ACTION="comment" \
  "$SCRIPT" canary-summary 2>&1)
code=$?
assert_exit_code "canary-summary alert-failure query-error-comment exit" 1 "$code"
assert_contains "canary-summary alert-failure query-error-comment message" "$output" \
  "a query_error ALERT_FAILURE_STATUS requires the ALERT_FAILURE_ACTION literal unknown (got 'comment')"
# An unknown status keeps any action (the unbound-measurement case):
# today's every-run state until the workflow half lands.
output=$(env "${BASE_ENV[@]}" \
  CANARY_STATUS="pass" RUN_COUNT="100" ALERT_FAILURE_ACTION="comment" \
  "$SCRIPT" canary-summary 2>&1)
code=$?
assert_exit_code "canary-summary alert-failure unknown-status exit" 0 "$code"
assert_contains "canary-summary alert-failure unknown-status line" "$output" \
  '"alert_failure_status":"unknown","alert_failure_count":"unknown","alert_failure_startup_count":"unknown","alert_failure_action":"comment"'
# --- 19i: the fully-bound record, all five windows plus four action
# legs (run-wide, patrol-liveness, alert-health, stuck) ---
output=$(env "${BASE_ENV[@]}" \
  CANARY_STATUS="pass" RUN_COUNT="153" CANARY_ACTION="none" \
  PATROL_LIVENESS="success" \
  WEEKLY_FRESH="4" WEEKLY_STALE="0" WEEKLY_ERROR="0" \
  ALERT_FAILURE_STATUS="failing" ALERT_FAILURE_COUNT="2" \
  ALERT_FAILURE_STARTUP_COUNT="1" ALERT_FAILURE_ACTION="comment" \
  STUCK_STATUS="clean" STUCK_RUN_COUNT="0" STUCK_ACTION="none" \
  "$SCRIPT" canary-summary 2>&1)
code=$?
assert_exit_code "canary-summary all-legs-plus-alert-failure exit" 0 "$code"
assert_contains "canary-summary all-legs-plus-alert-failure line" "$output" \
  'CANARY_SUMMARY: {"status":"pass","run_count":"153","patrol_liveness":"success","patrol_liveness_action":"unknown","weekly_fresh":"4","weekly_stale":"0","weekly_error":"0","alert_failure_status":"failing","alert_failure_count":"2","alert_failure_startup_count":"1","alert_failure_action":"comment","stuck_status":"clean","stuck_run_count":"0","stuck_action":"none","event_caller_status":"unknown","event_caller_run_count":"unknown","event_caller_action":"unknown","stranded_check_status":"unknown","stranded_check_run_count":"unknown","stranded_check_action":"unknown","stuck_inprogress_status":"unknown","stuck_inprogress_run_count":"unknown","stuck_inprogress_action":"unknown","cancelled_failure_status":"unknown","cancelled_failure_run_count":"unknown","cancelled_failure_action":"unknown","push_dispatch_status":"unknown","push_dispatch_run_count":"unknown","push_dispatch_action":"unknown","window_hours":24,"action":"none"}'
# --- 19j: the step-summary table gains the four new columns ---
summary_file="$work_dir/step-summary-alert-failure.md"
: > "$summary_file"
env "${BASE_ENV[@]}" \
  CANARY_STATUS="pass" RUN_COUNT="100" CANARY_ACTION="none" \
  ALERT_FAILURE_STATUS="failing" ALERT_FAILURE_COUNT="2" \
  ALERT_FAILURE_STARTUP_COUNT="1" ALERT_FAILURE_ACTION="comment" \
  GITHUB_STEP_SUMMARY="$summary_file" \
  "$SCRIPT" canary-summary > /dev/null 2>&1
code=$?
assert_exit_code "canary-summary step-summary alert-failure exit" 0 "$code"
step_summary="$(cat "$summary_file")"
assert_contains "canary-summary step-summary alert-failure keys row" "$step_summary" \
  "| Weekly error | Alert failure status | Alert failure count | Alert failure startup count | Alert failure action | Stuck status |"
assert_contains "canary-summary step-summary alert-failure cell" "$step_summary" \
  "| failing | 2 | 1 | comment | unknown | unknown | unknown | unknown |"

# --- Case 20 (the event-caller legs, the #1019 family's event-caller
# member): the event-caller-failure-count mode of
# scripts/startup_failure_patrol.sh (issue #1108's class, seven
# workflows after the #1132 widening) landed with no workflow
# invoking it, so these legs land
# record-side first - exactly the order the stuck (case 13/16) and
# alert-failure (case 19) legs took - so the binding the workflow
# half will supply is already held to the vocabulary and the
# coherence guards. The status vocabulary mirrors the patrol's own
# detected-state reading: "clean" (count zero), "detected" (the
# alarm state, a non-zero count - the count mode itself exits 0 on a
# successful query whether the count is zero or non-zero, so the
# step's status word carries the distinction), "query_error".
# --- 20a: the absent binding reads unknown, never clean ---
output=$(env "${BASE_ENV[@]}" \
  CANARY_STATUS="pass" RUN_COUNT="100" \
  "$SCRIPT" canary-summary 2>&1)
code=$?
assert_exit_code "canary-summary event-caller absent exit" 0 "$code"
assert_contains "canary-summary event-caller absent line" "$output" \
  '"event_caller_status":"unknown","event_caller_run_count":"unknown","event_caller_action":"unknown"'
# --- 20b: a measured clean window records the count and the
# did-nothing ---
output=$(env "${BASE_ENV[@]}" \
  CANARY_STATUS="pass" RUN_COUNT="100" \
  EVENT_CALLER_STATUS="clean" EVENT_CALLER_RUN_COUNT="0" \
  EVENT_CALLER_ACTION="none" \
  "$SCRIPT" canary-summary 2>&1)
code=$?
assert_exit_code "canary-summary event-caller clean exit" 0 "$code"
assert_contains "canary-summary event-caller clean line" "$output" \
  '"event_caller_status":"clean","event_caller_run_count":"0","event_caller_action":"none"'
# --- 20c: a detected window is the alarm state (the step that
# measured it files and reds itself); the record marks it at info
# level and exits 0 ---
output=$(env "${BASE_ENV[@]}" \
  CANARY_STATUS="pass" RUN_COUNT="100" \
  EVENT_CALLER_STATUS="detected" EVENT_CALLER_RUN_COUNT="4" \
  EVENT_CALLER_ACTION="issue" \
  "$SCRIPT" canary-summary 2>&1)
code=$?
assert_exit_code "canary-summary event-caller detected exit" 0 "$code"
assert_contains "canary-summary event-caller detected line" "$output" \
  '"event_caller_status":"detected","event_caller_run_count":"4","event_caller_action":"issue"'
# --- 20d: a dead event-caller query reds the record's step ---
output=$(env "${BASE_ENV[@]}" \
  CANARY_STATUS="pass" RUN_COUNT="100" \
  EVENT_CALLER_STATUS="query_error" EVENT_CALLER_RUN_COUNT="unknown" \
  "$SCRIPT" canary-summary 2>&1)
code=$?
assert_exit_code "canary-summary event-caller dead-query exit" 1 "$code"
assert_contains "canary-summary event-caller dead-query line" "$output" \
  '"event_caller_status":"query_error"'
# --- 20e: incoherent status/count bindings fail fast ---
output=$(env "${BASE_ENV[@]}" \
  CANARY_STATUS="pass" RUN_COUNT="100" \
  EVENT_CALLER_STATUS="clean" EVENT_CALLER_RUN_COUNT="4" \
  "$SCRIPT" canary-summary 2>&1)
code=$?
assert_exit_code "canary-summary event-caller incoherent clean exit" 1 "$code"
assert_contains "canary-summary event-caller incoherent clean message" "$output" \
  "EVENT_CALLER_STATUS 'clean' with EVENT_CALLER_RUN_COUNT '4'"
output=$(env "${BASE_ENV[@]}" \
  CANARY_STATUS="pass" RUN_COUNT="100" \
  EVENT_CALLER_STATUS="detected" EVENT_CALLER_RUN_COUNT="0" \
  "$SCRIPT" canary-summary 2>&1)
code=$?
assert_exit_code "canary-summary event-caller incoherent detected exit" 1 "$code"
assert_contains "canary-summary event-caller incoherent detected message" "$output" \
  "EVENT_CALLER_STATUS 'detected' with EVENT_CALLER_RUN_COUNT '0'"
output=$(env "${BASE_ENV[@]}" \
  CANARY_STATUS="pass" RUN_COUNT="100" \
  EVENT_CALLER_STATUS="query_error" EVENT_CALLER_RUN_COUNT="0" \
  "$SCRIPT" canary-summary 2>&1)
code=$?
assert_exit_code "canary-summary event-caller incoherent query-error exit" 1 "$code"
assert_contains "canary-summary event-caller incoherent query-error message" "$output" \
  "EVENT_CALLER_STATUS 'query_error' with EVENT_CALLER_RUN_COUNT '0' (expected unknown)"
# --- 20f: a non-integer count fails fast ---
output=$(env "${BASE_ENV[@]}" \
  CANARY_STATUS="pass" RUN_COUNT="100" \
  EVENT_CALLER_STATUS="detected" EVENT_CALLER_RUN_COUNT="four" \
  "$SCRIPT" canary-summary 2>&1)
code=$?
assert_exit_code "canary-summary event-caller non-integer count exit" 1 "$code"
assert_contains "canary-summary event-caller non-integer count message" "$output" \
  "EVENT_CALLER_RUN_COUNT must be a non-negative integer or 'unknown', got 'four'"
assert_not_contains "canary-summary event-caller non-integer count no record" "$output" \
  "CANARY_SUMMARY: {"
# --- 20g: out-of-vocabulary status and action fail fast ---
output=$(env "${BASE_ENV[@]}" \
  CANARY_STATUS="pass" RUN_COUNT="100" EVENT_CALLER_STATUS="bogus" \
  "$SCRIPT" canary-summary 2>&1)
code=$?
assert_exit_code "canary-summary event-caller bogus status exit" 1 "$code"
assert_contains "canary-summary event-caller bogus status message" "$output" \
  "EVENT_CALLER_STATUS 'bogus' is not in the event-caller vocabulary"
assert_not_contains "canary-summary event-caller bogus status no record" "$output" \
  "CANARY_SUMMARY: {"
output=$(env "${BASE_ENV[@]}" \
  CANARY_STATUS="pass" RUN_COUNT="100" EVENT_CALLER_ACTION="cancel_clean" \
  "$SCRIPT" canary-summary 2>&1)
code=$?
assert_exit_code "canary-summary event-caller bogus action exit" 1 "$code"
assert_contains "canary-summary event-caller bogus action message" "$output" \
  "EVENT_CALLER_ACTION must be one of none|issue|comment|unknown (got 'cancel_clean')"
assert_not_contains "canary-summary event-caller bogus action no record" "$output" \
  "CANARY_SUMMARY: {"
# --- 20h: status/action coherence, the broken-hand-off class ---
output=$(env "${BASE_ENV[@]}" \
  CANARY_STATUS="pass" RUN_COUNT="100" \
  EVENT_CALLER_STATUS="clean" EVENT_CALLER_RUN_COUNT="0" \
  EVENT_CALLER_ACTION="issue" \
  "$SCRIPT" canary-summary 2>&1)
code=$?
assert_exit_code "canary-summary event-caller clean-issue exit" 1 "$code"
assert_contains "canary-summary event-caller clean-issue message" "$output" \
  "a clean EVENT_CALLER_STATUS requires EVENT_CALLER_ACTION none (got 'issue')"
output=$(env "${BASE_ENV[@]}" \
  CANARY_STATUS="pass" RUN_COUNT="100" \
  EVENT_CALLER_STATUS="detected" EVENT_CALLER_RUN_COUNT="4" \
  EVENT_CALLER_ACTION="none" \
  "$SCRIPT" canary-summary 2>&1)
code=$?
assert_exit_code "canary-summary event-caller detected-none exit" 1 "$code"
assert_contains "canary-summary event-caller detected-none message" "$output" \
  "a detected EVENT_CALLER_STATUS requires a filing EVENT_CALLER_ACTION, not none (got 'none')"
output=$(env "${BASE_ENV[@]}" \
  CANARY_STATUS="pass" RUN_COUNT="100" \
  EVENT_CALLER_STATUS="query_error" EVENT_CALLER_RUN_COUNT="unknown" \
  EVENT_CALLER_ACTION="comment" \
  "$SCRIPT" canary-summary 2>&1)
code=$?
assert_exit_code "canary-summary event-caller query-error-comment exit" 1 "$code"
assert_contains "canary-summary event-caller query-error-comment message" "$output" \
  "a query_error EVENT_CALLER_STATUS requires the EVENT_CALLER_ACTION literal unknown (got 'comment')"
# An unknown status keeps any action (the unbound-measurement case).
output=$(env "${BASE_ENV[@]}" \
  CANARY_STATUS="pass" RUN_COUNT="100" EVENT_CALLER_ACTION="comment" \
  "$SCRIPT" canary-summary 2>&1)
code=$?
assert_exit_code "canary-summary event-caller unknown-status exit" 0 "$code"
assert_contains "canary-summary event-caller unknown-status line" "$output" \
  '"event_caller_status":"unknown","event_caller_run_count":"unknown","event_caller_action":"comment"'
# --- 20i: the fully-bound record, all six windows plus five action
# legs ---
output=$(env "${BASE_ENV[@]}" \
  CANARY_STATUS="pass" RUN_COUNT="153" CANARY_ACTION="none" \
  PATROL_LIVENESS="success" \
  WEEKLY_FRESH="4" WEEKLY_STALE="0" WEEKLY_ERROR="0" \
  ALERT_FAILURE_STATUS="failing" ALERT_FAILURE_COUNT="2" \
  ALERT_FAILURE_STARTUP_COUNT="1" ALERT_FAILURE_ACTION="comment" \
  STUCK_STATUS="clean" STUCK_RUN_COUNT="0" STUCK_ACTION="none" \
  EVENT_CALLER_STATUS="detected" EVENT_CALLER_RUN_COUNT="4" \
  EVENT_CALLER_ACTION="comment" \
  "$SCRIPT" canary-summary 2>&1)
code=$?
assert_exit_code "canary-summary all-legs-plus-event-caller exit" 0 "$code"
assert_contains "canary-summary all-legs-plus-event-caller line" "$output" \
  'CANARY_SUMMARY: {"status":"pass","run_count":"153","patrol_liveness":"success","patrol_liveness_action":"unknown","weekly_fresh":"4","weekly_stale":"0","weekly_error":"0","alert_failure_status":"failing","alert_failure_count":"2","alert_failure_startup_count":"1","alert_failure_action":"comment","stuck_status":"clean","stuck_run_count":"0","stuck_action":"none","event_caller_status":"detected","event_caller_run_count":"4","event_caller_action":"comment","stranded_check_status":"unknown","stranded_check_run_count":"unknown","stranded_check_action":"unknown","stuck_inprogress_status":"unknown","stuck_inprogress_run_count":"unknown","stuck_inprogress_action":"unknown","cancelled_failure_status":"unknown","cancelled_failure_run_count":"unknown","cancelled_failure_action":"unknown","push_dispatch_status":"unknown","push_dispatch_run_count":"unknown","push_dispatch_action":"unknown","window_hours":24,"action":"none"}'
# --- 20j: the step-summary table gains the three new columns ---
summary_file="$work_dir/step-summary-event-caller.md"
: > "$summary_file"
env "${BASE_ENV[@]}" \
  CANARY_STATUS="pass" RUN_COUNT="100" CANARY_ACTION="none" \
  EVENT_CALLER_STATUS="detected" EVENT_CALLER_RUN_COUNT="4" \
  EVENT_CALLER_ACTION="comment" \
  GITHUB_STEP_SUMMARY="$summary_file" \
  "$SCRIPT" canary-summary > /dev/null 2>&1
code=$?
assert_exit_code "canary-summary step-summary event-caller exit" 0 "$code"
step_summary="$(cat "$summary_file")"
assert_contains "canary-summary step-summary event-caller keys row" "$step_summary" \
  "| Stuck action | Event caller status | Event caller run count | Event caller action | Stranded check status | Stranded check run count | Stranded check action | Stuck inprogress status | Stuck inprogress run count | Stuck inprogress action | Cancelled failure status | Cancelled failure run count | Cancelled failure action | Push dispatch status | Push dispatch run count | Push dispatch action | Window hours |"
assert_contains "canary-summary step-summary event-caller cell" "$step_summary" \
  "| detected | 4 | comment | unknown | unknown | unknown | unknown | unknown | unknown | unknown | unknown | unknown | unknown | unknown | unknown | 24 | none |"

# --- Case 21 (the stranded-check legs, the #1019 family's
# stranded-check member, the #1147 folded finding's record half): the
# stranded-check-count mode of scripts/startup_failure_patrol.sh
# (issue #1158's detection half, landed as PR #1160) has no workflow
# invoking it, so these legs land record-side first - exactly the
# order the stuck (case 13/16), alert-health (case 19) and
# event-caller (case 20) legs took - so the binding the workflow
# half will supply is already held to the vocabulary and the
# coherence guards. The status vocabulary mirrors the mode's own
# detected-state reading: "clean" (count zero), "stranded" (the
# alarm state, a non-zero count - the count mode itself exits 0 on a
# successful query whether the count is zero or non-zero, so the
# step's status word carries the distinction), "query_error".
# --- 21a: the absent binding reads unknown, never clean ---
output=$(env "${BASE_ENV[@]}" \
  CANARY_STATUS="pass" RUN_COUNT="100" \
  "$SCRIPT" canary-summary 2>&1)
code=$?
assert_exit_code "canary-summary stranded-check absent exit" 0 "$code"
assert_contains "canary-summary stranded-check absent line" "$output" \
  '"stranded_check_status":"unknown","stranded_check_run_count":"unknown","stranded_check_action":"unknown"'
# --- 21b: a measured clean window records the count and the
# did-nothing ---
output=$(env "${BASE_ENV[@]}" \
  CANARY_STATUS="pass" RUN_COUNT="100" \
  STRANDED_CHECK_STATUS="clean" STRANDED_CHECK_RUN_COUNT="0" \
  STRANDED_CHECK_ACTION="none" \
  "$SCRIPT" canary-summary 2>&1)
code=$?
assert_exit_code "canary-summary stranded-check clean exit" 0 "$code"
assert_contains "canary-summary stranded-check clean line" "$output" \
  '"stranded_check_status":"clean","stranded_check_run_count":"0","stranded_check_action":"none"'
# --- 21c: a stranded window is the alarm state (the step that
# measured it files and reds itself); the record marks it at info
# level and exits 0 ---
output=$(env "${BASE_ENV[@]}" \
  CANARY_STATUS="pass" RUN_COUNT="100" \
  STRANDED_CHECK_STATUS="stranded" STRANDED_CHECK_RUN_COUNT="2" \
  STRANDED_CHECK_ACTION="issue" \
  "$SCRIPT" canary-summary 2>&1)
code=$?
assert_exit_code "canary-summary stranded-check detected exit" 0 "$code"
assert_contains "canary-summary stranded-check detected line" "$output" \
  '"stranded_check_status":"stranded","stranded_check_run_count":"2","stranded_check_action":"issue"'
# --- 21d: a dead stranded-check query reds the record's step ---
output=$(env "${BASE_ENV[@]}" \
  CANARY_STATUS="pass" RUN_COUNT="100" \
  STRANDED_CHECK_STATUS="query_error" STRANDED_CHECK_RUN_COUNT="unknown" \
  "$SCRIPT" canary-summary 2>&1)
code=$?
assert_exit_code "canary-summary stranded-check dead-query exit" 1 "$code"
assert_contains "canary-summary stranded-check dead-query line" "$output" \
  '"stranded_check_status":"query_error"'
# --- 21e: incoherent status/count bindings fail fast ---
output=$(env "${BASE_ENV[@]}" \
  CANARY_STATUS="pass" RUN_COUNT="100" \
  STRANDED_CHECK_STATUS="clean" STRANDED_CHECK_RUN_COUNT="4" \
  "$SCRIPT" canary-summary 2>&1)
code=$?
assert_exit_code "canary-summary stranded-check incoherent clean exit" 1 "$code"
assert_contains "canary-summary stranded-check incoherent clean message" "$output" \
  "STRANDED_CHECK_STATUS 'clean' with STRANDED_CHECK_RUN_COUNT '4'"
output=$(env "${BASE_ENV[@]}" \
  CANARY_STATUS="pass" RUN_COUNT="100" \
  STRANDED_CHECK_STATUS="stranded" STRANDED_CHECK_RUN_COUNT="0" \
  "$SCRIPT" canary-summary 2>&1)
code=$?
assert_exit_code "canary-summary stranded-check incoherent stranded exit" 1 "$code"
assert_contains "canary-summary stranded-check incoherent stranded message" "$output" \
  "STRANDED_CHECK_STATUS 'stranded' with STRANDED_CHECK_RUN_COUNT '0'"
output=$(env "${BASE_ENV[@]}" \
  CANARY_STATUS="pass" RUN_COUNT="100" \
  STRANDED_CHECK_STATUS="query_error" STRANDED_CHECK_RUN_COUNT="0" \
  "$SCRIPT" canary-summary 2>&1)
code=$?
assert_exit_code "canary-summary stranded-check incoherent query-error exit" 1 "$code"
assert_contains "canary-summary stranded-check incoherent query-error message" "$output" \
  "STRANDED_CHECK_STATUS 'query_error' with STRANDED_CHECK_RUN_COUNT '0' (expected unknown)"
# --- 21f: a non-integer count fails fast ---
output=$(env "${BASE_ENV[@]}" \
  CANARY_STATUS="pass" RUN_COUNT="100" \
  STRANDED_CHECK_STATUS="stranded" STRANDED_CHECK_RUN_COUNT="two" \
  "$SCRIPT" canary-summary 2>&1)
code=$?
assert_exit_code "canary-summary stranded-check non-integer count exit" 1 "$code"
assert_contains "canary-summary stranded-check non-integer count message" "$output" \
  "STRANDED_CHECK_RUN_COUNT must be a non-negative integer or 'unknown', got 'two'"
assert_not_contains "canary-summary stranded-check non-integer count no record" "$output" \
  "CANARY_SUMMARY: {"
# --- 21g: out-of-vocabulary status and action fail fast ---
output=$(env "${BASE_ENV[@]}" \
  CANARY_STATUS="pass" RUN_COUNT="100" STRANDED_CHECK_STATUS="bogus" \
  "$SCRIPT" canary-summary 2>&1)
code=$?
assert_exit_code "canary-summary stranded-check bogus status exit" 1 "$code"
assert_contains "canary-summary stranded-check bogus status message" "$output" \
  "STRANDED_CHECK_STATUS 'bogus' is not in the stranded-check vocabulary"
assert_not_contains "canary-summary stranded-check bogus status no record" "$output" \
  "CANARY_SUMMARY: {"
output=$(env "${BASE_ENV[@]}" \
  CANARY_STATUS="pass" RUN_COUNT="100" STRANDED_CHECK_ACTION="cancel_clean" \
  "$SCRIPT" canary-summary 2>&1)
code=$?
assert_exit_code "canary-summary stranded-check bogus action exit" 1 "$code"
assert_contains "canary-summary stranded-check bogus action message" "$output" \
  "STRANDED_CHECK_ACTION must be one of none|issue|comment|unknown (got 'cancel_clean')"
assert_not_contains "canary-summary stranded-check bogus action no record" "$output" \
  "CANARY_SUMMARY: {"
# --- 21h: status/action coherence, the broken-hand-off class ---
output=$(env "${BASE_ENV[@]}" \
  CANARY_STATUS="pass" RUN_COUNT="100" \
  STRANDED_CHECK_STATUS="clean" STRANDED_CHECK_RUN_COUNT="0" \
  STRANDED_CHECK_ACTION="issue" \
  "$SCRIPT" canary-summary 2>&1)
code=$?
assert_exit_code "canary-summary stranded-check clean-issue exit" 1 "$code"
assert_contains "canary-summary stranded-check clean-issue message" "$output" \
  "a clean STRANDED_CHECK_STATUS requires STRANDED_CHECK_ACTION none (got 'issue')"
output=$(env "${BASE_ENV[@]}" \
  CANARY_STATUS="pass" RUN_COUNT="100" \
  STRANDED_CHECK_STATUS="stranded" STRANDED_CHECK_RUN_COUNT="2" \
  STRANDED_CHECK_ACTION="none" \
  "$SCRIPT" canary-summary 2>&1)
code=$?
assert_exit_code "canary-summary stranded-check stranded-none exit" 1 "$code"
assert_contains "canary-summary stranded-check stranded-none message" "$output" \
  "a stranded STRANDED_CHECK_STATUS requires a filing STRANDED_CHECK_ACTION, not none (got 'none')"
output=$(env "${BASE_ENV[@]}" \
  CANARY_STATUS="pass" RUN_COUNT="100" \
  STRANDED_CHECK_STATUS="query_error" STRANDED_CHECK_RUN_COUNT="unknown" \
  STRANDED_CHECK_ACTION="comment" \
  "$SCRIPT" canary-summary 2>&1)
code=$?
assert_exit_code "canary-summary stranded-check query-error-comment exit" 1 "$code"
assert_contains "canary-summary stranded-check query-error-comment message" "$output" \
  "a query_error STRANDED_CHECK_STATUS requires the STRANDED_CHECK_ACTION literal unknown (got 'comment')"
# An unknown status keeps any action (the unbound-measurement case).
output=$(env "${BASE_ENV[@]}" \
  CANARY_STATUS="pass" RUN_COUNT="100" STRANDED_CHECK_ACTION="comment" \
  "$SCRIPT" canary-summary 2>&1)
code=$?
assert_exit_code "canary-summary stranded-check unknown-status exit" 0 "$code"
assert_contains "canary-summary stranded-check unknown-status line" "$output" \
  '"stranded_check_status":"unknown","stranded_check_run_count":"unknown","stranded_check_action":"comment"'
# --- 21i: the pre-ninth-window fully-bound record - eight bound
# windows (the ninth, cancelled-failure, emits unbound; 23i binds all nine) ---
output=$(env "${BASE_ENV[@]}" \
  CANARY_STATUS="pass" RUN_COUNT="153" CANARY_ACTION="none" \
  PATROL_LIVENESS="success" \
  WEEKLY_FRESH="4" WEEKLY_STALE="0" WEEKLY_ERROR="0" \
  ALERT_FAILURE_STATUS="failing" ALERT_FAILURE_COUNT="2" \
  ALERT_FAILURE_STARTUP_COUNT="1" ALERT_FAILURE_ACTION="comment" \
  STUCK_STATUS="clean" STUCK_RUN_COUNT="0" STUCK_ACTION="none" \
  EVENT_CALLER_STATUS="detected" EVENT_CALLER_RUN_COUNT="4" \
  EVENT_CALLER_ACTION="comment" \
  STRANDED_CHECK_STATUS="stranded" STRANDED_CHECK_RUN_COUNT="2" \
  STRANDED_CHECK_ACTION="comment" \
  STUCK_INPROGRESS_STATUS="stuck" STUCK_INPROGRESS_RUN_COUNT="1" \
  STUCK_INPROGRESS_ACTION="issue" \
  "$SCRIPT" canary-summary 2>&1)
code=$?
assert_exit_code "canary-summary all-legs-plus-stranded-check exit" 0 "$code"
assert_contains "canary-summary all-legs-plus-stranded-check line" "$output" \
  'CANARY_SUMMARY: {"status":"pass","run_count":"153","patrol_liveness":"success","patrol_liveness_action":"unknown","weekly_fresh":"4","weekly_stale":"0","weekly_error":"0","alert_failure_status":"failing","alert_failure_count":"2","alert_failure_startup_count":"1","alert_failure_action":"comment","stuck_status":"clean","stuck_run_count":"0","stuck_action":"none","event_caller_status":"detected","event_caller_run_count":"4","event_caller_action":"comment","stranded_check_status":"stranded","stranded_check_run_count":"2","stranded_check_action":"comment","stuck_inprogress_status":"stuck","stuck_inprogress_run_count":"1","stuck_inprogress_action":"issue","cancelled_failure_status":"unknown","cancelled_failure_run_count":"unknown","cancelled_failure_action":"unknown","push_dispatch_status":"unknown","push_dispatch_run_count":"unknown","push_dispatch_action":"unknown","window_hours":24,"action":"none"}'
# --- 21j: the step-summary table gains the three new columns ---
summary_file="$work_dir/step-summary-stranded-check.md"
: > "$summary_file"
env "${BASE_ENV[@]}" \
  CANARY_STATUS="pass" RUN_COUNT="100" CANARY_ACTION="none" \
  STRANDED_CHECK_STATUS="stranded" STRANDED_CHECK_RUN_COUNT="2" \
  STRANDED_CHECK_ACTION="comment" \
  GITHUB_STEP_SUMMARY="$summary_file" \
  "$SCRIPT" canary-summary > /dev/null 2>&1
code=$?
assert_exit_code "canary-summary step-summary stranded-check exit" 0 "$code"
step_summary="$(cat "$summary_file")"
assert_contains "canary-summary step-summary stranded-check keys row" "$step_summary" \
  "| Event caller action | Stranded check status | Stranded check run count | Stranded check action | Stuck inprogress status | Stuck inprogress run count | Stuck inprogress action | Cancelled failure status | Cancelled failure run count | Cancelled failure action | Push dispatch status | Push dispatch run count | Push dispatch action | Window hours |"
assert_contains "canary-summary step-summary stranded-check cell" "$step_summary" \
  "| stranded | 2 | comment | unknown | unknown | unknown | unknown | unknown | unknown | unknown | unknown | unknown | 24 | none |"

# --- Case 22 (the stuck-inprogress legs, the #1019 family's
# finished-jobs residue member, issue #1251's workflow half): the
# stuck-inprogress-count mode of scripts/startup_failure_patrol.sh
# (the stuck-run family's second member) is invoked by the canary's
# stuck-inprogress step, whose outputs the summary step binds as
# STUCK_INPROGRESS_* - these tests hold the legs to the vocabulary
# and the coherence guards the stuck legs established. The status
# vocabulary mirrors the mode's own detected-state reading: "clean"
# (count zero), "stuck" (the alarm state, a non-zero count), and
# "query_error" (the dead query the summary step re-surfaces).
# --- 22a: the absent binding reads unknown, never clean ---
output=$(env "${BASE_ENV[@]}" \
  CANARY_STATUS="pass" RUN_COUNT="100" \
  "$SCRIPT" canary-summary 2>&1)
code=$?
assert_exit_code "canary-summary stuck-inprogress absent exit" 0 "$code"
assert_contains "canary-summary stuck-inprogress absent line" "$output" \
  '"stuck_inprogress_status":"unknown","stuck_inprogress_run_count":"unknown","stuck_inprogress_action":"unknown"'
# --- 22b: a measured clean window records the count and the
# did-nothing ---
output=$(env "${BASE_ENV[@]}" \
  CANARY_STATUS="pass" RUN_COUNT="100" \
  STUCK_INPROGRESS_STATUS="clean" STUCK_INPROGRESS_RUN_COUNT="0" \
  STUCK_INPROGRESS_ACTION="none" \
  "$SCRIPT" canary-summary 2>&1)
code=$?
assert_exit_code "canary-summary stuck-inprogress clean exit" 0 "$code"
assert_contains "canary-summary stuck-inprogress clean line" "$output" \
  '"stuck_inprogress_status":"clean","stuck_inprogress_run_count":"0","stuck_inprogress_action":"none"'
# --- 22c: a stuck window is the alarm state (the step that
# measured it files and reds itself); the record marks it at info
# level and exits 0 ---
output=$(env "${BASE_ENV[@]}" \
  CANARY_STATUS="pass" RUN_COUNT="100" \
  STUCK_INPROGRESS_STATUS="stuck" STUCK_INPROGRESS_RUN_COUNT="2" \
  STUCK_INPROGRESS_ACTION="issue" \
  "$SCRIPT" canary-summary 2>&1)
code=$?
assert_exit_code "canary-summary stuck-inprogress detected exit" 0 "$code"
assert_contains "canary-summary stuck-inprogress detected line" "$output" \
  '"stuck_inprogress_status":"stuck","stuck_inprogress_run_count":"2","stuck_inprogress_action":"issue"'
# --- 22d: a dead stuck-inprogress query reds the record's step ---
output=$(env "${BASE_ENV[@]}" \
  CANARY_STATUS="pass" RUN_COUNT="100" \
  STUCK_INPROGRESS_STATUS="query_error" STUCK_INPROGRESS_RUN_COUNT="unknown" \
  "$SCRIPT" canary-summary 2>&1)
code=$?
assert_exit_code "canary-summary stuck-inprogress dead-query exit" 1 "$code"
assert_contains "canary-summary stuck-inprogress dead-query line" "$output" \
  '"stuck_inprogress_status":"query_error"'
# --- 22e: incoherent status/count bindings fail fast ---
output=$(env "${BASE_ENV[@]}" \
  CANARY_STATUS="pass" RUN_COUNT="100" \
  STUCK_INPROGRESS_STATUS="clean" STUCK_INPROGRESS_RUN_COUNT="4" \
  "$SCRIPT" canary-summary 2>&1)
code=$?
assert_exit_code "canary-summary stuck-inprogress incoherent clean exit" 1 "$code"
assert_contains "canary-summary stuck-inprogress incoherent clean message" "$output" \
  "STUCK_INPROGRESS_STATUS 'clean' with STUCK_INPROGRESS_RUN_COUNT '4'"
output=$(env "${BASE_ENV[@]}" \
  CANARY_STATUS="pass" RUN_COUNT="100" \
  STUCK_INPROGRESS_STATUS="stuck" STUCK_INPROGRESS_RUN_COUNT="0" \
  "$SCRIPT" canary-summary 2>&1)
code=$?
assert_exit_code "canary-summary stuck-inprogress incoherent stuck exit" 1 "$code"
assert_contains "canary-summary stuck-inprogress incoherent stuck message" "$output" \
  "STUCK_INPROGRESS_STATUS 'stuck' with STUCK_INPROGRESS_RUN_COUNT '0'"
output=$(env "${BASE_ENV[@]}" \
  CANARY_STATUS="pass" RUN_COUNT="100" \
  STUCK_INPROGRESS_STATUS="query_error" STUCK_INPROGRESS_RUN_COUNT="0" \
  "$SCRIPT" canary-summary 2>&1)
code=$?
assert_exit_code "canary-summary stuck-inprogress incoherent query-error exit" 1 "$code"
assert_contains "canary-summary stuck-inprogress incoherent query-error message" "$output" \
  "STUCK_INPROGRESS_STATUS 'query_error' with STUCK_INPROGRESS_RUN_COUNT '0' (expected unknown)"
# --- 22f: a non-integer count fails fast ---
output=$(env "${BASE_ENV[@]}" \
  CANARY_STATUS="pass" RUN_COUNT="100" \
  STUCK_INPROGRESS_STATUS="stuck" STUCK_INPROGRESS_RUN_COUNT="two" \
  "$SCRIPT" canary-summary 2>&1)
code=$?
assert_exit_code "canary-summary stuck-inprogress non-integer count exit" 1 "$code"
assert_contains "canary-summary stuck-inprogress non-integer count message" "$output" \
  "STUCK_INPROGRESS_RUN_COUNT must be a non-negative integer or 'unknown', got 'two'"
assert_not_contains "canary-summary stuck-inprogress non-integer count no record" "$output" \
  "CANARY_SUMMARY: {"
# --- 22g: out-of-vocabulary status and action fail fast ---
output=$(env "${BASE_ENV[@]}" \
  CANARY_STATUS="pass" RUN_COUNT="100" STUCK_INPROGRESS_STATUS="bogus" \
  "$SCRIPT" canary-summary 2>&1)
code=$?
assert_exit_code "canary-summary stuck-inprogress bogus status exit" 1 "$code"
assert_contains "canary-summary stuck-inprogress bogus status message" "$output" \
  "STUCK_INPROGRESS_STATUS 'bogus' is not in the stuck-inprogress vocabulary"
assert_not_contains "canary-summary stuck-inprogress bogus status no record" "$output" \
  "CANARY_SUMMARY: {"
output=$(env "${BASE_ENV[@]}" \
  CANARY_STATUS="pass" RUN_COUNT="100" STUCK_INPROGRESS_ACTION="cancel_clean" \
  "$SCRIPT" canary-summary 2>&1)
code=$?
assert_exit_code "canary-summary stuck-inprogress bogus action exit" 1 "$code"
assert_contains "canary-summary stuck-inprogress bogus action message" "$output" \
  "STUCK_INPROGRESS_ACTION must be one of none|issue|comment|unknown (got 'cancel_clean')"
assert_not_contains "canary-summary stuck-inprogress bogus action no record" "$output" \
  "CANARY_SUMMARY: {"
# --- 22h: status/action coherence, the broken-hand-off class ---
output=$(env "${BASE_ENV[@]}" \
  CANARY_STATUS="pass" RUN_COUNT="100" \
  STUCK_INPROGRESS_STATUS="clean" STUCK_INPROGRESS_RUN_COUNT="0" \
  STUCK_INPROGRESS_ACTION="issue" \
  "$SCRIPT" canary-summary 2>&1)
code=$?
assert_exit_code "canary-summary stuck-inprogress clean-issue exit" 1 "$code"
assert_contains "canary-summary stuck-inprogress clean-issue message" "$output" \
  "a clean STUCK_INPROGRESS_STATUS requires STUCK_INPROGRESS_ACTION none (got 'issue')"
output=$(env "${BASE_ENV[@]}" \
  CANARY_STATUS="pass" RUN_COUNT="100" \
  STUCK_INPROGRESS_STATUS="stuck" STUCK_INPROGRESS_RUN_COUNT="2" \
  STUCK_INPROGRESS_ACTION="none" \
  "$SCRIPT" canary-summary 2>&1)
code=$?
assert_exit_code "canary-summary stuck-inprogress stuck-none exit" 1 "$code"
assert_contains "canary-summary stuck-inprogress stuck-none message" "$output" \
  "a stuck STUCK_INPROGRESS_STATUS requires a filing STUCK_INPROGRESS_ACTION, not none (got 'none')"
output=$(env "${BASE_ENV[@]}" \
  CANARY_STATUS="pass" RUN_COUNT="100" \
  STUCK_INPROGRESS_STATUS="query_error" STUCK_INPROGRESS_RUN_COUNT="unknown" \
  STUCK_INPROGRESS_ACTION="comment" \
  "$SCRIPT" canary-summary 2>&1)
code=$?
assert_exit_code "canary-summary stuck-inprogress query-error-comment exit" 1 "$code"
assert_contains "canary-summary stuck-inprogress query-error-comment message" "$output" \
  "a query_error STUCK_INPROGRESS_STATUS requires the STUCK_INPROGRESS_ACTION literal unknown (got 'comment')"
# An unknown status keeps any action (the unbound-measurement case).
output=$(env "${BASE_ENV[@]}" \
  CANARY_STATUS="pass" RUN_COUNT="100" STUCK_INPROGRESS_ACTION="comment" \
  "$SCRIPT" canary-summary 2>&1)
code=$?
assert_exit_code "canary-summary stuck-inprogress unknown-status exit" 0 "$code"
assert_contains "canary-summary stuck-inprogress unknown-status line" "$output" \
  '"stuck_inprogress_status":"unknown","stuck_inprogress_run_count":"unknown","stuck_inprogress_action":"comment"'
# --- 22i: the step-summary table gains the three new columns ---
summary_file="$work_dir/step-summary-stuck-inprogress.md"
: > "$summary_file"
env "${BASE_ENV[@]}" \
  CANARY_STATUS="pass" RUN_COUNT="100" CANARY_ACTION="none" \
  STUCK_INPROGRESS_STATUS="stuck" STUCK_INPROGRESS_RUN_COUNT="2" \
  STUCK_INPROGRESS_ACTION="comment" \
  GITHUB_STEP_SUMMARY="$summary_file" \
  "$SCRIPT" canary-summary > /dev/null 2>&1
code=$?
assert_exit_code "canary-summary step-summary stuck-inprogress exit" 0 "$code"
step_summary="$(cat "$summary_file")"
assert_contains "canary-summary step-summary stuck-inprogress keys row" "$step_summary" \
  "| Stranded check action | Stuck inprogress status | Stuck inprogress run count | Stuck inprogress action | Cancelled failure status | Cancelled failure run count | Cancelled failure action | Push dispatch status | Push dispatch run count | Push dispatch action | Window hours |"
assert_contains "canary-summary step-summary stuck-inprogress cell" "$step_summary" \
  "| stuck | 2 | comment | unknown | unknown | unknown | unknown | unknown | unknown | 24 | none |"

# --- Case 23 (the cancelled-failure legs, the #1019 family's
# twin-push blind-spot member, issue #1266's workflow half): the
# cancelled-failure-count mode of scripts/startup_failure_patrol.sh
# (the cancelled-run-with-failing-jobs class) is invoked by the
# canary's cancelled-failure step, whose outputs the summary step
# binds as CANCELLED_FAILURE_* - these tests hold the legs to the
# vocabulary and the coherence guards the stuck legs established.
# The status vocabulary mirrors the mode's own detected-state
# reading: "clean" (count zero), "detected" (the alarm state, a
# non-zero count of cancelled main runs hiding a failing job), and
# "query_error" (the dead query the summary step re-surfaces).
# --- 23a: the absent binding reads unknown, never clean ---
output=$(env "${BASE_ENV[@]}" \
  CANARY_STATUS="pass" RUN_COUNT="100" \
  "$SCRIPT" canary-summary 2>&1)
code=$?
assert_exit_code "canary-summary cancelled-failure absent exit" 0 "$code"
assert_contains "canary-summary cancelled-failure absent line" "$output" \
  '"cancelled_failure_status":"unknown","cancelled_failure_run_count":"unknown","cancelled_failure_action":"unknown"'
# --- 23b: a measured clean window records the count and the
# did-nothing ---
output=$(env "${BASE_ENV[@]}" \
  CANARY_STATUS="pass" RUN_COUNT="100" \
  CANCELLED_FAILURE_STATUS="clean" CANCELLED_FAILURE_RUN_COUNT="0" \
  CANCELLED_FAILURE_ACTION="none" \
  "$SCRIPT" canary-summary 2>&1)
code=$?
assert_exit_code "canary-summary cancelled-failure clean exit" 0 "$code"
assert_contains "canary-summary cancelled-failure clean line" "$output" \
  '"cancelled_failure_status":"clean","cancelled_failure_run_count":"0","cancelled_failure_action":"none"'
# --- 23c: a detected window is the alarm state (the step that
# measured it files and reds itself); the record marks it at info
# level and exits 0 ---
output=$(env "${BASE_ENV[@]}" \
  CANARY_STATUS="pass" RUN_COUNT="100" \
  CANCELLED_FAILURE_STATUS="detected" CANCELLED_FAILURE_RUN_COUNT="1" \
  CANCELLED_FAILURE_ACTION="issue" \
  "$SCRIPT" canary-summary 2>&1)
code=$?
assert_exit_code "canary-summary cancelled-failure detected exit" 0 "$code"
assert_contains "canary-summary cancelled-failure detected line" "$output" \
  '"cancelled_failure_status":"detected","cancelled_failure_run_count":"1","cancelled_failure_action":"issue"'
# --- 23d: a dead cancelled-failure query reds the record's step ---
output=$(env "${BASE_ENV[@]}" \
  CANARY_STATUS="pass" RUN_COUNT="100" \
  CANCELLED_FAILURE_STATUS="query_error" CANCELLED_FAILURE_RUN_COUNT="unknown" \
  "$SCRIPT" canary-summary 2>&1)
code=$?
assert_exit_code "canary-summary cancelled-failure dead-query exit" 1 "$code"
assert_contains "canary-summary cancelled-failure dead-query line" "$output" \
  '"cancelled_failure_status":"query_error"'
# --- 23e: incoherent status/count bindings fail fast ---
output=$(env "${BASE_ENV[@]}" \
  CANARY_STATUS="pass" RUN_COUNT="100" \
  CANCELLED_FAILURE_STATUS="clean" CANCELLED_FAILURE_RUN_COUNT="2" \
  "$SCRIPT" canary-summary 2>&1)
code=$?
assert_exit_code "canary-summary cancelled-failure incoherent-count exit" 1 "$code"
assert_contains "canary-summary cancelled-failure incoherent-count message" "$output" \
  "CANCELLED_FAILURE_STATUS 'clean' with CANCELLED_FAILURE_RUN_COUNT '2' (expected 0) would emit an incoherent record"
# --- 23f: a measured detected status requires a filing action ---
output=$(env "${BASE_ENV[@]}" \
  CANARY_STATUS="pass" RUN_COUNT="100" \
  CANCELLED_FAILURE_STATUS="detected" CANCELLED_FAILURE_RUN_COUNT="1" \
  CANCELLED_FAILURE_ACTION="none" \
  "$SCRIPT" canary-summary 2>&1)
code=$?
assert_exit_code "canary-summary cancelled-failure none-action exit" 1 "$code"
assert_contains "canary-summary cancelled-failure none-action message" "$output" \
  "a detected CANCELLED_FAILURE_STATUS requires a filing CANCELLED_FAILURE_ACTION, not none (got 'none')"
# --- 23g: out-of-vocabulary status fails fast ---
output=$(env "${BASE_ENV[@]}" \
  CANARY_STATUS="pass" RUN_COUNT="100" \
  CANCELLED_FAILURE_STATUS="failing" \
  "$SCRIPT" canary-summary 2>&1)
code=$?
assert_exit_code "canary-summary cancelled-failure out-of-vocabulary exit" 1 "$code"
assert_contains "canary-summary cancelled-failure out-of-vocabulary message" "$output" \
  "CANCELLED_FAILURE_STATUS 'failing' is not in the cancelled-failure vocabulary (clean|detected|query_error) or 'unknown'"
# --- 23h: a query_error status requires the action literal unknown ---
output=$(env "${BASE_ENV[@]}" \
  CANARY_STATUS="pass" RUN_COUNT="100" \
  CANCELLED_FAILURE_STATUS="query_error" CANCELLED_FAILURE_ACTION="none" \
  "$SCRIPT" canary-summary 2>&1)
code=$?
assert_exit_code "canary-summary cancelled-failure query-error-action exit" 1 "$code"
assert_contains "canary-summary cancelled-failure query-error-action message" "$output" \
  "a query_error CANCELLED_FAILURE_STATUS requires the CANCELLED_FAILURE_ACTION literal unknown (got 'none')"
# --- 23i: the fully-bound record, all nine windows ---
output=$(env "${BASE_ENV[@]}" \
  CANCELLED_FAILURE_STATUS="detected" CANCELLED_FAILURE_RUN_COUNT="1" \
  CANCELLED_FAILURE_ACTION="comment" \
  CANARY_STATUS="pass" RUN_COUNT="153" CANARY_ACTION="none" \
  PATROL_LIVENESS="success" \
  WEEKLY_FRESH="4" WEEKLY_STALE="0" WEEKLY_ERROR="0" \
  STUCK_INPROGRESS_STATUS="stuck" STUCK_INPROGRESS_RUN_COUNT="1" \
  STUCK_INPROGRESS_ACTION="issue" \
  STRANDED_CHECK_STATUS="stranded" STRANDED_CHECK_RUN_COUNT="2" \
  STRANDED_CHECK_ACTION="comment" \
  EVENT_CALLER_STATUS="detected" EVENT_CALLER_RUN_COUNT="4" \
  EVENT_CALLER_ACTION="comment" \
  ALERT_FAILURE_STATUS="failing" ALERT_FAILURE_COUNT="2" \
  ALERT_FAILURE_STARTUP_COUNT="1" ALERT_FAILURE_ACTION="comment" \
  STUCK_STATUS="clean" STUCK_RUN_COUNT="0" STUCK_ACTION="none" \
  "$SCRIPT" canary-summary 2>&1)
code=$?
assert_exit_code "canary-summary all-legs-plus-cancelled-failure exit" 0 "$code"
assert_contains "canary-summary all-legs-plus-cancelled-failure line" "$output" \
  'CANARY_SUMMARY: {"status":"pass","run_count":"153","patrol_liveness":"success","patrol_liveness_action":"unknown","weekly_fresh":"4","weekly_stale":"0","weekly_error":"0","alert_failure_status":"failing","alert_failure_count":"2","alert_failure_startup_count":"1","alert_failure_action":"comment","stuck_status":"clean","stuck_run_count":"0","stuck_action":"none","event_caller_status":"detected","event_caller_run_count":"4","event_caller_action":"comment","stranded_check_status":"stranded","stranded_check_run_count":"2","stranded_check_action":"comment","stuck_inprogress_status":"stuck","stuck_inprogress_run_count":"1","stuck_inprogress_action":"issue","cancelled_failure_status":"detected","cancelled_failure_run_count":"1","cancelled_failure_action":"comment","push_dispatch_status":"unknown","push_dispatch_run_count":"unknown","push_dispatch_action":"unknown","window_hours":24,"action":"none"}'
# --- 23j: the step-summary table gains the three new columns ---
summary_file="$work_dir/step-summary-cancelled-failure.md"
: > "$summary_file"
env "${BASE_ENV[@]}" \
  CANARY_STATUS="pass" RUN_COUNT="100" CANARY_ACTION="none" \
  CANCELLED_FAILURE_STATUS="detected" CANCELLED_FAILURE_RUN_COUNT="1" \
  CANCELLED_FAILURE_ACTION="issue" \
  GITHUB_STEP_SUMMARY="$summary_file" \
  "$SCRIPT" canary-summary > /dev/null 2>&1
code=$?
assert_exit_code "canary-summary step-summary cancelled-failure exit" 0 "$code"
step_summary="$(cat "$summary_file")"
assert_contains "canary-summary step-summary cancelled-failure keys row" "$step_summary" \
  "| Stuck inprogress action | Cancelled failure status | Cancelled failure run count | Cancelled failure action | Push dispatch status | Push dispatch run count | Push dispatch action | Window hours |"
assert_contains "canary-summary step-summary cancelled-failure cell" "$step_summary" \
  "| detected | 1 | issue | unknown | unknown | unknown | 24 | none |"

if [ "$fail_count" -gt 0 ]; then
  echo "$fail_count assertion(s) failed"
  exit 1
fi
echo "All workflow_failure_notify.sh canary-summary assertions passed"

# --- Case 24 (the push-dispatch legs, the #1019 family's
# push-dispatch member, issue #1294's workflow half): the
# push-dispatch-failure-count mode of scripts/startup_failure_patrol.sh
# (the push/dispatch startup_failure class) is invoked by the canary's
# push-dispatch step, whose outputs the summary step binds - the legs
# carry the same vocabulary, status/count and status/action coherence
# the cancelled-failure legs established. These arms exercise the new
# guards' pass and refusal paths (the coverage the landing's own CI
# run measured missing: canary-summary.sh fell to 82.61 without them).
#
# 24a: a clean measured window (count zero, action none) exits 0 and
# the record carries the three legs.
output=$(env "${BASE_ENV[@]}" \
  CANARY_STATUS="pass" RUN_COUNT="100" CANARY_ACTION="none" \
  PUSH_DISPATCH_STATUS="clean" PUSH_DISPATCH_RUN_COUNT="0" \
  PUSH_DISPATCH_ACTION="none" \
  "$SCRIPT" canary-summary 2>&1)
code=$?
assert_exit_code "canary-summary push-dispatch clean exit" 0 "$code"
assert_contains "canary-summary push-dispatch clean line" "$output" \
  '"push_dispatch_status":"clean","push_dispatch_run_count":"0","push_dispatch_action":"none"'

# 24b: a detected window (non-zero count, filing action) exits 0 (the
# alarm belongs to the step that filed it).
output=$(env "${BASE_ENV[@]}" \
  CANARY_STATUS="pass" RUN_COUNT="100" CANARY_ACTION="none" \
  PUSH_DISPATCH_STATUS="detected" PUSH_DISPATCH_RUN_COUNT="14" \
  PUSH_DISPATCH_ACTION="issue" \
  "$SCRIPT" canary-summary 2>&1)
code=$?
assert_exit_code "canary-summary push-dispatch detected exit" 0 "$code"
assert_contains "canary-summary push-dispatch detected line" "$output" \
  '"push_dispatch_status":"detected","push_dispatch_run_count":"14","push_dispatch_action":"issue"'

# 24c: a dead query (query_error status, unknown count, no action)
# emits the record then exits 1 so an if: always() summary step
# re-surfaces the sibling step's red.
output=$(env "${BASE_ENV[@]}" \
  CANARY_STATUS="pass" RUN_COUNT="100" CANARY_ACTION="none" \
  PUSH_DISPATCH_STATUS="query_error" PUSH_DISPATCH_RUN_COUNT="unknown" \
  PUSH_DISPATCH_ACTION="unknown" \
  "$SCRIPT" canary-summary 2>&1)
code=$?
assert_exit_code "canary-summary push-dispatch query-error exit" 1 "$code"
assert_contains "canary-summary push-dispatch query-error line" "$output" \
  '"push_dispatch_status":"query_error","push_dispatch_run_count":"unknown","push_dispatch_action":"unknown"'

# 24d: an out-of-vocabulary status is refused before any record.
output=$(env "${BASE_ENV[@]}" \
  CANARY_STATUS="pass" RUN_COUNT="100" CANARY_ACTION="none" \
  PUSH_DISPATCH_STATUS="green" PUSH_DISPATCH_RUN_COUNT="0" \
  PUSH_DISPATCH_ACTION="none" \
  "$SCRIPT" canary-summary 2>&1)
code=$?
assert_exit_code "canary-summary push-dispatch bad-status exit" 1 "$code"
assert_contains "canary-summary push-dispatch bad-status message" "$output" \
  "PUSH_DISPATCH_STATUS 'green' is not in the push-dispatch vocabulary"
assert_not_contains "canary-summary push-dispatch bad-status prints no record" "$output" "CANARY_SUMMARY:"

# 24e: an out-of-vocabulary action is refused before any record.
output=$(env "${BASE_ENV[@]}" \
  CANARY_STATUS="pass" RUN_COUNT="100" CANARY_ACTION="none" \
  PUSH_DISPATCH_STATUS="detected" PUSH_DISPATCH_RUN_COUNT="1" \
  PUSH_DISPATCH_ACTION="filed" \
  "$SCRIPT" canary-summary 2>&1)
code=$?
assert_exit_code "canary-summary push-dispatch bad-action exit" 1 "$code"
assert_contains "canary-summary push-dispatch bad-action message" "$output" \
  "PUSH_DISPATCH_ACTION must be one of none|issue|comment|unknown"
assert_not_contains "canary-summary push-dispatch bad-action prints no record" "$output" "CANARY_SUMMARY:"

# 24f: a non-integer count is refused before any record.
output=$(env "${BASE_ENV[@]}" \
  CANARY_STATUS="pass" RUN_COUNT="100" CANARY_ACTION="none" \
  PUSH_DISPATCH_STATUS="detected" PUSH_DISPATCH_RUN_COUNT="fourteen" \
  PUSH_DISPATCH_ACTION="issue" \
  "$SCRIPT" canary-summary 2>&1)
code=$?
assert_exit_code "canary-summary push-dispatch bad-count exit" 1 "$code"
assert_contains "canary-summary push-dispatch bad-count message" "$output" \
  "PUSH_DISPATCH_RUN_COUNT must be a non-negative integer or 'unknown'"

# 24g: the status/count coherence (clean requires zero).
output=$(env "${BASE_ENV[@]}" \
  CANARY_STATUS="pass" RUN_COUNT="100" CANARY_ACTION="none" \
  PUSH_DISPATCH_STATUS="clean" PUSH_DISPATCH_RUN_COUNT="3" \
  PUSH_DISPATCH_ACTION="none" \
  "$SCRIPT" canary-summary 2>&1)
code=$?
assert_exit_code "canary-summary push-dispatch clean-count coherence exit" 1 "$code"
assert_contains "canary-summary push-dispatch clean-count coherence message" "$output" \
  "PUSH_DISPATCH_STATUS 'clean' with PUSH_DISPATCH_RUN_COUNT '3' (expected 0)"

# 24h: the status/count coherence (detected requires non-zero).
output=$(env "${BASE_ENV[@]}" \
  CANARY_STATUS="pass" RUN_COUNT="100" CANARY_ACTION="none" \
  PUSH_DISPATCH_STATUS="detected" PUSH_DISPATCH_RUN_COUNT="0" \
  PUSH_DISPATCH_ACTION="issue" \
  "$SCRIPT" canary-summary 2>&1)
code=$?
assert_exit_code "canary-summary push-dispatch detected-zero coherence exit" 1 "$code"
assert_contains "canary-summary push-dispatch detected-zero coherence message" "$output" \
  "PUSH_DISPATCH_STATUS 'detected' with PUSH_DISPATCH_RUN_COUNT '0'"

# 24i: the status/action coherence (clean requires none).
output=$(env "${BASE_ENV[@]}" \
  CANARY_STATUS="pass" RUN_COUNT="100" CANARY_ACTION="none" \
  PUSH_DISPATCH_STATUS="clean" PUSH_DISPATCH_RUN_COUNT="0" \
  PUSH_DISPATCH_ACTION="comment" \
  "$SCRIPT" canary-summary 2>&1)
code=$?
assert_exit_code "canary-summary push-dispatch clean-action coherence exit" 1 "$code"
assert_contains "canary-summary push-dispatch clean-action coherence message" "$output" \
  "a clean PUSH_DISPATCH_STATUS requires PUSH_DISPATCH_ACTION none (got 'comment')"

# 24j: the status/action coherence (detected requires a filing action).
output=$(env "${BASE_ENV[@]}" \
  CANARY_STATUS="pass" RUN_COUNT="100" CANARY_ACTION="none" \
  PUSH_DISPATCH_STATUS="detected" PUSH_DISPATCH_RUN_COUNT="1" \
  PUSH_DISPATCH_ACTION="none" \
  "$SCRIPT" canary-summary 2>&1)
code=$?
assert_exit_code "canary-summary push-dispatch detected-action coherence exit" 1 "$code"
assert_contains "canary-summary push-dispatch detected-action coherence message" "$output" \
  "a detected PUSH_DISPATCH_STATUS requires a filing PUSH_DISPATCH_ACTION, not none (got 'none')"

# 24k: the status/action coherence (query_error requires the literal
# unknown).
output=$(env "${BASE_ENV[@]}" \
  CANARY_STATUS="pass" RUN_COUNT="100" CANARY_ACTION="none" \
  PUSH_DISPATCH_STATUS="query_error" PUSH_DISPATCH_RUN_COUNT="unknown" \
  PUSH_DISPATCH_ACTION="none" \
  "$SCRIPT" canary-summary 2>&1)
code=$?
assert_exit_code "canary-summary push-dispatch query-error-action coherence exit" 1 "$code"
assert_contains "canary-summary push-dispatch query-error-action coherence message" "$output" \
  "a query_error PUSH_DISPATCH_STATUS requires the PUSH_DISPATCH_ACTION literal unknown (got 'none')"
