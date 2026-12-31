# Scheduled Workflow Failure Runbook

**Repository:** `kubestellar/homebrew-tap`
**Applies to:** `CodeQL Analysis`, `OpenSSF Scorecard`, `Fuzzing`, `Homebrew CI`, `Validate Formulae`, `Stale Issues`, `actionlint`, `Startup Failure Patrol`, `Alert Workflow Canary`, and the [`pull_request_target` `startup_failure` burst class](scheduled-workflow-failure/incident_class_correlated.md)

This runbook was split into a directory (issue #1047: 18 PRs touched
the single 1515-line file in one week, 9 concurrent pairs). Every
section now lives in its own page under
[`runbooks/scheduled-workflow-failure/`](scheduled-workflow-failure/README.md);
that index links every heading anchor this file used to carry.

The historical anchor links into this file resolve on the split pages:

- `#incident-class-correlated-startup_failure-bursts-on-pull_request_target-workflows`
  → [`incident_class_correlated.md`](scheduled-workflow-failure/incident_class_correlated.md)
- `#known-recurring-failure-signatures`
  → [`README.md` in the split directory](scheduled-workflow-failure/README.md#known-recurring-failure-signatures)
- the run-that-never-starts paragraph (the stuck-queued alarm body's
  pointer, "See runbooks/scheduled-workflow-failure.md, the
  run-that-never-starts paragraph.") lives in the split runbook's
  Immediate Triage page:
  [`immediate_triage.md`](scheduled-workflow-failure/immediate_triage.md),
  its 17th numbered step.
- the event-caller class section (the event-caller alarm body's
  pointer, "See runbooks/scheduled-workflow-failure.md, the
  event-caller class section.") lives in the split runbook's
  Immediate Triage page:
  [`immediate_triage.md`](scheduled-workflow-failure/immediate_triage.md),
  its 18th numbered step.
- the stranded-check class section (the stranded-check alarm body's
  pointer, "See runbooks/scheduled-workflow-failure.md, the
  stranded-check class section.") lives in the split runbook's
  Immediate Triage page:
  [`immediate_triage.md`](scheduled-workflow-failure/immediate_triage.md),
  its 19th numbered step.
- the finished-jobs residue class section (the finished-jobs
  residue alarm body's pointer, "See
  runbooks/scheduled-workflow-failure.md, the finished-jobs residue
  paragraph.") lives in the split runbook's
  Immediate Triage page:
  [`immediate_triage.md`](scheduled-workflow-failure/immediate_triage.md),
  its 24th numbered step.
- the twin-push blind-spot class section (the twin-push
  blind-spot alarm body's pointer, "See
  runbooks/scheduled-workflow-failure.md, the twin-push blind-spot
  section.") lives in the split runbook's
  Immediate Triage page:
  [`immediate_triage.md`](scheduled-workflow-failure/immediate_triage.md),
  its 25th numbered step.
- the push/dispatch class section (the push/dispatch alarm body's
  pointer, "See runbooks/scheduled-workflow-failure.md, the
  push/dispatch class section.") lives in the split runbook's
  Immediate Triage page:
  [`immediate_triage.md`](scheduled-workflow-failure/immediate_triage.md),
  its 27th numbered step.
