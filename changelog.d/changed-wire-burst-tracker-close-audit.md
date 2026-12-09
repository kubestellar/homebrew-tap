## What changed

- `.github/workflows/startup-failure-patrol.yml` gained the "Audit
  closed burst trackers" step after the patrol-summary step
  (`if: always() && steps.list.outcome == 'success'`): the live
  `--audit` mode of the tested
  `scripts/check_burst_tracker_closes.py` now runs on every successful
  patrol run, so a collateral close of a burst-tracking issue (keyword,
  Development-side connection, sweep close, or direct close) is
  observed automatically within one patrol run instead of only by a
  lane reading the tracker by hand. Historical violations are reported
  and exit 0; only a failed query reds the job.
- `runbooks/scheduled-workflow-failure.md`: the Closing the Loop
  bullet's "specified to run from the patrol workflow after a
  workflows-capable lane wires it" hand-off wording flips to the wired
  step, keeping the by-hand command as the between-runs path.
- `scripts/test_patrol_fix_verification_doc_drift.py`: three new pins
  keep the wiring (the step name, the script invocation, the
  list-success guard) and the runbook's wired wording from quietly
  regressing.

## Why

The script half's own changelog (changed-burst-tracker-close-audit.md)
left the workflow wiring as "specified in the runbook for a
workflows-capable lane, the same hand-off shape the parity gate used".
The three premature closes of 2026-12-07 and the Dec-8 close that
killed the Dec-7 tracker (#893's `Closes #890` with the burst live,
forcing the patrol to file #906 as a third tracker) all landed between
patrol runs, invisible until a lane read the tracker by hand. The
wiring closes that hand-off: the audit observes every patrol run, and
the runbook records it as landed rather than owed. This change wires
the observer only; it does not respond to the burst itself (external,
sibling-correlated; response step 2 applies).
