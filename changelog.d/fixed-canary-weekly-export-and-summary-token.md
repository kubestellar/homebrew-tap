## What changed

- `alert-canary.yml`'s `Check weekly workflows are not stale` step
- The suite's step slicer moved to the shared
  `scripts/lib_alert_canary_step.py` (the `lib_wiring_doc_drift`
  convention) after CI's jscpd ratchet (baseline 0) caught its inline
  copy of the patrol suite's helper as a fresh clone; the new module is
  enrolled in the 100% coverage ratchet in both places the parity
  suite pins (`.coveragerc` and `coverage_gate.py`).
  exports `WEEKLY_FILE` before the `weekly-stale` verdict query, not
  only inside the stale-verdict alarm branch (issue #983, run
  48943069796): the step's shell `for` loop set the variable but
  never exported it before invoking
  `scripts/workflow_failure_notify.sh weekly-stale`, whose
  `require WEEKLY_FILE` reads the environment - so on the first
  scheduled run after #972/#977's wiring every one of the four
  iterations refused with `missing required env var WEEKLY_FILE`, the
  `|| { failed=1; continue; }` arm reddened the job without a single
  verdict resolved, and the alert workflow filed
  `Workflow failure: Alert Workflow Canary` (#983) for a canary whose
  alert workflow, patrol and summary record were all green.
- `alert-canary.yml`'s `Emit canary CI-observability summary` step
  binds `GH_TOKEN` in its env block (issue #982): the job's checkout
  sets `persist-credentials: false`, so the step's
  `canary-run-count` re-query was the one credential-less `gh api`
  call in the job - on the same first scheduled run it refused with
  `gh: To use GitHub CLI in a GitHub Actions workflow, set the
  GH_TOKEN environment variable`, and the `|| echo run_count=unknown`
  fallback recorded `run_count=unknown` on a healthy window, where
  every sibling query in the job is authenticated. The binding is the
  one line the three surrounding `gh`-querying steps already carry.
- New suite `scripts/test_alert_canary_summary_weekly_step_wiring.py`
  pins both landed shapes to the workflow tree (6 facts): the summary
  step's `GH_TOKEN` binding and its tested-mode re-query, and the
  weekly step's export-before-query ordering plus its two tested-mode
  delegations, so a future edit that re-breaks either step fails CI
  instead of reddening the daily canary to find out.
- The suite's step slicer moved to the shared
  `scripts/lib_alert_canary_step.py` (the `lib_wiring_doc_drift`
  convention) after CI's jscpd ratchet (baseline 0) caught its inline
  copy of the patrol suite's helper as a fresh clone; the new module
  is enrolled in the 100% coverage ratchet in both places the parity
  suite pins (`.coveragerc` and `coverage_gate.py`), and the
  `test_alert_canary_patrol_step_wiring.py` suite now imports the same
  helper instead of carrying its own copy.
