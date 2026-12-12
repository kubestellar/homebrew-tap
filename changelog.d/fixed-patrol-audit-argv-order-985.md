## What changed

- `.github/workflows/startup-failure-patrol.yml`: the `Audit closed
  burst trackers` step's command moves `--summary` ahead of `--audit`
  (`check_burst_tracker_closes.py --summary --audit "$REPOSITORY"`);
  the parser takes `--audit REPOSITORY` (a flag that consumes a
  value), so the landed `--audit --summary "$REPOSITORY"` order made
  argparse read `--summary` as `--audit`'s argument and reject the
  trailing repository with exit 2 - the first scheduled patrol run
  after wiring PR #972 merged (run 48951952430, 2026-12-12 08:23 UTC)
  failed on exactly that, before any audit verdict was computed.
- `scripts/test_audit_summary_wiring_doc_drift.py` gains the
  argv-order act: a seventh case fails any wiring line whose argv
  argparse would reject (`--summary` between `--audit` and its
  repository value), the fact the wiring-act regex alone cannot see
  because it only checks that the flag appears on the command line.
  Red-first verified: the pre-#985 workflow line passes every other
  case and fails exactly this one.
- `scripts/test_patrol_fix_verification_doc_drift.py`'s close-audit
  pin and the two docs that cite the step's command verbatim
  (`docs/slo.md`, `runbooks/scheduled-workflow-failure.md`) follow
  the fixed order; the runbook's close-audit paragraph now records
  why the order is not cosmetic and that the drift suite holds it.

## Why

The wiring PR's CI never executes the scheduled path it lands, so
only the scheduled run itself proved the argv shape - the third
first-fire failure of #972's class (#982 the canary's missing
`GH_TOKEN`, #983 the un-exported `WEEKLY_FILE`, #985 this order),
each passing every existing suite while reddening (or silently
mis-recording) the first live run. The operations lane reproduced the
failure locally on main (`--audit --summary <repo>` exits 2 with
`argument --audit: expected one argument`; `--summary --audit <repo>`
runs the audit to completion and emits
`AUDIT_SUMMARY: {"status":"pass",...}`), and the fix is the one-word
move that reproduction names. The new drift case holds the class on
this step: a future wiring edit that breaks the argv again fails CI
in the PR, not at the next scheduled fire.
