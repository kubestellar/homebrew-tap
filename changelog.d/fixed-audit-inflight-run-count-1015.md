## What changed

- `scripts/check_burst_tracker_closes.py`: both run reads in the
  `--audit-all-titles` walk (the verifying-runs read and the
  at-or-after count read) now pass `status=completed` beside their
  existing filters, so a run that has not concluded yet - the
  patrol's own in-flight execution carrying the audit, or a queued
  run - is excluded rather than counted as failed verification
  (issue #1015). The exclusion is one-sided: a window holding only
  unfinished work still reads as no verifying run, so the close
  stays a violation until a run actually concludes.
- `runbooks/scheduled-workflow-failure.md`: the all-titles audit
  paragraph gains the completion-filter sentence with the live
  instance (the 2026-12-13 patrol run judged #985 from inside its
  own execution, printed the VIOLATION two seconds before that run
  concluded `success`) and the one-sided polarity rule.
- `scripts/test_check_burst_tracker_closes.py`: two new regression
  tests (122 -> 124 in this suite) holding the fixture URL shapes
  (both reads carry the completion filter, so dropping it from
  either read fails red) and the one-live-instance polarity (a
  window holding only an in-flight run stays a violation and the
  reason line counts no runs it cannot see concluded).
- `scripts/test_patrol_fix_verification_doc_drift.py`: three new
  pins (36 -> 39 in this suite) holding the runbook's completion
  -filter sentence, its one-sided polarity rule, and the #985
  worked instance to the doc, so the sentence cannot be dropped or
  weakened.
- `CONTRIBUTING.md`: local-gates Python count carried 876 -> 879
  for the five new tests.

## Why

- Issue
  [#1015](https://github.com/kubestellar/homebrew-tap/issues/1015):
  on the mode's first wired execution (2026-12-13 08:24:21Z, run
  49086796294) the audit judged tracker #985 - whose named workflow
  is the patrol itself - with "1 run(s) ... none concluded success",
  where the 1 run was the enclosing patrol run, still in flight,
  which concluded `success` two seconds later. The verdict flipped
  to OK on the next day's read of the same window with no
  close-event change: a date-dependent verdict on the exact
  compliance path the runbook teaches (the next-cron slot that
  retroactively discharges a keyword close). The fix makes the two
  reads see only finished work, which cannot create a false pass
  and only removes the false failure.
