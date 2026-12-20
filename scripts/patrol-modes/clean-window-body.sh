# shellcheck shell=bash
# shellcheck disable=SC2154  # the mode's env contract vars, mode, now, lookback_hours and the shared helpers are assigned by the dispatcher and patrol_lib.sh before this file is sourced; shellcheck cannot see across the source boundary
# shellcheck disable=SC2016  # literal backtick/markdown strings in single quotes, not variable expansion (the monolith's file-level disable, moved with the bodies)
# clean-window-body mode of startup_failure_patrol.sh, split one file per mode
# (the #1077 notify-modes shape ported to the patrol dispatch). SOURCED by
# the dispatcher in scripts/startup_failure_patrol.sh after
# scripts/patrol-modes/patrol_lib.sh: it must never be executed
# standalone. The body below moved verbatim from the monolith's
# `clean-window-body` case arm (de-indented one level), and the mode's contract
# docs moved with it.
#   startup_failure_patrol.sh clean-window-body
#     Renders the single resolution comment body the workflow posts on
#     the still-open burst-tracking issue when a patrol window comes
#     back clean (run_count == 0): the close condition the issue was
#     waiting on ("the burst clears and a patrol window reports a clean
#     pass", the runbook's Closing the Loop section) had no detector -
#     every patrol step used to be skipped on a clean window, so the
#     patrol went silent exactly when the issue needed its all-clear.
#     The body names the clean window, the runbook's close condition
#     and this run; closing the issue stays a human/verify-close act,
#     so an incident is never ended by automation alone.

# The resolution half of the burst-tracking issue's close condition:
# the burst half was always covered (the burst steps above), but
# "and a patrol window reports a clean pass" had no detector - on a
# clean window every one of those steps is skipped, so the issue
# waited forever for an all-clear the patrol never delivered. The
# workflow calls this mode from the clean-window resolution step
# (run_count == 0 && an open dedup issue exists) and posts the body
# as one comment. The issue is not closed here: a human (or the
# verify-close lane) closes it with this evidence, keeping a person
# in the loop on ending an incident.
require REPOSITORY
printf '## Clean window: pull_request_target startup_failure burst\n\n'
printf 'The scheduled Actions-API patrol found **zero** `pull_request_target` workflow runs that concluded `startup_failure` in the last %s hours.\n\n' "$lookback_hours"
printf '| Detail | Value |\n'
printf '|--------|-------|\n'
printf '| **Repository** | `%s` |\n' "$REPOSITORY"
printf '| **Clean window reported** | %s |\n' "$now"
if [ -n "${PATROL_RUN_URL:-}" ]; then
  printf '| **Patrol run** | %s |\n' "$PATROL_RUN_URL"
fi
printf '\n'
printf "This is the close condition this issue was waiting on: the runbook's Closing the Loop section keeps the auto-filed burst issue open until the burst clears **and** a patrol window reports a clean pass. Both halves now hold: the burst steps of the patrol stopped firing, and this run's %s-hour lookback found no in-class run.\n\n" "$lookback_hours"
printf "A maintainer can close this issue with this comment as the evidence (the patrol deliberately does not close it itself, so ending an incident stays a human act). If the burst recurs, the patrol files or comments on this issue again within its next %s-hour window.\n\n" "$lookback_hours"
printf -- '---\n'
printf '*This comment was automatically created by the startup-failure patrol workflow.*\n'
