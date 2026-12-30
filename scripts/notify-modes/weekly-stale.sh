# shellcheck shell=bash
# shellcheck disable=SC2016  # literal backtick/markdown strings in single quotes, not variable expansion (the monolith's file-level disable, moved with the bodies)
# shellcheck disable=SC2154  # now, repo_root_notify and the mode's env contract vars are assigned by the dispatcher and notify_lib.sh before this file is sourced; shellcheck cannot see across the source boundary
# weekly-stale mode of workflow_failure_notify.sh, split one file per mode
# (issue #1077, the console-marketplace #1386 shape). SOURCED by the
# dispatcher in scripts/workflow_failure_notify.sh after
# scripts/notify-modes/notify_lib.sh: it must never be executed
# standalone. The body below moved verbatim from the monolith's
# `weekly-stale` case arm, and the contract docs moved with it.
# weekly-stale and weekly-stale-body modes use (to be called from a
# weekly-liveness step of .github/workflows/alert-canary.yml once that
# wiring lands — the same script-first, wiring-after two-half shape
# patrol-canary took): four workflows in this repository run on a
# weekly cron (codeql.yml Mon 04:00, scorecard.yml Mon 06:00, fuzz.yml
# Mon 08:00, actionlint.yml Mon 12:00), and the scheduled-workflow
# failure alert fires only on workflow_run *completed* events, so a
# weekly workflow that stops triggering entirely (disabled in the
# Actions UI, `schedule:` dropped in a refactor, or GitHub's 60-day
# scheduled-workflow inactivity auto-disable) produces zero events and
# zero signal anywhere — the alert workflow cannot see a run that never
# happened, and the canary's existing 24h liveness check watches only
# the alert workflow itself. A weekly period also means the loss is
# invisible for up to a week before a human could even suspect it, and
# the SLO table's "fraction of scheduled runs that succeed" is vacuous
# with no runs in the denominator.
#   REPOSITORY        - e.g. "kubestellar/homebrew-tap"
#   WEEKLY_FILE       - e.g. "codeql.yml" (the watched weekly workflow)
#   GH                - override the gh binary (used by tests)
#   PERIOD_HOURS      - the workflow's expected cron period in hours
#                       (default 168, one week; used by tests)
#   GRACE_HOURS       - slack on top of the period before a workflow
#                       counts as stale (default 60; a missed cron slot
#                       plus GitHub's schedule jitter should not file an
#                       issue, but two missed slots must)
# weekly-stale queries the newest run of WEEKLY_FILE of ANY event (a
# push/PR run refreshes the workflow's health signal the same way a
# scheduled run does; what the check catches is a workflow with no runs
# of any kind for period+grace, which is exactly the disabled/dead
# state) and prints a single verdict line:
#   verdict=fresh  age_hours=<A>  limit_hours=<P+G>  created_at=<ISO>
#   verdict=stale  age_hours=<A>  limit_hours=<P+G>  created_at=<ISO>
# A failed `gh run list` query is fatal (exit 1, diagnostic on stderr,
# never a verdict line) — the same failed-query-is-fatal policy
# canary-run-count established, so a dead query reds the future canary
# step instead of reading as a fresh workflow. A workflow with NO runs
# at all also prints verdict=stale with age_hours=unknown (never
# fresh); the workflow file may have been renamed or the query scope
# may be wrong, both of which an operator must look at, not swallow.
# weekly-stale-body prints the single-line alarm body for the stale
# case, carrying the weekly-cadence context (period + grace, the
# newest run's age, the workflows URL, the runbook link, and the canary
# run URL). The dedup half ahead of it reuses check-existing-issue
# verbatim with WORKFLOW_NAME="Open Issue on Scheduled Workflow
# Failure" — the same title the canary's existing alarm path files, so
# a weekly-staleness alarm dedups onto the same open issue rather than
# opening a second one, and an operator reading that issue sees both
# alarm classes in one thread.

  # Weekly-workflow liveness (the four weekly-cron workflows the
  # workflow_run alert cannot see a non-arrival of; since issue #1273
  # the same mode also serves the three daily-cron workflows at a
  # 24h + 36h period/grace, so the mode's cadence is caller-supplied
  # and this body stays cadence-free): same
  # single-verdict-line and failed-query-is-fatal contracts as
  # canary-run-count/patrol-canary-run-count. Every comment in those
  # arms about the false-alarm branch and the single-line contract
  # applies verbatim here.
  require REPOSITORY
  require WEEKLY_FILE
  gh_bin="${GH:-gh}"
  period_hours="${PERIOD_HOURS:-168}"
  grace_hours="${GRACE_HOURS:-60}"
  # PERIOD_HOURS and GRACE_HOURS reach bare $(( )) arithmetic: a
  # non-numeric value is an unbound-variable crash with the wrong
  # diagnostic, and a leading-zero value crashes the limit
  # computation mid-run. Refuse both vars loudly before any query
  # (the canary count modes' WINDOW_HOURS refusal shape). The
  # asymmetry is deliberate: GRACE_HOURS=0 is a legitimate no-grace
  # configuration (only malformed/empty refuse), while
  # PERIOD_HOURS=0 would make every workflow instantly stale, so it
  # refuses zero too.
  case "$period_hours" in
    ''|*[!0-9]*|0*)
      echo "workflow_failure_notify.sh: weekly-stale: PERIOD_HOURS must be a positive integer (got '${period_hours}')" >&2
      exit 1
      ;;
  esac
  case "$grace_hours" in
    ''|*[!0-9]*)
      echo "workflow_failure_notify.sh: weekly-stale: GRACE_HOURS must be a non-negative integer (got '${grace_hours}')" >&2
      exit 1
      ;;
  esac
  # The 10# belt keeps the arithmetic base 10 for every shape that
  # reaches it (a leading-zero digit-only value passes the guards
  # above only when the octal read is harmless, but the belt makes
  # the sum decimal regardless).
  limit_hours=$(( 10#$period_hours + 10#$grace_hours ))
  gh_stderr="$(mktemp)"
  trap 'rm -f "$gh_stderr"' EXIT
  # newest run of ANY event: a push/PR run proves the workflow itself
  # is alive (trigger list resolves, actions execute); what this check
  # catches is the no-runs-at-all state (disabled, renamed away, or
  # the query scoped to a file that no longer exists).
  if ! newest="$("$gh_bin" run list \
    --repo "$REPOSITORY" \
    --workflow "$WEEKLY_FILE" \
    --limit 1 \
    --json createdAt 2>"$gh_stderr")"; then
    echo "workflow_failure_notify.sh: weekly-stale: gh run list failed for repo=${REPOSITORY} workflow=${WEEKLY_FILE}: $(cat "$gh_stderr")" >&2
    exit 1
  fi
  if [ -s "$gh_stderr" ]; then
    cat "$gh_stderr" >&2
  fi
  created_at="$(printf '%s' "$newest" | sed -n 's/.*"createdAt":"\([^"]*\)".*/\1/p')"
  if [ -z "$created_at" ]; then
    # No run of any event exists: the workflow may have been renamed,
    # disabled with its run history hidden, or the file scope is
    # wrong. All of those need an operator's eyes; never report the
    # absence of evidence as a fresh workflow.
    printf 'verdict=stale  age_hours=unknown  limit_hours=%s  created_at=none\n' "$limit_hours"
    exit 0
  fi
  # Age in whole hours, computed without external date-math tools: the
  # runner's GNU date handles the epoch conversion. createdAt arrives
  # as ISO-8601 UTC with a Z suffix and fractional seconds.
  now_epoch="$(date -u +%s)"
  created_epoch="$(date -u -d "$created_at" +%s 2>/dev/null || echo "")"
  if [ -z "$created_epoch" ]; then
    echo "workflow_failure_notify.sh: weekly-stale: could not parse createdAt=${created_at} for workflow=${WEEKLY_FILE}" >&2
    exit 1
  fi
  age_hours=$(( (now_epoch - created_epoch) / 3600 ))
  if [ "$age_hours" -le "$limit_hours" ]; then
    verdict="fresh"
  else
    verdict="stale"
  fi
  printf 'verdict=%s  age_hours=%s  limit_hours=%s  created_at=%s\n' \
    "$verdict" "$age_hours" "$limit_hours" "$created_at"
