## What changed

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
- `docs/slo.md`: the alert-watch paragraph now states the gap (the
  canary's red runs are watched by nothing while the reverse
  direction stays unwired) with the #708 self-listing-loop reason
  and the #926 tracker.
- `runbooks/scheduled-workflow-failure.md`: the dead-query
  paragraph's red-canary-run guidance now says what detects it
  (nothing, today), why (the #708 loop), and the manual backstop
  until #926's list entry lands.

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
list entry for a workflows-capable lane). This PR lands the record
half: the drift suite that forces the applying PR to carry its doc
flips, plus the pending wording in both docs so the gap is stated,
not silently omitted. Red-first verified both directions: with the
two doc edits stashed, 2 of 4 suite cases fail; restored, all pass;
with the wiring state forced to wired, the suite fails on the stale
pending wording in both docs.
