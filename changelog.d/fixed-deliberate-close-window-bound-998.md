## What changed

- `scripts/check_burst_tracker_closes.py` (`--audit-all-titles`): a
  deliberate close's verification window now opens at the tracker's
  own **filing instant** instead of the close instant. The close
  instant as that bound inverted the contract: a close that follows
  its verifying run - the only compliant ordering - could never see
  that run, because the run happened before the close. Live today,
  tracker #995 (`Workflow failure: Validate Formulae`, filed
  04:14Z, repaired by the #994 merge 05:13Z, verified green on
  `main` at 05:15Z, closed 05:45Z with the run cited in its closing
  comment) read as a ZERO-runs VIOLATION on the mode's first live
  day. With the filing bound the same live read reports it OK and
  the genuine #985 keyword close stays a violation (the record moves
  from 2 violations to 1, the measured delta on the 20-tracker
  walk). Keyword-shaped closes with a readable commit keep the exact
  close-instant window (the same second the keyword applies the
  merge - the #983/#985 catch is unchanged), and
  `classify_tracker_close` gained a `window_started_at_filing` flag
  so each verdict's reason line names the window that judged it
  (`at or after the tracker's filing` vs `at or after the fix
  merge <sha>`); without the flag the wording is byte-identical to
  before.
- `runbooks/scheduled-workflow-failure.md` (Closing the Loop): the
  all-titles audit's fallback sentence now states the filing-instant
  bound, why the close-instant bound inverted the contract, and the
  bound's limit (the filing instant is a proxy for the fix instant,
  so the read stays open-ended from filing - conservative in the
  compliant direction).
- `scripts/test_check_burst_tracker_closes.py`: six new checks
  (116 -> 122) - a `DeliberateCloseWindowTests` class on the pure
  classifier (the #995 verified-then-closed shape is compliant with
  the filing window named; a zero-runs deliberate close names the
  filing window, not the fix-merge line; the
  runs-exist-none-succeeded arm names the filing bound; and a
  backwards-compat pin that the default window keeps the keyword
  reason lines) plus two walk-level fixtures
  (`test_deliberate_close_reads_runs_from_the_filing_instant` pins
  the exact `created=<filing>..*` URLs the walk requests - the fake
  refuses any other path, so the test fails red on the old bound -
  and `test_keyword_close_keeps_reading_runs_from_the_close_instant`
  pins the keyword path's close-instant URL). Red-first verified:
  with the script change stashed, the four filing-window tests fail
  (the two backwards-compat pins pass on both, by design).
- `scripts/test_patrol_fix_verification_doc_drift.py`: one new pin
  (35 -> 36) holding the runbook's filing-instant sentence
  (`FILING_INSTANT_BOUND_RE`), red-first verified against the
  pristine runbook.

## Why

- Issue
  [#998](https://github.com/kubestellar/homebrew-tap/issues/998):
  the all-titles audit (issue #993's enforcement half, landed with
  #994) judged every close without a readable commit from the close
  instant, so the compliant ordering - repair, verify on `main`,
  then close - was structurally invisible to it: the verifying run
  always sits before the close. The mode's first live day produced
  the false line against #995 beside the genuine #985 violation with
  the identical shape and prefix, teaching readers to ignore the
  signal, and every future deliberate verified close would have
  added another standing false line to the record's violation
  count. The filing-instant bound is the earliest bound the API
  carries for the fix (a run before the filing cannot be the
  verifying run of the fix that answered the filing), so the window
  [filing, ...) is where a correct verification must have happened;
  measured on the live repository before landing, the single bound
  change moves exactly one verdict (the false #995 flips to OK) and
  leaves the genuine #985 and every other tracker's verdict
  unchanged.
