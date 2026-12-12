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
  DOES carry a `workflow_dispatch` trigger (beside its `schedule:`
  entry since #709), so the dispatch rule is followable for a canary
  fix the same minute too - it was simply never taught for the canary,
  and the record now names the canary's dispatch command beside the
  patrol's.
  It also records that neither close has a mechanical observer (the
  close audit judges only the burst-tracker title), and carries the
  responder guidance: if the 2026-12-13 slots (canary 06:30 UTC,
  patrol 08:13 UTC) redden, reopen the corresponding tracker rather
  than letting the next firing fork a fresh issue (the #867 -> #890
  -> #906 shape).
- `scripts/test_patrol_fix_verification_doc_drift.py`: nine new pins
  holding the record to its measured facts (the heading, the
  zero-runs claim, both closes' timestamps and keywords, the skipped
  dispatch, the canary's followable dispatch rule and its command,
  the audit-scope gap, and the reopen guidance), plus one workflow
  pin checking the canary's `workflow_dispatch` trigger exists in
  `alert-canary.yml` itself (the mirror of the patrol's own pin),
  red-first verified: with the runbook record reverted the new
  record pins fail; with it present the suite is 29/29. These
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
  the pattern; the audit-scope extension stays specced on the issue as the
  follow-up half. The finding's original claim that the canary lacks
  a dispatch trigger was corrected against the workflow file itself:
  `alert-canary.yml` has carried `workflow_dispatch:` beside its
  `schedule:` entry since it was created (#709), so no workflow edit
  is needed - only the teaching the record now carries.
