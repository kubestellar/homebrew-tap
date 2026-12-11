## What changed

- `scripts/check_burst_tracker_closes.py`: the live `--audit` mode
  gained a `--summary` flag that emits one bounded
  `AUDIT_SUMMARY: {status,tracker_count,close_count,violation_count}`
  line via `scripts/lib_emit_summary.py` (the Python owner of the
  shared `'<PREFIX>: {json}'` wire contract), plus the generic
  `$GITHUB_STEP_SUMMARY` table when that variable is set. The record
  distinguishes a successful read with reported violations
  (`status:"pass"`, exit 0 - violations are recorded facts, not gate
  regressions) from a failed query (`status:"query_error"`, all three
  counts the literal `"unknown"` - never 0 - and exit 1), emitted
  before the exit-status decision so a dead query leaves a grep-able
  record behind. Without the flag, every existing output contract
  (per-close verdict lines, the prose summary line, both exit codes)
  is byte-identical.
- `scripts/test_check_burst_tracker_closes.py`: a new
  `AuditSummaryRecordTests` class (7 tests, red-first verified: with
  the `--summary` handling removed every assertion fails) pinning the
  record on the violations path, the no-trackers path, the dead-query
  path, the flag's additivity (no record without it), the line's
  byte-shape against the shared wire contract, the sys.path-insert
  branch of the lazy import, and the `--selftest`
  path's unchanged stdout. The class subclasses
  `AuditRepositoryTests` for its fixture map, so its 5 inherited
  repository-walk cases re-run under the new name (the suite total is
  63 -> 75, not 63 -> 70).
- `scripts/test_audit_summary_wiring_doc_drift.py`: a new
  wiring-state doc-drift suite (the family's fifth member) holding
  `docs/slo.md`'s AUDIT_SUMMARY entry and the runbook's close-audit
  paragraph to `startup-failure-patrol.yml`'s actual argv, both
  directions: while the workflow passes no `--summary` flag, both
  docs must carry the not-yet wording and their grep-for-the-record
  diagnostics; once the one-word argv edit lands, the pending wording
  must come out in the same PR. Red-first verified both directions
  (5 failures with the doc lines reverted; 4 failures against a
  simulated wired argv).
- `docs/slo.md` and `runbooks/scheduled-workflow-failure.md`: the
  matching AUDIT_SUMMARY entries, stating the flag's contract and the
  pending wiring.

## Why

The patrol workflow's "Audit closed burst trackers" step (wired
2026-12-09 by #920) was the last repo script a scheduled workflow runs
with no structured `*_SUMMARY:` outcome record: every sibling in that
job emits one (`PATROL_SUMMARY` for the patrol's own outcome), and the
audit's outcome - trackers walked, closes judged, violations found -
lived only in prose lines a consumer must parse per line. The counts
are load-bearing facts in this repo's records (the runbook's dated
patrol records cite them), and a dead query reds the job with nothing
grep-able left behind. The record closes the every-sibling-emits-one
gap (#544, #726, #730, #735, #811, #829, #839, #865) for the audit
step, script-first: the one-word workflow argv edit
(`... --audit "$REPOSITORY" --summary`) is specced in issue #957 for a
workflows-capable lane, and the new drift suite makes that PR remove
the pending wording in the same change instead of leaving a stale one
behind.

Refs #957
