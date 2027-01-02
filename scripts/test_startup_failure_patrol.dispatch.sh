#!/usr/bin/env bash
# test_startup_failure_patrol.dispatch.sh - the dispatch family's slice
# of the startup-failure-patrol regression suite (issue #1213 split
# from the former single-file scripts/test_startup_failure_patrol.sh,
# check-for-check identical; the mcp #1806 shape). The dispatcher error contract: unknown mode, the unknown-mode message teaching every mode name, and the no-mode exit.
#
# Usage: scripts/test_startup_failure_patrol.dispatch.sh
# Exit status: 0 if all assertions pass, 1 otherwise.

# shellcheck source=scripts/startup_failure_patrol-helpers.sh
source "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/startup_failure_patrol-helpers.sh"


# --- error contract: unknown mode and no mode ---
output=$("$SCRIPT" bogus-mode 2>&1)
code=$?
assert_exit_code "unknown mode exit" 1 "$code"
assert_contains "unknown mode message" "$output" "unknown mode 'bogus-mode'"
# The unknown-mode message must teach the new mode's name so an
# operator who types a near-miss (stuck-queued, stuckqueued-count)
# finds the right one in the diagnostic.
assert_contains "unknown mode lists stuck-queued-count" "$output" "stuck-queued-count"
# The unknown-mode message must teach this mode's name too (the same
# operator-near-miss rule), and it does only if the `*)` arm's
# expected-mode string carries it - the mode-arm lockstep gate's
# third site enforces the same lockstep from the script side.
assert_contains "unknown mode lists event-caller-failure-count" "$output" "event-caller-failure-count"
# The unknown-mode message must teach the stranded-check mode's name
# too (the same operator-near-miss rule, the lockstep gate's third
# site).
assert_contains "unknown mode lists stranded-check-count" "$output" "stranded-check-count"
# The unknown-mode message must teach the stuck-inprogress mode's
# name too (the same operator-near-miss rule: an operator who types
# stuck-inprogress or stuckinprogress-count finds the right one in
# the diagnostic).
assert_contains "unknown mode lists stuck-inprogress-count" "$output" "stuck-inprogress-count"

# The unknown-mode message must teach the push-dispatch mode's name
# too (the same operator-near-miss rule: an operator who types
# pushdispatch-failure-count or push-failure-count finds the right
# one in the diagnostic).
assert_contains "unknown mode lists push-dispatch-failure-count" "$output" "push-dispatch-failure-count"

# --- no-mode (empty-argument) error contract: the dispatcher with no
# argument at all exits 1 naming the empty mode (restored here after
# the sc-block insertion dropped it - nothing else pins this shape:
# the unknown-mode case covers a bogus NON-empty mode only, and
# check_mode_arm_lockstep.py pins the error string's mode list, not
# the no-argument exit) ---
output=$("$SCRIPT" 2>&1)
code=$?
assert_exit_code "no mode exit" 1 "$code"
assert_contains "no mode message" "$output" "unknown mode ''"

finish "dispatch"
