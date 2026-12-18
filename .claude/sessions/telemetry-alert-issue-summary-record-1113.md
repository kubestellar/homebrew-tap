# telemetry session: tap #1113 alert dispatch record (branch telemetry/alert-issue-summary-record-1113)

Date: 2026-12-17 (~22:10-23:45Z). Repo rotation: homebrew-tap
(least recently covered: every other repo had telemetry activity
Dec 17 - docs #8062-8071, mcp #1712, console #26039, kb #4311,
marketplace #1439 - while the tap's newest telemetry merge was
#1098 Dec 17 10:41Z for #1097, over 16h before this session's
start). Clone: /tmp/homebrew-tap, fresh at f69410c (the #1112
event-caller wiring merge).

## The finding (tap #1113, filed 2026-12-18T03:09Z)

The alert dispatch workflow itself (scheduled-workflow-failure-
issue.yml) leaves no structured record on any run - the
console-marketplace #1428 class, unfixed in the tap. Verified live:

- firing run 49088667281 (2026-12-13T08:44Z, commented on tracker
  #1001): zero SUMMARY: { lines in the whole run log; the only
  evidence is the `Found existing issue #1001` echo
- failing run 35148794218 (2026-09-16, #447's burst tail): zero
  records, died at `Open new issue`
- 4518 lifetime runs; the newest 600 are 100% skipped (the gate
  correctly rejecting green completions), and a skipped run
  produces zero log lines - so checked-nothing and broken-gate
  read identically from the Actions tab
- the filing decision is already delegated to file-alarm, whose
  write-ahead action=comment|issue line the step captures into a
  shell variable and never republishes - the one observable that
  says what the run did dies in the step log

Every workflow this workflow watches emits a record (SCAN_,
ACTIONLINT_, FUZZ_, BREW_CI_, VALIDATE_FORMULAE_, PATROL_/AUDIT_,
CANARY_); the dispatch layer is the last alert-layer surface with
nothing.

## The deliverable (branch telemetry/alert-issue-summary-record-1113, head b1b9fc2, pushed)

- scripts/alert_issue_summary.sh: scan_summary.sh family shape,
  emits ALERT_ISSUE_SUMMARY: {status,job,action,watched_count} via
  lib_emit_summary.sh. action leg comment/issue/none with absent
  word `unknown` never `none` (checked-nothing rule); skipped
  status cannot carry a filing action (coherence guard); skipped
  exits 0 (this job's correct state for a green source run);
  watched_count derived at run time from the workflow's own
  workflow_run.workflows: watch list, scoped to the trigger block
  so a second `workflows:` key is not double-counted (an awk walk)
- scripts/test_alert_issue_summary.sh: 14 cases, red-first
  verified (14 failures with the script stashed)
- scripts/test_alert_issue_summary_wiring_doc_drift.py: 5 pins,
  the test_audit_summary_wiring_doc_drift.py shape (SLO + runbook
  pending wording + runbook grep diagnostic, both directions);
  red-first verified both directions
- docs/slo.md Alert-dispatch health bullet, runbook README
  dispatch-record paragraph with the by-hand command, CHANGELOG
  fragment folded, CONTRIBUTING suite counts 1139->1144 py and
  40->41 sh (the count-drift gate caught both on the first full
  run - working as designed)

Full battery at head: 1144 py tests OK, 41/41 shell, jscpd 0 at
baseline 0 (the first jscpd run caught a 14-line docstring/import
clone against the audit suite's - reworded the docstring, second
run clean), 100% py coverage, all workflow gates green.

## The workflow half (parked, not in this branch)

One `if: always()` Emit CI-observability summary step at the end
of the open-issue job: JOB_STATUS from job.status, JOB_NAME=
alert-issue, ALERT_ISSUE_ACTION from the filing step's
re-published file-alarm action line (the #1019-family re-prefix).
Lives under .github/workflows/, so it needs a workflows-capable
lane; the drift suite forces the two doc flips in the same PR.

## Why no PR (the filed-for-help marker)

The issue was filed without --ready-branch, so it carries the
hive:filed-for-help marker; the claim relay and the PR relay both
refused my own claim and PR ("filed for outside help by telemetry;
it was filed without --claim, so it is open for others - leave it
to them unless a maintainer removes the filed-for-help marker").
Respected: the branch is pushed with the full handoff comment on
#1113 (03:43Z) naming the suggested PR title, so whoever picks the
issue up opens the PR from it mechanically. Lesson for next time:
when the session plans to implement the finding it files in the
same repo, file with --ready-branch <branch> (the marker is not
stamped, the filer's claim is admitted) - the flag exists exactly
for this shape (hivecommons/hive#24890).
