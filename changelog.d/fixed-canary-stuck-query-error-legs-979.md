## What changed

- `.github/workflows/alert-canary.yml`: the canary's `Check for stuck
  queued runs` step now catches the `stuck-queued-count` mode's fatal
  exit and writes `status=query_error` / `count=unknown` to
  `$GITHUB_OUTPUT` before its own exit 1, instead of capturing the
  mode's output in a plain `COUNT=$(...)` whose propagated exit kills
  the step under the step's default `bash -e` before any output write.
  Before, a dead stuck query left both record legs at their `unknown`
  defaults while `docs/slo.md`'s Alert-canary entry and the failure
  runbook's canary section teach `stuck_status: query_error` as the
  dead-query signal a triager reads in the record - a documented
  value the wiring could never produce. The job still reds on the
  stuck step itself (the failed-query-is-fatal contract is
  unchanged); only the record becomes truthful.
- `scripts/test_canary_summary_legs_wiring_doc_drift.py`: a new pin
  (red-first verified against the plain-capture shape) holds the
  dead-query arm to its ordering - the `query_error` writes must
  precede the arm's exit 1 - so a future re-edit that re-orders or
  drops the arm fails the suite rather than silently restoring the
  unreachable documented state.

## Why

- The reviewer's line finding on PR
  [#979](https://github.com/kubestellar/homebrew-tap/pull/979): the
  mode's vocabulary, the summary step's exit-1 arm on
  `STUCK_STATUS: query_error`, the runbook's triage paragraph and
  `docs/slo.md`'s how-to-read paragraph all treat `query_error` as
  observable in the record; the unguarded capture made it dead. The
  wiring fix keeps the docs' claim true instead of rewording two doc
  sites to document the gap, the same one-pass shape the weekly
  step's dead-query arm (its `error >= 1` tally, written before its
  exit) already carries in the same job.
