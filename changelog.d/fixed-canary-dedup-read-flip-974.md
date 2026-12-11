## What changed

- `alert-canary.yml`'s dedup reads of `check-existing-issue` flipped
  from a `| sed` pipeline to the capture-then-strip shape the patrol
  and the alert workflow already use (issue #974, the workflow half
  the closed record half #975 left specced): all three read sites (the
  alert-liveness step, the patrol-liveness step and the weekly-stale
  step's dedup leg) now capture the mode's output into a variable
  first, so the mode's exit 1 on a dead `gh issue list` query reaches
  the step and reds the canary. Before, under the steps' default
  `bash -e` (no pipefail), `sed`'s exit 0 swallowed the mode's fatal
  exit and a dead dedup query read as *no open issue*, filing a
  duplicate `Workflow failure:` tracker for an alarm an open issue
  already tracked - exactly during the API-incident windows the
  alerting family exists for.
- `runbooks/scheduled-workflow-failure.md`'s dead-dedup-query
  paragraph drops the canary carve-out (the canary is back in the
  failed-query-is-fatal contract the alert workflow and the patrol
  carry) and `docs/slo.md`'s Alert-canary health entry drops its
  pending clause, the same-PR doc flip
  `scripts/test_alert_canary_dedup_read_doc_drift.py` enforces in
  both directions.
