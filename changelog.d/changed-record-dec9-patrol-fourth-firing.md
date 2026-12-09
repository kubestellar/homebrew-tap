## What changed

- `runbooks/scheduled-workflow-failure.md` gained a "The burst's
  fourth day, and the patrol's first comment-continuation
  (2026-12-09 record)" subsection recording the patrol's fourth
  consecutive daily detection: run 48260730204 (2026-12-09 08:25:41
  UTC, schedule, success, `action: comment`) found 64 in-window runs
  across 12 branches (39 on 2026-12-08 through 18:43:34Z, 25 on
  2026-12-09 through 07:42:26Z; PR Verifier 24, Copilot PR Automation
  20, Greetings 10, AI Fix with Copilot 10) and - unlike the three
  filings before it - commented the window on the open Dec-8 tracker
  #906 instead of filing a fifth issue, because the 04:31:44Z bare
  reopen of #909's 19:00:43Z keyword close held.
- `scripts/test_patrol_first_run_recurrence_doc_drift.py` pins the
  new record (heading, run id, comment anchor, run count, branch
  count, the `action: comment` summary, the #909 close / 04:31:44Z
  reopen causal chain, and the zero-success streak's dated anchor) so
  the firing history cannot silently regress to a three-day framing
  and the reopen rule's positive control cannot be dropped.

## Why

The 2026-12-08 record ends at the patrol's third firing, which filed
a fresh tracker because the Dec-7 one had been keyword-closed. The
burst ran into a fourth day and the patrol fired again, but this time
the dedup arm found the reopened #906 open and commented instead -
the first time in this burst the count record continued on one
timeline rather than forking. That difference is operational
evidence, not routine dedup: it is the positive control for the
reopen rule the prior records could only state (reopen a prematurely
closed tracker bare, and the next patrol continues it), it proves the
patrol's comment path works on a live tracker (the clean-window
comment arm of the close condition has never fired on this burst),
and a reader re-verifying the runbook against the Actions API on
2026-12-09 finds 64 in-class runs and a fourth dated comment the
record was silent about. The classification was re-derived per the
ladder, not inherited (zero-jobs signature on the newest window run
48254268894; sibling-correlated across all five siblings through
06:16-09:05Z the same morning; zero `pull_request_target` successes
org-wide since 2026-12-02T06:02:28Z), so the response ladder's
no-workflow-churn step still applies.
