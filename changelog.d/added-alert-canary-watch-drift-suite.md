## What changed

- `.github/workflows/scheduled-workflow-failure-issue.yml`: `Alert
  Workflow Canary` joins `on.workflow_run.workflows:` (with a header
  comment recording the #926 reasoning), so the canary's own red runs
  now file `Workflow failure: Alert Workflow Canary` through the same
  deduplicated pipeline every other watched workflow uses. Loop-free
  by construction: the canary observes the alert workflow through an
  Actions-API run-count query, not a `workflow_run` trigger, so a
  canary completion cannot re-trigger the canary, and the alert
  workflow does not list itself (the #708/#709 self-watch loop).
- `scripts/test_scheduled_workflow_failure_issue_invariants.py`:
  `EXPECTED_WATCHED_WORKFLOWS` and the module docstring carry the 9th
  name with a comment citing #926.
- `scripts/test_alert_canary_watch_wiring_doc_drift.py` (new): a
  both-directions doc-drift suite pinning the canary-watch coverage
  claim to `scheduled-workflow-failure-issue.yml`'s actual
  `workflow_run.workflows:` list - green while `Alert Workflow
  Canary` is unlisted and both docs carry the accurate pending
  wording, red the moment the list entry lands without its doc
  flips (runbook dead-query paragraph, SLO alert-watch paragraph).
- `scripts/lib_wiring_doc_drift.py`: `read_watch_list_state()`, the
  fourth family reader - decides the wiring state from the
  alert-issue workflow's non-comment list lines instead of a mode
  invocation in `alert-canary.yml`, the reverse-direction detection
  this entry needs.
- `docs/slo.md`: the alert-watch paragraph now names
  `Alert Workflow Canary` in the watched list with the reason (the
  canary cannot safely watch itself, #708's self-listing loop, so the
  alert workflow is the reverse-direction observer) and the count
  flips from eight to nine.
- `runbooks/scheduled-workflow-failure.md`: the dead-query paragraph
  flips to the wired statement (a red `Alert Workflow Canary` run now
  files `Workflow failure: Alert Workflow Canary` through the same
  pipeline), keeping the dead-query diagnostic guidance and recording
  that the no-runs alarm firing both watchers files two issues,
  correctly (two distinct facts, each deduplicated to one open
  issue); the Applies-to line and the When-to-Use trigger bullet gain
  the canary.
- `scripts/test_workflow_failure_notify_canary_summary.sh`: its header
  comment's "alert for eight watched workflows" becomes nine.

## Why

The canary is the last watcher in this repository's alerting chain:
it is the only detector for the alert workflow stopping triggering,
and its dead-query mode (`canary-run-count` exit 1 on a failed
`gh api` call, before any issue is considered) is a red run with no
issue filed anywhere - invisible to the alert workflow's own watch
list (the canary is not in it), to the patrol (a step-level failure
started its jobs, so it is not in the `startup_failure` class), and
to the next day's canary run (which queries the alert workflow, not
itself). The canary cannot watch itself (#708's self-listing loop),
but the reverse direction - the alert workflow watching the canary -
is loop-free and was simply never wired (#926 specs the one-line
list entry for a workflows-capable lane). The canary had run 60
times since landing, all green, so the gap never fired - the worst
property of a watchdog blind spot, since the first live instance is
the day the whole alerting layer's liveness signal dies silently.

This PR lands both halves: the record half (the drift suite plus the
pending wording that stated the gap) and, from the workflows-capable
lane, the list entry with its lockstep flips. Red-first verified
both directions: with the two doc edits stashed and the list entry
in place, 2 of 4 suite cases fail; restored, all pass; with only the
record half on the pristine tree, the suite passes in the correct
pending direction.

## Expected behavior

The canary's no-runs alarm path exits 1 by design after filing its
own issue; once watched, that same red run also makes the alert
workflow file `Workflow failure: Alert Workflow Canary`. Two issues
from one event is correct, not a defect: they record two distinct
facts, each deduplicated to one open issue by the existing pipeline.

A canary that stops **triggering entirely** (GitHub's 60-day
scheduled-workflow inactivity auto-disable, a dropped `schedule:`)
still files nothing: a never-started run produces no `workflow_run`
completion to see. That residual needs the #837 shape (a run-count
liveness check from a different scheduled workflow) and is
deliberately out of scope here.
