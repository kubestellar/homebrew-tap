## What changed

- `scripts/check_burst_tracker_closes.py`: the live `--audit` walk now
  walks the `state=open` issue listing beside the `state=closed` one
  (same page walk and loud page-cap refusal per state, deduped by
  tracker number with the closed walk first), reads each tracker's
  close-event history from the events endpoint (paged to its end with
  an `EVENTS_PAGE_CAP` loud refusal - a missed close event is a missed
  verdict, the same truncation polarity the listing walk and the #921
  comment guard carry), and emits **one verdict per close event**
  judged by the existing all-clear rule against the tracker's shared
  comment timeline. A violation on a currently-open tracker notes the
  reopen in its reason. The finally-closed fallback (no close events
  readable) still judges the listing's `closed_at`, so the previous
  three-verdict output on this tap is a subset, not a rewrite: the
  audit now reports six verdicts where it reported three. The summary
  line counts trackers AND closes (`3 tracker(s), 6 close(s), 6
  contract violation(s)`), the `--selftest` smoke test gained the
  reopened-tracker fixture, and `classify_tracker_closes` /
  `select_close_events` are exported pure halves for the suite.
- `scripts/test_check_burst_tracker_closes.py`: a new
  `ClassifyTrackerClosesTests` class (5 cases: one verdict per close
  event, reopened tracker keeps its past closes, compliant reopened
  close notes nothing, the finally-closed fallback, the event
  selection's filter and order) and a new `ReopenedTrackerAuditTests`
  class (6 cases: the reopened tracker in the open listing audited,
  the closed-reopened-closed shape judging all three closes, dedup
  when a tracker appears in both listings, the events walk paging to
  its end, the events cap refusal, the dead events query failing
  loudly), plus the existing live-mode fixtures extended for the open
  listing and events reads. Red-first verified: 23 failures/errors
  against the pristine script.
- `runbooks/scheduled-workflow-failure.md`: the audit-contract bullet
  now states the per-close-event rule, the open-listing walk, the
  events-read cap, and the sibling lineage, with the tap's own
  six-closes-vs-three-judged measurement.
- `scripts/test_patrol_fix_verification_doc_drift.py`: the audit-rule
  pin follows the widened bullet heading, and a new pin holds the
  per-close-event contract and the open-listing walk in the runbook.

## Why

The audit judged one verdict per finally-closed tracker from the
listing's `closed_at`, so both halves of the collateral-close class it
exists to observe were invisible to it: a collateral-closed tracker
that a lane reopens (the established remediation - this tap's own #867
and #906 both lived it) returns to `state=open` and vanishes from the
closed-only walk with its past closes, and a closed-reopened-closed
tracker has only its final close judged. Measured live before the
change: this tap's three burst trackers carry six close events, the
audit reported three. Every sibling repository that runs this audit
fixed the identical gap on live data (console-kb #4131, where the
wired audit step reported `trackers:0` over a tracker with five
recorded collateral closes; kubestellar-mcp #1533; docs #7869 carried
the per-close-event contract from day one), and the tap is the
Python original the whole lineage descends from.

Issue #937.
