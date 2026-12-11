## What changed

- `startup-failure-patrol.yml`'s "Audit closed burst trackers" step
  now passes `--summary` (issue #971, wiring the script half #957
  landed): every patrol run's log carries the bounded `AUDIT_SUMMARY:`
  record alongside the per-close verdict lines, so a green audit run
  leaves a grep-able outcome behind and a dead query cannot read as a
  clean audit. The flag is additive - exit codes and per-close output
  are byte-identical without it.
- `alert-canary.yml` gained its `Emit canary CI-observability summary`
  step (the wiring half of #839's `canary-summary` mode): an
  `if: always()` final step that reads the alert-liveness and
  patrol-liveness steps' outcomes through their new step ids and
  emits the bounded `CANARY_SUMMARY:` line, so a healthy window, the
  canary's stale alarm condition and a dead query are distinguishable
  in the job log.
- `alert-canary.yml` gained its `Check weekly workflows are not
  stale` step (the wiring half of #877's `weekly-stale` /
  `weekly-stale-body` modes): the four weekly-cron workflows
  (`codeql.yml`, `scorecard.yml`, `fuzz.yml`, `actionlint.yml`) each
  get a fresh/stale verdict on every daily canary run - the
  workflow_run alert fires only on completed runs, so a weekly
  workflow that stops triggering entirely produced no signal anywhere
  - and a stale verdict files or comments on a deduplicated
  per-file `Workflow failure: Weekly liveness: <file>` tracker.
  `age_hours=unknown` (a workflow with no runs at all, the
  most-alarming state) passes the literal through so the alarm body
  renders instead of the body mode's missing-env refusal exiting 1
  with no tracker filed.
- `docs/slo.md` and `runbooks/scheduled-workflow-failure.md` flipped
  the three entries' pending wording to the live-coverage wording in
  the same change as each wiring act, the doc flip the wiring-state
  suites (`test_audit_summary_wiring_doc_drift.py`,
  `test_canary_summary_wiring_doc_drift.py`,
  `test_weekly_stale_wiring_doc_drift.py`) require in the same PR.
