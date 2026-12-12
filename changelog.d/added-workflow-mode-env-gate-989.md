## What changed

- `scripts/check_workflow_mode_env.py` (new): the workflow mode-env
  gate (issue #989's script half). For every step of every workflow
  that invokes a mode of `scripts/workflow_failure_notify.sh` or
  `scripts/startup_failure_patrol.sh`, it extracts the mode's `require`
  env-var list from the script's own dispatch arms (depth-aware: a
  nested `case` with its `;;` on its own line cannot truncate an arm)
  and the step's supplied set (its `env:` block keys, executed `export`
  lines including multi-var `export A B`, and the GitHub Actions
  runner's default env - a frozen tuple of the vars the runner sets on
  every step, so a mode requiring one of them never counts as missing),
  and fails on any required var in none of the three - the same
  line-based, conservative extraction discipline the four sibling
  workflow gates (path filters, job timeouts, action pins, push
  concurrency) enforce for their classes. `GH_TOKEN` never appears in a
  `require` list, so token bindings stay outside this gate (#982's
  class keeps its own per-step pin).
- `scripts/test_check_workflow_mode_env.py` (new): 24 cases. The
  parser's contracts (depth-aware arm-close handling, unknown-arm
  exclusion, multi-var export, comment lines contributing nothing,
  command-substitution invocations counting, repeated-invocation
  dedupe, missing-script skip, runner-default vars always counting as
  supplied), the fix shapes (an added env binding clears its
  violation; an export-before-invocation clears it), and the coverage
  statement on the real tree, both directions: the gate reports zero
  violations on today's tree (with the runner-default set emptied it
  reports exactly the two liveness steps' four
  `GITHUB_SERVER_URL`/`GITHUB_RUN_ID` requires - review's
  false-positive finding on the first cut, both being runner defaults -
  so the zero is the set doing its job, not blindness), and a copy of
  the real tree with the weekly loop's `WEEKLY_FILE` export deleted
  reddens with the #983 shape. 100% line and branch coverage of the
  gate, keeping the ratchet's floor.
- `.coveragerc` + `scripts/coverage_gate.py`: the gate joins the 100%
  coverage ratchet's include list in both places (the parity suite
  enforces their sync), with the membership-reason comment the
  ratchet's convention requires; `scripts/test_coverage_gate.py`'s two
  include-default expectations grow the same entry.
- The gate is **not yet wired into CI**: its one `run:` line belongs in
  `actionlint.yml`'s `workflow-paths` job beside the four siblings,
  which needs a workflows-capable lane or a maintainer (issue #989 is
  parked on the gate accept/decline ruling; the wiring line is specced
  on the issue - the alert-canary.yml liveness steps' unbound
  runner-default requires are no longer a fix item, since the runner
  supplies both vars on every step).

## Why

Two instances of the same gap have fired in this repository, both
found only by a reddened scheduled run after merge: #982 (the
canary-summary step's credential-less re-query) and #983's run record
(the weekly-stale step's never-exported `WEEKLY_FILE`, which reddened
all four iterations of the first scheduled run and made the alert
workflow file the canary's own failure tracker). A third instance
shows the class is not hypothetical but is *not* a run-time incident:
both liveness steps of `alert-canary.yml` invoke
`canary-body`/`patrol-canary-body`, whose `require` lists name
`GITHUB_SERVER_URL` and `GITHUB_RUN_ID` with no binding in the step -
vars the GitHub Actions runner sets on every step, so the alarm branch
renders and files (the review of this PR corrected the first cut's
claim that it would refuse; the runner-default env now counts as
always supplied, so the gate reports neither). The class stands on the
two real incidents: the mode suites pin the script's contract by
exporting the env themselves, and the wiring suites pin named
per-step facts, so nothing compared the mode's declared requires
against what each invoking step supplies until this gate.
