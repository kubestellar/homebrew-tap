## What changed

- `scripts/test_scheduled_workflow_failure_signal_drift.py` (new): the
  failure-signal drift gate, the tap instance of the class ruled on in
  kubestellar/console-marketplace#1200 (issue #932). It derives the
  scheduled-workflow set from the workflow tree (a top-level
  `schedule:` block under `on:`) and checks the three hand-maintained
  failure-signal lists against it in both directions: every scheduled
  workflow's display name is on the alert workflow's
  `on.workflow_run.workflows:` watch list and every watched name maps
  to a real workflow; the invariants suite's
  `EXPECTED_WATCHED_WORKFLOWS` set equals both the watch list and the
  derived set (list and copy cannot drift together); `docs/slo.md`'s
  alert-watch paragraph names every watched workflow and its count
  claim ("all nine watched workflows") matches the tree; the runbook's
  When-to-Use trigger bullets enumerate the scheduled set.
- Lands **warning-only** per the owner ruling on that proposal ("do it,
  as a warning-only gate first (one release), then enforce"): a
  mismatch writes a `::warning::` annotation (via `os.write(2, ...)`,
  which survives `unittest discover --buffer`) and the suite stays
  green; the `WARNING_ONLY = True` constant is the grace-period
  switch, pinned boolean by its own test, and flipping it to `False`
  is the enforcement step once the gate has survived a green release
  window.
- `docs/slo.md`: a "Failure-signal drift health" record bullet joins
  the structured-records list (the gate's existence, warning-only
  state, annotation location and flip condition).
- `runbooks/scheduled-workflow-failure.md`: a "Keeping the coverage
  lists honest" note records the gate, its warning-only state and the
  response path for its annotation (the #1257 lesson from the
  marketplace sibling: a gate with no doc surface leaves a responder
  seeing its warning with nowhere to go).

## Why

The failure-signal wiring for unattended workflows lives in three
hand-maintained places (the alert workflow's watch list, the
invariants suite's hardcoded set plus the runbook's enumeration, and
the SLO doc's alert-watch paragraph with its count claim), none
derived from the tree. Four landed changes each shipped a gap between
them found only by hand after the fact: #441 (the alert workflow
itself watched a hand-listed subset), #551 (actionlint's weekly
schedule landed unwatched), #620 (the main-push arm narrowed to a
2-name subset), #926 (the canary's red runs unwatched until today's
list entry). The next instance - a PR adding a `schedule:` block
without the watch-list edit - merges green on every gate, and its
scheduled failures then file no issue, the pre-#441 blindness. The
ruling on console-marketplace#1200 accepted exactly this gate for
that class (warning-only first, then enforce), and this is the tap's
port of it.

## Expected behavior

A PR that adds or removes a `schedule:` block, renames a watched
workflow, drops a name from the runbook's trigger bullets or the SLO
paragraph, edits `EXPECTED_WATCHED_WORKFLOWS` alone, or lets the
watch list drift from the invariants set, sees a
`scheduled-workflow failure-signal drift gate` `::warning::`
annotation in the `validate-formulae.yml` unit-test step's log (the
suite stays green during the grace period); after the enforcement
flip, the same PR fails that step. Red-first verified against ten
mutations (unwatched new scheduled workflow, renamed watched workflow,
dropped runbook name, dropped main-push bullet, dropped `schedule:`
block, staled invariants set, staled SLO count claim, dropped SLO
paragraph name): each trips the warning under `WARNING_ONLY = True`
and fails the suite under `WARNING_ONLY = False`; the pristine tree
is green under both switch states.
