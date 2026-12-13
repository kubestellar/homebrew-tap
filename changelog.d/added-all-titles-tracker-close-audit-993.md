## What changed

- `scripts/check_burst_tracker_closes.py`: a third mode,
  `--audit-all-titles REPOSITORY`, extends the close audit to every
  other `Workflow failure:` tracker title (issue #993's enforcement
  half - the burst audit above it judges exactly one title, so the
  keyword ban had no mechanical enforcement for any other auto-filed
  tracker). For each such tracker the audit resolves the named
  workflow from the repository's workflow listing, reads the runs of
  that workflow created at or after the fix the close rode (the
  commit recorded on the close event - the squash commit for a
  squash-merged keyword PR, the PR head for a merge-commit PR - else
  the referenced event at the close second, else the close instant
  itself), and rules the close compliant only when a run of the
  workflow **concluded success at or after the fix**, or when the
  owner left a ruling comment on the timeline (the same
  `OWNER`/`MEMBER` association evidence the burst audit accepts).
  A close with zero runs at or after the fix - the #983/#985 shape
  the issue filed: #983 closed two seconds after PR #984 merged and
  #985 one second after PR #986, with zero runs of either workflow
  at the fix SHA - and a close whose runs exist but none succeeded
  are both reported as violations. A tracker whose named workflow no
  longer resolves (renamed or deleted after filing) is reported as a
  violation with the resolution gap named, never silently skipped.
  The verifying-run read passes the conclusion server-side
  (`status=success`, one run body), so the boolean answer cannot be
  truncated by a page boundary; the mode carries the same
  report-and-exit-0 polarity as the burst audit (violations are
  recorded facts; only a dead query exits 1), the same
  `AUDIT_SUMMARY` record shape under `--summary`, and its own
  verdict-line prefix (`tracker close audit:`).
- `.github/workflows/startup-failure-patrol.yml`: the patrol's
  "Audit closed burst trackers" step now runs the second mode after
  the burst read (`--summary --audit-all-titles "$REPOSITORY"`, the
  same `if:` guard), so every successful patrol run observes both
  contracts and both `AUDIT_SUMMARY` records land in one step's log.
- `runbooks/scheduled-workflow-failure.md`: the Closing the Loop
  section gains the all-titles audit's paragraph - the compliance
  rule, the owner-ruling escape hatch, the unresolvable-workflow
  rule, the server-side conclusion filter, the polarity, and the
  verdict-line prefix - beside the burst audit's own paragraph.
- `scripts/test_check_burst_tracker_closes.py`: thirty-six new
  regression checks (80 -> 116 in this suite) - the pure
  classifier's eight shapes (zero-run keyword close,
  runs-but-none-succeeded, verified, open-not-judged, owner-ruling,
  human-close-without-runs, unreadable-commit, unknown-count), the
  title resolver's four (prefix, burst-title exclusion, non-matching,
  bare prefix), the live walk's (both Dec-12 closes reported with
  their merge commits named, the burst title excluded from the walk,
  the CLI's report-and-exit-0 with the record, the
  unresolvable-workflow report, the open-tracker pass-through and
  the CLI verdict line for a tracker still open awaiting its
  verifying run (the print loop's `{closed_at}` on a verdict the
  walk emits without a close instant - the crash shape the
  walk-level test alone could not reach), the
  dead-query exit 1, the full-page workflow-listing refusal), and
  the coverage-floor additions the 100% gate enforces: the
  `_gh_api` envelope unwrapping (both Actions envelopes, bare
  array, scalar, dict-without-envelope-keys), the listing walk's
  dedup and prefix shapes, the workflow-name resolution's
  directoryless-path and empty-path shapes, the count read's four
  failure modes, the events and comments full-page refusals, the OK
  verdict line without `--summary`, the no-trackers branch with and
  without the record, the query_error record, and the defensive
  bare-prefix skip. Red-first verified: with the script change
  stashed, the new dependent checks fail; restored, the suite is
  green and the module's coverage is 100% (statements and branches)
  under the gate's include list.
- `scripts/test_patrol_fix_verification_doc_drift.py`: six new pins
  holding the runbook's all-titles paragraph to its rule sentences
  and the patrol workflow to the second mode's invocation (29 -> 35),
  the same wiring-pair discipline the burst audit's own pins carry.

## Why

- Issue
  [#993](https://github.com/kubestellar/homebrew-tap/issues/993):
  the Closing the Loop keyword ban widened to "ANY PR kind" on
  2026-12-07 (#897) and fired twice more on 2026-12-12 - both of
  that morning's auto-filed trackers closed by `Closes` keywords in
  their fix PRs at merge time, with zero runs of either workflow at
  the fix SHA. The ban's only mechanical enforcement
  (`check_burst_tracker_closes.py --audit`) judged the burst-tracker
  title alone, so neither close had an observer. The runbook record
  (landed with #994) is the receipt; this mode is the observer: the
  next such close is reported on the next patrol run instead of
  waiting for a human to notice a tracker that closed two seconds
  after a merge. Verified live against the repository before
  landing: the mode reads 19 non-burst trackers and reports exactly
  the two 2026-12-12 keyword closes as the only violations - the
  record and the audit now agree.
