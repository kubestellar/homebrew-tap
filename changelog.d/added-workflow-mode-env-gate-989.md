## What changed

- `scripts/check_workflow_mode_env.py` (new): the workflow mode-env
  gate (issue #989's script half). For every step of every workflow
  that invokes a mode of `scripts/workflow_failure_notify.sh` or
  `scripts/startup_failure_patrol.sh`, it extracts the mode's `require`
  env-var list from the script's own dispatch arms and the step's
  supplied set (its `env:` block keys plus executed `export` lines,
  including multi-var `export A B`), and fails on any required var in
  neither - the same line-based, conservative extraction discipline the
  four sibling workflow gates (path filters, job timeouts, action pins,
  push concurrency) enforce for their classes. `GH_TOKEN` never appears
  in a `require` list, so token bindings stay outside this gate (#982's
  class keeps its own per-step pin).
- `scripts/test_check_workflow_mode_env.py` (new): 18 cases. The
  parser's contracts (arm-close handling, unknown-arm exclusion,
  multi-var export, comment lines contributing nothing, command-
  substitution invocations counting, repeated-invocation dedupe,
  missing-script skip), the fix shapes (an added env binding clears its
  violation; an export-before-invocation clears it), and the red-first
  repro: the gate on the real tree reports exactly the two liveness
  steps' four missing `GITHUB_SERVER_URL`/`GITHUB_RUN_ID` bindings -
  the live instance #989 records - and a copy of the real tree with the
  two-line fix applied measures clean. 100% line and branch coverage of
  the gate, keeping the ratchet's floor.
- `.coveragerc` + `scripts/coverage_gate.py`: the gate joins the 100%
  coverage ratchet's include list in both places (the parity suite
  enforces their sync), with the membership-reason comment the
  ratchet's convention requires; `scripts/test_coverage_gate.py`'s two
  include-default expectations grow the same entry.
- The gate is **not yet wired into CI**: its one `run:` line belongs in
  `actionlint.yml`'s `workflow-paths` job beside the four siblings,
  which needs a workflows-capable lane or a maintainer (issue #989 is
  parked on the gate accept/decline ruling; the wiring line and the
  two-line fix for the live instance are both specced on the issue).

## Why

Three instances of the same gap have now fired in this repository:
#982 (the canary-summary step's credential-less re-query), #983's run
record (the weekly-stale step's never-exported `WEEKLY_FILE`, which
reddened all four iterations of the first scheduled run and made the
alert workflow file the canary's own failure tracker), and the live
instance - both liveness steps of `alert-canary.yml` invoke
`canary-body`/`patrol-canary-body`, whose `require` lists read
`GITHUB_SERVER_URL` and `GITHUB_RUN_ID` no binding supplies, so the day
either alarm condition fires, the mode refuses `missing required env
var GITHUB_SERVER_URL` and the step exits 1 *before* `gh issue
comment`/`gh issue create` - the canary reddens and files nothing. The
first two instances were found only by a reddened scheduled run after
merge; the third has sat dormant because only the alarm path reaches
the body mode. The mode suites pin the script's contract by exporting
the env themselves, and the wiring suites pin named per-step facts, so
nothing compared the mode's declared requires against what each
invoking step supplies until this gate.
