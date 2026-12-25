#!/usr/bin/env bash
# test_startup_failure_patrol.clean-window.sh - the clean-window family's slice
# of the startup-failure-patrol regression suite (issue #1213 split
# from the former single-file scripts/test_startup_failure_patrol.sh,
# check-for-check identical; the mcp #1806 shape). The clean-window all-clear body the patrol posts on the open tracker.
#
# Usage: scripts/test_startup_failure_patrol.clean-window.sh
# Exit status: 0 if all assertions pass, 1 otherwise.
# shellcheck disable=SC2016  # literal backtick/markdown strings in single quotes, not variable expansion (the monolith's file-level disable, moved with the split)
# shellcheck source=scripts/startup_failure_patrol-helpers.sh
source "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/startup_failure_patrol-helpers.sh"

# --- clean-window-body: base case with a patrol URL ---
# The resolution half of the burst-tracking issue's close condition
# (#867): "closes when the burst clears and a patrol window reports a
# clean pass" had no detector - every patrol step used to be skipped on
# a clean window, so the issue waited forever for an all-clear the
# patrol never delivered. The body must name the clean window, the
# close condition, and leave closing to a human.
output=$(NOW="2026-12-07 04:00 UTC" \
  LOOKBACK_HOURS=26 REPOSITORY="kubestellar/homebrew-tap" \
  PATROL_RUN_URL="https://github.com/kubestellar/homebrew-tap/actions/runs/999" \
  "$SCRIPT" clean-window-body 2>&1)
code=$?
assert_exit_code "clean-window-body base exit" 0 "$code"
assert_contains "clean-window-body heading" "$output" \
  '## Clean window: pull_request_target startup_failure burst'
assert_contains "clean-window-body zero line" "$output" \
  'found **zero** `pull_request_target` workflow runs that concluded `startup_failure` in the last 26 hours'
assert_contains "clean-window-body repository row" "$output" \
  '| **Repository** | `kubestellar/homebrew-tap` |'
assert_contains "clean-window-body reported row" "$output" \
  '| **Clean window reported** | 2026-12-07 04:00 UTC |'
assert_contains "clean-window-body patrol-run row" "$output" \
  '| **Patrol run** | https://github.com/kubestellar/homebrew-tap/actions/runs/999 |'
assert_contains "clean-window-body close-condition sentence" "$output" \
  "the runbook's Closing the Loop section keeps the auto-filed burst issue open until the burst clears **and** a patrol window reports a clean pass"
assert_contains "clean-window-body human-closes wording" "$output" \
  'A maintainer can close this issue with this comment as the evidence'
assert_contains "clean-window-body does not self-close" "$output" \
  'the patrol deliberately does not close it itself'
assert_contains "clean-window-body footer" "$output" \
  'automatically created by the startup-failure patrol workflow'

# --- clean-window-body: lookback override carries through ---
output=$(NOW="2026-12-07 04:00 UTC" \
  LOOKBACK_HOURS=52 REPOSITORY="kubestellar/homebrew-tap" \
  "$SCRIPT" clean-window-body 2>&1)
code=$?
assert_exit_code "clean-window-body lookback exit" 0 "$code"
assert_contains "clean-window-body lookback line" "$output" \
  'in the last 52 hours'

# --- clean-window-body: missing REPOSITORY ---
output=$("$SCRIPT" clean-window-body 2>&1)
code=$?
assert_exit_code "clean-window-body missing env exit" 1 "$code"
assert_contains "clean-window-body missing env message" "$output" \
  'missing required env var REPOSITORY'

# --- clean-window-body: stays stdout-only (no summary leak) ---
# The workflow captures this mode's stdout into the comment body file,
# so a stray PATROL_SUMMARY line would land in the issue comment.
output=$(NOW="2026-12-07 04:00 UTC" \
  REPOSITORY="kubestellar/homebrew-tap" \
  "$SCRIPT" clean-window-body 2>&1)
code=$?
assert_exit_code "clean-window-body no-summary-leak exit" 0 "$code"
assert_not_contains "clean-window-body no-summary-leak" "$output" "PATROL_SUMMARY"

finish "clean-window"
