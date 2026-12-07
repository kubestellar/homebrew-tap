## What changed

- `scorecard.yml` (the last `push`-triggered workflow without one) now
  declares the same `cancel-in-progress: true` concurrency group its
  siblings already carry, so a burst of pushes to `main` no longer runs
  duplicate OpenSSF Scorecard analyses on heads a later commit
  supersedes.
- `scripts/check_workflow_concurrency.py` and its tests (the script half
  that #870 carried) are on `main`, and the gate is wired into
  `actionlint.yml`'s `workflow-paths` job as a sibling of the
  path-filter, job-timeout and action-pin gates: the next
  push-triggered workflow added without a concurrency group fails the
  `path filters cover invoked files` check with a
  `workflow push-concurrency gate: FAIL` banner.
- The gate joined the 100% coverage ratchet (`.coveragerc` and
  `scripts/coverage_gate.py`'s `--include` default, kept in sync), and
  `docs/slo.md` records the gate, its job and its failure banner.

## Why

Every sibling workflow gained its concurrency group through a one-off
issue (#403, #626), each scoped narrowly enough that `scorecard.yml`
stayed bare - three separate fixes, one surviving gap. The gate makes
the class stick the way the timeout and path gates already do here, so
the gap cannot quietly reopen with the next workflow.

Refs #869 (workflow half; the script half landed in #870).
