## What changed

- `scripts/test_scheduled_workflow_failure_signal_drift.py`: the
  `WARNING_ONLY` grace-period switch flipped from `True` to `False`,
  so a scheduled-workflow failure-signal drift (an unwatched
  scheduled workflow, a watched name with no workflow, a drifted
  invariants set or doc enumeration) now fails the suite instead of
  emitting a `::warning::` annotation and staying green. The flip is
  the enforcement step the owner ruling on
  kubestellar/console-marketplace#1200 prescribed ("do it, as a
  warning-only gate first (one release), then enforce"); the grace
  period elapsed with the gate green through the 2026-12-10 07:48 UTC
  scheduled `validate-formulae.yml` run and the 08:31 UTC main-push
  run that followed it. No test bodies change: the switch pin accepts
  either literal, and the derivation cases were written hard-gated on
  the constant.
- `docs/slo.md` and `runbooks/scheduled-workflow-failure.md`: the two
  record surfaces say the gate is enforcing (and record the
  completed flip with its evidence) rather than "warning-only for
  now", so a reader triaging a future gate failure is not told to
  expect a non-failing warning.

Closes #932 (the tracked remainder: the enforcement flip).
