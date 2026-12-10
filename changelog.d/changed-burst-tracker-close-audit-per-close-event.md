## What changed

- `scripts/check_burst_tracker_closes.py`: the burst-tracker close
  audit now judges one verdict per recorded close *event*, not one per
  finally-closed tracker. The live `--audit` walk reads the
  `state=open` issue listing beside the closed one (deduped by tracker
  number, closed walk first) and each tracker's close-event history
  from `repos/{repo}/issues/{n}/events` (walked to its end with its
  own page cap and the same loud refusal on a possibly-truncated
  read), so a collateral-closed tracker that a lane reopens - the
  established remediation for the class - no longer takes its past
  closes with it when it leaves the closed listing, and the summary
  line counts `close event(s) judged` beside `tracker(s)`.
- `scripts/test_check_burst_tracker_closes.py`: 22 new assertions pin
  the per-close-event classifier, the open-listing walk (including the
  dedupe when a tracker surfaces in both listings and the open walk's
  own page-cap refusal), and the events-history walk (closes past page
  1, cap refusal), red-first verified against the closed-only
  original (12 failures + 8 errors with the new tests on the pristine
  script).
- `runbooks/scheduled-workflow-failure.md`: the Closing the Loop
  close-audit section gains the per-close-event rule and the
  reopened-tracker half, cites the sibling lineage (console-kb #4131,
  kubestellar-mcp #1533, docs #7871), and records the measured live
  count (six close events across the three trackers, where the prior
  closed-only walk reported three verdicts); three new pins in
  `scripts/test_patrol_fix_verification_doc_drift.py` keep it.

## Why

A reopened tracker's past violations are invisible to a closed-only
walk: the issue returns to `state=open` and `closed_at` holds only the
final close, so the audit under-reported precisely the class it is the
only observer for - with a green exit. Every sibling repository that
runs this audit already fixed this exact gap on live data (console-kb
#4131, kubestellar-mcp #1533, docs #7871); the tap is the lineage root
and was the last one carrying the blind spot. Measured live before the
fix: the API's event history holds six close events across the three
burst trackers (three on #867, one on #890, two on #906 - every
non-final one followed by a reopen), while the audit reported three
verdicts.
