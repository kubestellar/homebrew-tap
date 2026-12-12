## What changed

- `scripts/workflow_failure_notify.sh`'s `canary-summary` mode gained
  the record legs for the canary's three other detector windows
  (issue #978, the record-contract class kubestellar/console#25736
  landed for its patrol): `patrol_liveness` (the env the summary step
  has bound since #972 - before this change the mode never read it, a
  dead hand-off), `weekly_fresh`/`weekly_stale`/`weekly_error` (the
  weekly-liveness step's verdict tallies) and
  `stuck_status`/`stuck_run_count` (the console #25737 shape, for the
  stuck-queued step). Each leg defaults to the literal `unknown` -
  never `success`/`fresh`/`0`/`clean` - when its measurement is not
  bound, so an absent measurement reads as unmeasured, not as
  measured-clean. Exit contract: a dead query on any leg
  (`weekly_error` non-zero, `stuck_status: query_error`) exits 1 so an
  `if: always()` summary step cannot wash a sibling step's red out; a
  detected state (`weekly_stale` non-zero, `stuck_status: stuck`)
  stays an info-level incident marker that exits 0, the same polarity
  the canary's own `stale` carries.
- The record and its `$GITHUB_STEP_SUMMARY` table are additive: a
  caller that binds no new env gets its previous field set plus the
  `unknown` defaults.
- 34 new red-first assertions in
  `scripts/test_workflow_failure_notify_canary_summary.sh` (the
  unbound-legs default, the `PATROL_LIVENESS` dead-hand-off
  regression, the weekly tallies' clean/detected/dead-query/incoherent
  arms, the stuck legs' clean/detected/dead-query/incoherent arms, the
  vocabulary guards, the fully-bound record, and the extended
  step-summary table).
- New drift suite
  `scripts/test_canary_summary_legs_wiring_doc_drift.py`: the
  `#25697` recorded-broken-state pin for the workflow half (the
  weekly step's `$GITHUB_OUTPUT` tally, the stuck step's outputs
  capture and the summary step's env bindings need a workflows-capable
  lane; `SUMMARY_STEP_BINDS_ALL_LEGS` records the absent state and
  flips in the same change that lands them), plus both-direction doc
  pins anchored to the four-window record in `docs/slo.md` and the
  failure runbook.

## Why

One canary run measures four detector windows; the record described
only the first, so a detected window on any other leg read as a clean
canary in the one grep-able line the `CI_OBSERVABILITY` convention
exists to produce. The console sibling (kubestellar/console#25736,
closed by merged PR #25737) is the landed model for the stuck legs and
the pin convention.
