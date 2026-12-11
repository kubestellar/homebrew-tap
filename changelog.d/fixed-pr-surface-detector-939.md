## What changed

- `scripts/test_scheduled_workflow_failure_signal_drift.py`: the
  #939 PR-surface caveat's derivation gained its second surface.
  `_dorny_covers_workflows` (the dorny `detect-changes` filter read
  #940 landed) decided the caveat alone, but the #939 recommendation
  is to run this suite from `actionlint.yml`'s `workflow-paths` job -
  a wiring shape that filter read cannot see. A landed actionlint
  step would therefore have left both docs' caveat in place forever:
  the pin the #940 record promised "flips honestly" could not flip.
  The covered verdict now reads both surfaces
  (`_pr_verdict_reaches_workflow_only_prs`), the new
  `_actionlint_runs_this_suite` detector keys on an executed workflow
  line invoking this suite (either the `-p` discovery pattern or a
  direct `python3 scripts/test_...py`, comments excluded - the same
  comment-does-not-wire rule `lib_wiring_doc_drift.invocation_lines`
  applies), and four new tests pin the flip in both directions.
- `docs/slo.md`, `runbooks/scheduled-workflow-failure.md`: each
  caveat paragraph now names the actionlint `workflow-paths` job as
  the #939 fix and states that the suite derives the caveat from both
  surfaces, so the wiring PR must drop the caveat in the same change.

## Why

The #940 record landed the caveat pin with a one-surface detector
while the issue's recommended fix lives on the other surface. That
asymmetry mattered the moment a workflows-capable lane picked up the
wiring: the step would have made the caveat false (a workflow-only
PR would then see the verdict) while the pin still demanded it in
both docs - the exact "landed fix described as a gap" mirrored drift
the caveat test's own failure message names. The detector needed to
know the wiring shape it was waiting for, or its promise to flip was
unreachable. This is the pushable half of #939: the workflow step
itself still lives under `.github/workflows/**`, which this lane's
token cannot push, and stays specced in the issue for a
workflows-capable lane or a maintainer.

## Expected behavior

On this tree nothing user-visible changes: the caveat stays (both
surfaces unwired, `test_real_actionlint_today_carries_no_wiring_step`
pins that read) and both docs carry it. The suite grows 10 -> 14
tests. Red-first verified: a detector stubbed to always-False fails
the two flip tests; a never-matching regex fails the same two; a
detector that drops the comment filter fails the comment-only test;
and on a tree with the recommended step planted in `actionlint.yml`
the caveat test fails both docs with the drop-the-caveat message,
which is what the wiring PR will see and act on.
