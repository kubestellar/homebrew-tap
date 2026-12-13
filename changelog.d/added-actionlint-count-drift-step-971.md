## What changed

- `.github/workflows/actionlint.yml`: the `workflow-paths` job now
  runs `python3 scripts/check_contributing_count_drift.py` as a
  sibling step after the pr-filter-parity gate, and `CONTRIBUTING.md`
  joined the workflow's `on.push.paths` and `on.pull_request.paths`
  filters. Until now the count-drift gate's only CI surface was its
  regression suite's real-repo test (validate-formulae.yml's unittest
  discovery: every PR, every push touching `scripts/test_*.py`, and
  the daily schedule), so a `CONTRIBUTING.md`-only push to `main`
  that drifted the count reddenend nothing until the next daily run
  - the exact gap issue #971's spec 4 names (the wiring was deferred
  until #970 merged because the step runs a script that only existed
  on that PR's branch). The actionlint job runs on every
  workflow-file PR and on the weekly catch-all schedule, so the gate
  now covers main-side doc-only pushes immediately. The step text is
  the verbatim spec from #971; `scripts/check_workflow_paths.py` and
  its `--pr-filter-parity` mode both exit 0 on the edited workflow
  (the step's script is covered by the existing `scripts/**` path
  entry, and `CONTRIBUTING.md` is an additive trigger entry no gate
  forbids).
- `CONTRIBUTING.md`: the count carried to 800 (the live suite size on
  this branch's base main: 776 + #991's 24 mode-env tests) with a
  refreshed as-of date - the same one-line carry PR #996 delivers for
  issue #995, needed here because the new actionlint step runs the
  gate on this PR's own tree, and main's sentence still says 776 (the
  #970/#991 merge race #995 tracks). The gate exits 0 on this branch.
