## What changed

- `.github/workflows/actionlint.yml`: the `workflow-paths` job now runs
  `python3 scripts/check_workflow_mode_env.py` as a sibling step after
  the count-drift gate. Until now the mode-env gate's only CI surface
  was its regression suite's real-repo test (validate-formulae.yml's
  unittest discovery: every PR, every push touching `scripts/test_*.py`,
  and the daily schedule), so a workflow-file-only push to `main` that
  added an unbound `require` reddenend nothing until the next daily run
  - the exact gap issue #989's wiring spec names (the wiring was
  deferred until PR #991 merged because the step runs a script that
  only existed on that PR's branch). The actionlint job runs on every
  workflow-file PR and push to `main`, plus the weekly catch-all
  schedule, so the gate now covers workflow-file changes at PR time.
  The step text follows the spec recorded on #989 by the architect
  lane's park withdrawal; `scripts/check_workflow_mode_env.py` reports
  `workflow mode-env gate: OK` on today's tree, so the wiring cannot
  redden main (verified read-only on the pre-change tree). The script
  is covered by the existing `scripts/**` path entry, and the path
  filter, timeout, action-pin and concurrency gates all exit 0 on the
  edited workflow.
