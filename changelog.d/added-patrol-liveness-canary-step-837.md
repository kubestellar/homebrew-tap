## What changed

- `alert-canary.yml` gained its `Check startup-failure patrol ran in
  last 24h` step: the workflow half of #837, wiring the tested
  `patrol-canary-run-count` / `patrol-canary-body` modes of
  `scripts/workflow_failure_notify.sh` (PR #872) into the daily
  canary run. A patrol that never runs at all is invisible to every
  `workflow_run` arm; this step resolves the patrol's 24h run count
  through the tested mode and, on zero runs, files the same
  deduplicated `Workflow failure: Startup Failure Patrol` issue shape
  the alert workflow's patrol arm files for a failing run, so a dead
  patrol and a failing patrol share one tracker. Pinned by
  `scripts/test_alert_canary_patrol_step_wiring.py` (7 facts, PR
  #917), which arms now that the step exists.
- `docs/slo.md` and `runbooks/scheduled-workflow-failure.md` flipped
  the patrol-liveness entry from the pending ("the step is not yet
  invoked by any workflow") to the live-coverage wording, the doc
  flip `test_patrol_canary_wiring_doc_drift.py` requires in the same
  change as the wiring act.
