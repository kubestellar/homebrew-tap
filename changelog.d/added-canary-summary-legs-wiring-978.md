## What changed

- `.github/workflows/alert-canary.yml`: the canary's `Emit canary
  CI-observability summary` step now binds all six record legs issue
  #978's script half added, completing the four-window
  `CANARY_SUMMARY` record. The weekly-liveness step (new `id: weekly`)
  tallies its verdicts into `$GITHUB_OUTPUT`
  (`fresh=`/`stale=`/`error=`, written after the loop so a dead query
  still writes `error >= 1`), the new `Check for stuck queued runs`
  step (id `stuck`, the run-that-never-starts window, invoking the
  tested `stuck-queued-count` mode carried here from #971's branch)
  captures `status=`/`count=` before its alarm branch, and the summary
  step's `env:` binds `WEEKLY_*`/`STUCK_*` from those step ids with
  `PATROL_LIVENESS`'s default flipped from `'skipped'` to `'unknown'`
  (a measured skip is an outcome; an absent binding must not read as
  one). The summary step moved after the two steps it reads, so the
  `steps.<id>.outputs` expressions resolve at its position. A dead
  weekly query (`WEEKLY_ERROR` non-zero) or a stuck `query_error`
  reds the summary step, so an `if: always()` record cannot wash a
  sibling step's red out; a detected state (stale weekly, stuck
  zombie) stays exit 0 with the alarm on the detecting step.
- `scripts/test_canary_summary_legs_wiring_doc_drift.py`: the
  `SUMMARY_STEP_BINDS_ALL_LEGS` pin flipped to `True` in the same
  change, per the recorded-broken-state convention (#25697).
- `docs/slo.md` / `runbooks/scheduled-workflow-failure.md`: the
  "does not yet bind the new legs" pending clauses replaced with the
  wired wording, as the drift suites require.
- `scripts/startup_failure_patrol.sh`,
  `scripts/test_startup_failure_patrol.sh`,
  `scripts/test_stuck_queued_wiring_doc_drift.py`,
  `changelog.d/added-stuck-queued-count-mode.md`: carried from the
  `ops/dec11-stuck-queued-count` branch (#973) so the workflow half's
  stuck step invokes a mode that exists on this tree; #973 remains
  the PR of record for the mode itself.
