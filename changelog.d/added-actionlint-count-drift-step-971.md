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
- `CONTRIBUTING.md`: no net change. The branch's first push carried
  the count to 800 (the then-live main suite) so the new step passed
  on its own wiring PR; main has since moved through PR #994's merge
  (which carries the same sentence to the post-#991+#993-suite total
  857), so this branch now merges main in and keeps main's 857 - the
  drift gate exits 0 on the merged tree either way, and the wiring
  step is the change that matters.
