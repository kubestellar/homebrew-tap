## What changed

- `runbooks/scheduled-workflow-failure.md`: the Immediate Triage
  section gains step 10 for the `workflow push-concurrency gate: FAIL`
  banner (the runbook previously ended the gate family at the
  job-timeout, action-pin and PR-filter-parity steps, so a red
  `path filters cover invoked files` check caused by the concurrency
  gate reached a maintainer with no entry to read). The entry names
  the banner, the `workflow-paths` job of `actionlint` and
  `scripts/check_workflow_concurrency.py`, and teaches the remedy:
  the listed push-triggered workflow needs the same
  `cancel-in-progress: true` group its siblings carry, and a
  `pull_request`-only workflow is out of the gate's scope. The former
  step 10 (PR-filter parity) renumbers to step 11.
- `scripts/lib_gate_doc_drift.py` (new): the shared actionlint-gate
  doc-drift assertion bodies plus the per-gate suite factory
  `make_gate_doc_drift_tests`, extracted from
  `scripts/test_check_workflow_timeouts_doc_drift.py` (the family's
  first member) so the three gate suites carry only their gates'
  constants and the jscpd ratchet (baseline 0) stays green - the same
  extraction `lib_wiring_doc_drift.py` performed for the wiring-state
  suites. On the 100% coverage ratchet via the discovery-imported
  duty source (`.coveragerc` and `scripts/coverage_gate.py`'s
  `--include` default, kept in sync with
  `scripts/test_coverage_gate.py`'s expectations).
- `scripts/test_check_workflow_concurrency_doc_drift.py` (new): pins
  `docs/slo.md`'s push-concurrency bullet and the new runbook step 10
  to the gate's actual wiring - the script and test exist, the
  workflow still runs `python3 scripts/check_workflow_concurrency.py`,
  the banner text is unchanged, and both docs keep naming the banner,
  job and script path, plus the remedy needles.
- `scripts/test_check_workflow_action_pins_doc_drift.py` (new): the
  same six pins for the action-pin gate's bullet and its existing
  runbook step 9, closing the fourth column's other empty cell (the
  runbook entry had landed with the gate but nothing held either
  document to the wiring).
- `scripts/test_check_workflow_timeouts_doc_drift.py`: refactored onto
  the shared factory; its five assertions and failure messages are
  unchanged in substance.
- `docs/slo.md`: each of the three gates' Workflow-lint health bullets
  now names its triage step and its drift suite, so the coverage claim
  in the doc and the test that pins it point at each other.

## Why

Four regression gates run as sibling steps in `actionlint.yml`'s
`workflow-paths` job, and the repository's own convention for each is
three surfaces: the slo.md bullet, a runbook triage entry keyed on the
failure banner, and a drift suite pinning both to the wiring. The
timeout and parity gates have all three; the push-concurrency gate had
only the bullet (its wiring, 366ac8d5, predates the convention's full
shape and skipped the runbook edit its changelog fragment describes as
"the way the timeout and path gates already do"), and the action-pin
gate had the bullet and the runbook entry but no suite. A red check
from the concurrency gate therefore reached a maintainer through a
runbook that had no entry for it, and both gates' doc entries could
silently rot in either direction with no failing test - the exact
silence the timeouts suite exists to break for its sibling. Filed as
#935.
