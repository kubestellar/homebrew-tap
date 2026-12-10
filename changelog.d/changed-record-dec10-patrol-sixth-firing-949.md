## What changed

- `runbooks/scheduled-workflow-failure.md`: a new sixth-firing
  subsection (after the fifth-day record, the same `####` shape the
  four prior firing records use) records the 2026-12-10 patrol slot:
  run 48504581852 (08:26:11Z, `schedule`, `success`), `PATROL_SUMMARY
  {"status":"burst","run_count":"22","lookback_hours":26,
  "action":"issue"}`, 22 in-window in-class runs across 5 branches
  (all pre-recovery tail - the newest is the 14:54:44Z Dec-9 run the
  fifth-day record already names), the dedup step finding no open
  tracker and the `Open new issue` step filing #945 at 08:26:22Z (the
  fifth tracker in the #867 -> #890 -> #906 -> #945 line, the first
  filed for a burst tail rather than a live burst); the post-policy
  inversion through the patrol moment (52 `pull_request_target` runs
  from 15:38:49Z Dec 9 through 08:26:30Z Dec 10: 27 `success`, 25
  `skipped`, zero `startup_failure`, across 10 branches (the first
  post-gate run itself is one of the 52, on `fix/issue-858`),
  re-derivable from the same `created=` range query); the audit-step
  checkout race (the run checked out head `4d108cb` at 08:26:12Z,
  five minutes before #938's widened per-close-event audit merged at
  08:31:43Z, so
  its `Audit closed burst trackers` step printed the pre-widening
  form `3 closed tracker(s), 3 contract violation(s)` while main's
  audit prints `3 tracker(s), 6 close(s), 6 contract violation(s)`;
  the 2026-12-11 08:13 UTC slot is the first patrol run that
  executes the widened audit); and the responder guidance against the
  live tracker (keep #945 open until the 2026-12-11 clean-window
  all-clear, then close on that comment - never a keyword).
- `scripts/test_patrol_first_run_recurrence_doc_drift.py`: a new
  sixth-firing test group (7 tests) pins the record - the heading,
  the run id and tracker number, the `action":"issue"` summary form,
  the 22-run / 5-branch counts and the newest-run boundary, the
  inversion counts, the audit-race cause and both verdict forms (the
  two forms as whitespace-flexible regexes, the reflow_safe rule),
  and the responder guidance - so the sixth-day firing cannot
  silently drop out of the record chain.

## Why

The fifth-day record's closing act predicted the 2026-12-10 patrol
filing verbatim, and the prediction came true - but the runbook's
record chain ended at the prediction, so the filing that actually
happened (issue #945, its 22-run tail, the inversion that held
through the patrol moment) had no receipt, and a responder reading
the runbook after the fact found a prediction with no record of its
fulfillment. Worse, the Dec-10 run's own audit step printed the
pre-#938 verdict form because its checkout landed five minutes
before #938 merged: the Dec-11 patrol run will print the widened
form (6 closes, not 3), and without the race recorded in the runbook
a log diff between the two days reads as a script regression instead
of a checkout-time race. The scanner lane's sibling-corroboration
comments on #945 carry the org-wide facts, but comments on an issue
are not a runbook record - this repository's incident-record
discipline (the Dec-6 through Dec-9 chain) puts each firing's facts
in the runbook with drift pins, because this repository deliberately
has no live-fetch liveness guard on the tracker contract and the
pins are the only automated red.
