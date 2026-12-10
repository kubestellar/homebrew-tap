## What changed

- `runbooks/scheduled-workflow-failure.md`: the two present-tense
  count-record sentences in the Dec-8 and Dec-9 firing records ("#906
  is the running count record" / "#906 remains the running count
  record") flipped to the finalized form, and a new fifth-day
  subsection records the burst's end by remedy: repository Actions
  policy 28097 re-allowing `pull_request_target` (~15:38Z), the three
  boundary runs (first healthy start 48338942930 at 15:38:49Z, first
  `success` 48351494657 at 16:38:00Z, last in-class run 48329667662
  at 14:54:44Z; 43 in-class runs on Dec 9), the owner's close of #906
  at 15:40:12Z on that evidence, the ruling that the close audit's
  VIOLATION line for #906 is expected (a deliberate non-standard
  close: no clean window was ever observed while the tracker was
  open, because the remedy ended the burst first), and the responder
  guidance that the 2026-12-10 patrol's fifth tracker for the burst's
  tail is expected - keep it open until the 2026-12-11 08:13 UTC
  patrol posts the first clean-window all-clear, then close on that
  comment.
- `docs/slo.md`: the alert-coverage gap entry's patrol narration
  gained the end-of-burst sentence (ended 2026-12-09 by remedy,
  tracker #906 closed 15:40:12Z, record finalized not rotated, first
  clean window 2026-12-11), so the SLO doc's coverage claim is dated
  rather than open-ended.
- `scripts/test_patrol_first_run_recurrence_doc_drift.py`: a new
  fifth-day test group (9 tests) pins the finalized state - the
  heading, the boundary run ids, the policy id, the close timestamp,
  the finalized clause, the audit ruling, the responder guidance, the
  Dec-9 day count, and the slo.md end-of-burst sentence - and an
  `assertNotIn` pair fails if either stale present-tense phrase
  returns.

## Why

The burst ended on 2026-12-09 by root-cause remedy, and the owner
closed the count-record tracker #906 at 15:40:12Z on that evidence.
The runbook's recorded close contract (the clean-window all-clear
comment) was never satisfied - no clean window was observed while the
tracker was open, because the remedy ended the burst before any
patrol window could come back clean - so the close audit correctly
reports the close as a VIOLATION with no ruling recorded anywhere.
Meanwhile the runbook still described #906 as the live count record
in two places, and the 2026-12-10 08:13 UTC patrol (whose 26-hour
lookback still contains the Dec-9 pre-14:54Z in-class runs) finds no
open tracker and files a fifth one: a responder reading the runbook
first would expect a continuation comment on #906 that can never
arrive. This repository deliberately has no live-fetch liveness guard
on the tracker contract, so the drift pins are the only automated
defense; the suite pinned the pre-finalized state as green, which is
the same silence the pins exist to break. The wording adopts the
finalized form the console-marketplace runbook merged for the same
owner action in the same hour (its PR #1259, tracker #1238), so the
sibling repositories' records read the same class the same way.
