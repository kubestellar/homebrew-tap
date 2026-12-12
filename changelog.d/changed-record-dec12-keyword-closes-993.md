## What changed

- `runbooks/scheduled-workflow-failure.md`: the Closing the Loop
  section gains a dated record of the 2026-12-12 keyword closes - both
  of that morning's auto-filed failure trackers were closed by closing
  keywords in their fix PRs at merge time, with zero runs of either
  workflow at the fix SHA. `Workflow failure: Alert Workflow Canary`
  (#983) closed 2026-12-12T12:40:43Z, two seconds after PR #984
  merged, by the `Closes #983` in its body; `Workflow failure:
  Startup Failure Patrol` (#985) closed 2026-12-12T09:49:31Z, one
  second after PR #986 merged, by the `Closes #985` in its body. The
  record states the two structural facts a responder needs: the patrol
  fix could have been verified the same minute through the
  dispatch-and-verify rule's own command and was not, and the canary
  has no `workflow_dispatch` trigger at all, so the dispatch rule
  cannot be followed for a canary fix before the next 06:30 UTC cron.
  It also records that neither close has a mechanical observer (the
  close audit judges only the burst-tracker title), and carries the
  responder guidance: if the 2026-12-13 slots (canary 06:30 UTC,
  patrol 08:13 UTC) redden, reopen the corresponding tracker rather
  than letting the next firing fork a fresh issue (the #867 -> #890
  -> #906 shape).
- `scripts/test_patrol_fix_verification_doc_drift.py`: eight new pins
  holding the record to its measured facts (the heading, the
  zero-runs claim, both closes' timestamps and keywords, the skipped
  dispatch, the canary's missing trigger, the audit-scope gap, and
  the reopen guidance), red-first verified: with the runbook record
  reverted the eight fail; with it present the suite is 27/27. These
  are the keyword ban's fourth and fifth firings (after #843/#842,
  #879/#867 and #893/#890 on 2026-12-07); without the pins the only
  receipt either close has is the closed issue's own timeline.

## Why

- Issue
  [#993](https://github.com/kubestellar/homebrew-tap/issues/993):
  the keyword ban widened to "ANY PR kind" on 2026-12-07 (#897) and
  fired twice more five days later, both times by fix PRs whose own
  bodies named the next scheduled run as the live verification. The
  ban has no mechanical enforcement for non-burst tracker titles, so
  the runbook record plus its pins are the only durable receipt of
  the pattern; the audit-scope extension and the canary's missing
  dispatch trigger stay specced on the issue as the follow-up halves.
