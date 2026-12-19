# shellcheck shell=bash
# shellcheck disable=SC2154  # the mode's env contract vars, mode, now, lookback_hours and the shared helpers are assigned by the dispatcher and patrol_lib.sh before this file is sourced; shellcheck cannot see across the source boundary
# patrol-summary mode of startup_failure_patrol.sh, split one file per mode
# (the #1077 notify-modes shape ported to the patrol dispatch). SOURCED by
# the dispatcher in scripts/startup_failure_patrol.sh after
# scripts/patrol-modes/patrol_lib.sh: it must never be executed
# standalone. The body below moved verbatim from the monolith's
# `patrol-summary` case arm (de-indented one level), and the mode's contract
# docs moved with it.
#   startup_failure_patrol.sh patrol-summary
#     Emits the single-line, machine-readable outcome record for the
#     patrol run itself: `PATROL_SUMMARY: {status,run_count,
#     lookback_hours,action}` via scripts/lib_emit_summary.sh (the
#     shared bash owner of the `*: {json}` CI summary wire contract),
#     plus the generic $GITHUB_STEP_SUMMARY table when that variable
#     is set. Called from the workflow's final `if: always()` step
#     (after the list, check, comment and issue steps) so the record
#     appears on every exit path and can report what the workflow did -
#     the same every-sibling-emits-one convention fuzz_summary.sh,
#     brew_ci_summary.sh, unittest_summary.sh and jscpd-ratchet.mjs
#     established (#544, #730, #726, #735, #811, #829). The patrol is
#     the only detector for the burst class, so its own outcome record
#     is the one place a silently skipped or failing patrol would

require REPOSITORY
require PATROL_STATUS
require RUN_COUNT
# The run-wide action leg's vocabulary guard (issue #1031, the
# same fail-fast contract the canary's STUCK_ACTION and
# CANARY_ACTION guards carry): a typo'd or renamed binding exits 1
# without emitting a record that reads as a run that happened. The
# case spelling mirrors PATROL_ACTION_VOCABULARY's members
# exactly, so the constant and the spelling cannot drift apart
# (a re-worded member changes both here and in the tests).
patrol_action="${PATROL_ACTION:-unknown}"
case "$patrol_action" in
  none|issue|comment|clean_window|skipped|unknown) ;;
  *)
    echo "startup_failure_patrol.sh: patrol-summary: PATROL_ACTION must be one of ${PATROL_ACTION_VOCABULARY} (got '${patrol_action}')" >&2
    exit 1
    ;;
esac
# The run-wide status/action pair coherence (issue #1031, the same
# broken-hand-off class the canary's status/action checks reject):
# a measured PATROL_STATUS pins what the run-wide action leg may
# say, because the workflow writes PATROL_ACTION on the exit path
# the burst window selected - the burst steps are gated on
# run_count != '0', the clean-window resolution step on
# run_count == '0', and both sit behind the list step's success.
# A pass window only reaches the arms that cannot have filed
# (none, or clean_window when an open tracker got its all-clear);
# a burst window always reaches a filing arm, so burst/none is
# the invisible-filing shape (a run that opened a tracker reading
# as an idle run in the one grep-able line) and burst/clean_window
# is a crossed binding; a query_error status never reached any
# burst step at all, so only the absent-binding unknown describes
# it - plus the documented word `skipped`, which the workflow's
# expression writes on the dead-query arm (the tap sibling's #855
# wiring shape kb's #4238 vocabulary also accepts, so a future
# tap-shaped wiring is never refused). An unknown action keeps
# every status - the one-sided rule the canary's coherence guards
# carry (a caller that binds no PATROL_ACTION is unmeasured, not
# wrong), and the polarity that keeps by-hand runs and pre-guard
# sibling ports working.
if [ "$PATROL_STATUS" = "pass" ]; then
  case "$patrol_action" in
    unknown|none|clean_window) ;;
    *)
      echo "startup_failure_patrol.sh: patrol-summary: a pass PATROL_STATUS requires PATROL_ACTION none or clean_window (got '${patrol_action}')" >&2
      exit 1
      ;;
  esac
fi
if [ "$PATROL_STATUS" = "burst" ]; then
  case "$patrol_action" in
    unknown|issue|comment) ;;
    *)
      echo "startup_failure_patrol.sh: patrol-summary: a burst PATROL_STATUS requires a filing PATROL_ACTION, not none (got '${patrol_action}')" >&2
      exit 1
      ;;
  esac
fi
if [ "$PATROL_STATUS" = "query_error" ] && [ "$patrol_action" != "unknown" ] && [ "$patrol_action" != "skipped" ]; then
  echo "startup_failure_patrol.sh: patrol-summary: a query_error PATROL_STATUS requires PATROL_ACTION unknown or skipped (got '${patrol_action}')" >&2
  exit 1
fi
# shellcheck source=scripts/lib_emit_summary.sh
. "$emit_summary_lib"
# run_count keeps its caller-given form: 0 for a clean window, N for
# a burst, or the literal "unknown" after a failed query. Forcing
# every value through :str keeps "unknown" from being read as a
# clean zero by anything parsing the record numerically, and keeps a
# numeric count textual so 0-vs-unknown stays distinguishable in the
# fixed key order below.
# shellcheck disable=SC2153  # RUN_COUNT is a caller-supplied env var, not a misspelling of the run_count key below it
emit_ci_summary PATROL_SUMMARY \
  status:str="${PATROL_STATUS}" \
  run_count:str="${RUN_COUNT}" \
  lookback_hours="$lookback_hours" \
  action:str="${patrol_action}"
# A query_error (or an unexpected status value) must not read as a
# passing patrol: the record is emitted first (so the failure is
# still grep-able), then the exit status carries it to the job
# conclusion for an if: always() step.
if [ "$PATROL_STATUS" != "pass" ] && [ "$PATROL_STATUS" != "burst" ]; then
  exit 1
fi
