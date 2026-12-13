## What changed

- `runbooks/scheduled-workflow-failure.md`: the Immediate Triage
  section gains steps 12 and 13 for the two gates that joined the
  `workflow-paths` job of `actionlint` on 2026-12-13 - step 12 for the
  `contributing-count-drift:` banner
  (`scripts/check_contributing_count_drift.py`, wired in #997) and
  step 13 for the `workflow mode-env gate: FAIL` banner
  (`scripts/check_workflow_mode_env.py`, wired in #1008). The runbook
  previously ended the gate family at step 11 (PR-filter parity), so a
  red `path filters cover invoked files` check caused by either new
  banner reached a maintainer with no entry to read. Each entry names
  the banner, the job, the script and the remedy (write the suite's
  number into the local-gates comment for the count-drift gate; bind
  the missing env var on the step for the mode-env gate).
- `scripts/test_check_contributing_count_drift_doc_drift.py` (new):
  six pins holding the gate's slo.md bullet and the new runbook step
  12 to its actual wiring - the script and test module exist,
  `actionlint.yml` still runs the gate, the banner prefix is
  unchanged, and both documents keep naming the banner, job, script
  and test paths, plus the remedy needles.
- `scripts/test_check_workflow_mode_env_doc_drift.py` (new): the same
  six pins for the mode-env gate's slo.md bullet and runbook step 13.
- `docs/slo.md`: two new "Workflow-lint health" bullets naming each
  gate's script, test module, job, banner, class history (#969 and the
  #995 merge race; #982 and #983 plus the runner-default correction),
  wiring PR numbers, triage step number and drift suite path.
- `CONTRIBUTING.md`: the local-gates Python suite count carried to
  876 (the 12 new doc-drift tests, enforced by the count-drift gate
  itself in the same change).

## Why

The repository's own convention for every landed
`workflow-paths` gate is three surfaces (the slo.md bullet, a runbook
triage entry keyed on the banner, and a doc-drift suite pinning both
documents to the wiring), completed for the earlier gates by #813 and
#935/PR #936. The count-drift and mode-env gates' wiring PRs (#997,
#1008) landed the workflow steps with none of the three - the #935
omission class recurring on the next generation of gates. Both gates
are already live on every workflow-file PR and push, and the
count-drift banner already fired on main once (tracker #995), so the
runbook gap was live, not theoretical. Filed as #1010.
